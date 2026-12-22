"""Run the full notice pipeline (crawl -> prepare/diff -> Supabase sync) with file locking and logs."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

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


def main() -> int:
    """Run the end-to-end notice sync pipeline."""
    configure_stdio()
    args = parse_args()
    load_dotenv(BASE_DIR / ".env")

    if not acquire_lock():
        write_log("SKIP: Another sync task is already running.")
        return 0

    try:
        write_log(f"=== Starting notice sync (school={args.school or 'active_schools'}) ===")
        school_args = ["--school", args.school] if args.school else []
        if not args.skip_crawl:
            crawl_args = [*school_args, *(["--full"] if args.full else [])]
            code, out = run_step("crawl_psb_notices.py", crawl_args)
            write_log(f"crawl_psb_notices.py exited={code}")
            if out:
                write_log(out.splitlines()[-1])
            if code != 0:
                write_log("ABORT: Crawl failed; keeping existing cloud data untouched.")
                return code

        code, out = run_step("sync_prepare.py", school_args)
        write_log(f"sync_prepare.py exited={code} | {out}")
        if code != 0:
            return code

        sync_mode = (os.getenv("SYNC_MODE") or "").strip().lower()
        effective_dry_run = args.dry_run or sync_mode in ("dry-run", "dry_run", "dry")
        has_secret = bool((os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip())
        if not has_secret and not effective_dry_run:
            write_log("INFO: SUPABASE_SECRET_KEY not set in .env yet; skipping cloud push (local preview updated).")
            return 0

        sync_args = ["--dry-run"] if effective_dry_run else []
        code, _ = run_step("sync_to_supabase.py", sync_args)
        write_log(f"sync_to_supabase.py exited={code}")
        return code
    finally:
        release_lock()


if __name__ == "__main__":
    raise SystemExit(main())
