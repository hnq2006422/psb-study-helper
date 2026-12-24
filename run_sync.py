"""Run the full notice pipeline (crawl -> prepare/diff -> Supabase sync) with file locking and logs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from alert_notify import send_wechat_alert

BASE_DIR = Path(__file__).resolve().parent
PYTHON_EXE = Path(sys.executable)
LOGS_DIR = BASE_DIR / "logs"
LOCK_FILE = BASE_DIR / "crawled_notices" / ".sync.lock"


def configure_stdio() -> None:
    """Ensure UTF-8 and line-buffered output on Windows and Docker."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)


def write_log(message: str) -> None:
    """Append a timestamped log line to logs/sync.log and print it."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {message}"
    print(line, flush=True)
    log_path = LOGS_DIR / "sync.log"
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run_step(script_name: str, extra_args: list[str] | None = None) -> tuple[int, str]:
    """Execute a local Python step inside BASE_DIR while streaming live output."""
    cmd = [str(PYTHON_EXE), "-u", str(BASE_DIR / script_name), *(extra_args or [])]
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    proc = subprocess.Popen(
        cmd,
        cwd=str(BASE_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    lines: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        clean = line.rstrip("\r\n")
        print(clean, flush=True)
        lines.append(clean)
    rc = proc.wait()
    return rc, "\n".join(lines).strip()


def acquire_lock(max_age_seconds: int = 1200) -> bool:
    """Prevent overlapping scheduled runs using a simple lock file."""
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    if LOCK_FILE.is_file():
        age = time.time() - LOCK_FILE.stat().st_mtime
        if age < max_age_seconds:
            return False
    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    return True


def release_lock() -> None:
    """Remove the run lock file if present."""
    if LOCK_FILE.is_file():
        LOCK_FILE.unlink(missing_ok=True)


def parse_args() -> argparse.Namespace:
    """Parse CLI options."""
    parser = argparse.ArgumentParser(description="一键运行通知抓取、按学校整理与 Supabase 同步。")
    parser.add_argument("--school", default=None, help="指定学校（如 uon、psb 或 all；留空则用 sources_config.json 的 active_schools）。")
    parser.add_argument("--dry-run", action="store_true", help="最后一步仅对比打印差异，不实际修改 Supabase。")
    parser.add_argument("--skip-crawl", action="store_true", help="跳过重新爬取，直接用现有抓取结果整理并同步。")
    parser.add_argument("--full", action="store_true", help="强制全量重抓所有页面（默认增量对比，只抓新增/消失页）。")
    return parser.parse_args()


def inspect_crawl_health(school: str | None) -> list[str]:
    """Detect soft failures such as failed PSB sources or zero prepared notices."""
    issues: list[str] = []
    if school in (None, "", "all", "psb"):
        status_path = BASE_DIR / "crawled_notices" / "psb" / "crawl_status.json"
        if not status_path.is_file():
            issues.append("PSB 缺少 `crawl_status.json`，无法确认抓全状态")
        else:
            try:
                sources = json.loads(status_path.read_text(encoding="utf-8")).get("sources", {})
                required = ("psb_home_banner", "psb_events", "psb_highlights", "psb_newsroom", "psb_permanent")
                failed = [k for k in required if sources.get(k) is not True]
                if failed:
                    issues.append(f"PSB 部分官方栏目抓取失败：{', '.join(failed)}")
            except Exception as exc:
                issues.append(f"读取 PSB 抓取状态失败：{exc.__class__.__name__}")
    feed_path = BASE_DIR / "crawled_notices" / "apk_feed_synced.json"
    if not feed_path.is_file():
        issues.append("缺少整理后的 `apk_feed_synced.json`")
    else:
        try:
            items = json.loads(feed_path.read_text(encoding="utf-8"))
            psb_count = sum(
                1 for it in items
                if isinstance(it, dict)
                and isinstance(it.get("article"), dict)
                and it["article"].get("school") != "uon"
            )
            if psb_count == 0:
                issues.append("整理后 PSB 文章数为 **0**（可能官网改版或反爬拦截）")
            elif psb_count < 10:
                issues.append(f"整理后 PSB 文章数异常偏少：仅 **{psb_count}** 条（平时约 40+ 条，可能官网改版）")
        except Exception as exc:
            issues.append(f"读取 `apk_feed_synced.json` 失败：{exc.__class__.__name__}")
    return issues


def extract_ai_warnings(output: str) -> list[str]:
    """Pick translation warning lines emitted by sync_prepare.py."""
    hits = [
        line.strip()
        for line in output.splitlines()
        if "[WARN]" in line and ("translation" in line.lower() or "openai sdk missing" in line.lower())
    ]
    return hits[:5]


def main() -> int:
    """Run the end-to-end notice sync pipeline."""
    configure_stdio()
    args = parse_args()
    load_dotenv(BASE_DIR / ".env")

    if not acquire_lock():
        write_log("SKIP: Another sync task is already running.")
        return 0

    try:
        run_env = "Apify 云端" if os.getenv("APIFY_TOKEN") or os.getenv("APIFY_DEFAULT_KEY_VALUE_STORE_ID") else "本地电脑"
        if (os.getenv("TEST_ALERT_FAIL") or "").strip().lower() in ("1", "true", "yes"):
            write_log("TEST_ALERT_FAIL enabled: sending simulated failure alert (no crawl/DB touched).")
            ok = send_wechat_alert(
                "模拟失败演练（演练消息）",
                [
                    f"**运行环境**：{run_env}",
                    "这是一条安全的**故障演练消息**，没有改动任何数据库或官网抓取。",
                    "收到此条说明：云端故障检测 → Server酱 → 你的微信 整条链路已打通！",
                ],
                level="TEST",
            )
            return 0 if ok else 1
        school_label = args.school or "active_schools"
        write_log(f"=== Starting notice sync (school={school_label}) ===")
        school_args = ["--school", args.school] if args.school else []
        if not args.skip_crawl:
            crawl_args = [*school_args, *(["--full"] if args.full else [])]
            code, out = run_step("crawl_psb_notices.py", crawl_args)
            write_log(f"crawl_psb_notices.py exited={code}")
            if out:
                write_log(out.splitlines()[-1])
            if code != 0:
                write_log("ABORT: Crawl failed; keeping existing cloud data untouched.")
                send_wechat_alert(
                    "爬虫抓取失败",
                    [
                        f"**运行环境**：{run_env}",
                        f"**范围**：{school_label}",
                        f"**退出码**：{code}",
                        f"**最后日志**：{(out.splitlines()[-1][:180] if out else '无')}",
                        "已中止同步，线上现有数据保持不变。",
                    ],
                )
                return code

        code, prep_out = run_step("sync_prepare.py", school_args)
        write_log(f"sync_prepare.py exited={code} | {prep_out}")
        if code != 0:
            send_wechat_alert(
                "数据整理/翻译脚本崩溃",
                [
                    f"**运行环境**：{run_env}",
                    f"**退出码**：{code}",
                    f"**最后日志**：{(prep_out.splitlines()[-1][:180] if prep_out else '无')}",
                ],
            )
            return code

        warnings = extract_ai_warnings(prep_out)
        if not args.skip_crawl:
            warnings.extend(inspect_crawl_health(args.school))

        sync_mode = (os.getenv("SYNC_MODE") or "").strip().lower()
        effective_dry_run = args.dry_run or sync_mode in ("dry-run", "dry_run", "dry")
        has_secret = bool((os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip())
        if not has_secret and not effective_dry_run:
            write_log("INFO: SUPABASE_SECRET_KEY not set in .env yet; skipping cloud push (local preview updated).")
            if warnings:
                send_wechat_alert(
                    "抓取/AI 异常（未推云端）",
                    [f"**运行环境**：{run_env}", *warnings[:6]],
                    level="WARN",
                )
            return 0

        sync_args = ["--dry-run"] if effective_dry_run else []
        code, sync_out = run_step("sync_to_supabase.py", sync_args)
        write_log(f"sync_to_supabase.py exited={code}")
        if code != 0:
            send_wechat_alert(
                "Supabase 同步失败",
                [
                    f"**运行环境**：{run_env}",
                    f"**退出码**：{code}",
                    f"**最后日志**：{(sync_out.splitlines()[-1][:180] if sync_out else '无')}",
                ],
            )
        elif warnings:
            send_wechat_alert(
                "发现软故障/AI 翻译告警",
                [
                    f"**运行环境**：{run_env}",
                    "同步任务虽未崩溃，但检测到以下异常：",
                    *warnings[:6],
                ],
                level="WARN",
            )
        return code
    except Exception as exc:
        write_log(f"UNHANDLED ERROR: {exc}")
        send_wechat_alert("同步流程未预期崩溃", [f"**异常**：{exc.__class__.__name__}: {str(exc)[:180]}"])
        return 1
    finally:
        release_lock()


if __name__ == "__main__":
    raise SystemExit(main())
