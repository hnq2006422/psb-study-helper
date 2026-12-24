"""Send WeChat failure/health alerts via ServerChan or PushPlus without leaking secrets."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import os
import sys

from dotenv import load_dotenv
import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SGT = timezone(timedelta(hours=8))


def _now_str() -> str:
    return datetime.now(SGT).strftime("%Y-%m-%d %H:%M:%S SGT")


def _mask_hint(present: bool) -> str:
    return "configured" if present else "not-set"


def send_serverchan(sendkey: str, title: str, body: str) -> tuple[bool, str]:
    """Push markdown alert through ServerChan Turbo (`sctapi.ftqq.com`)."""
    url = f"https://sctapi.ftqq.com/{sendkey}.send"
    try:
        resp = requests.post(
            url,
            data={"title": title[:32], "desp": body[:30000]},
            timeout=15,
        )
        data = resp.json() if resp.content else {}
        if resp.status_code != 200:
            code = data.get("code")
            msg = str(data.get("message") or data.get("info") or "")[:120]
            return False, f"ServerChan HTTP {resp.status_code} code={code}: {msg}"
        code = data.get("code")
        if code == 0:
            return True, "ServerChan OK"
        return False, f"ServerChan code={code}: {str(data.get('message') or '')[:120]}"
    except Exception as exc:
        return False, f"ServerChan error: {exc.__class__.__name__}"


def send_pushplus(token: str, title: str, body: str) -> tuple[bool, str]:
    """Push markdown alert through PushPlus (`www.pushplus.plus`)."""
    url = "https://www.pushplus.plus/send"
    try:
        resp = requests.post(
            url,
            json={
                "token": token,
                "title": title[:60],
                "content": body[:20000],
                "template": "markdown",
            },
            timeout=15,
        )
        if resp.status_code != 200:
            return False, f"PushPlus HTTP {resp.status_code}"
        data = resp.json() if resp.content else {}
        code = data.get("code")
        if code == 200:
            return True, "PushPlus OK"
        return False, f"PushPlus code={code}: {str(data.get('msg') or '')[:120]}"
    except Exception as exc:
        return False, f"PushPlus error: {exc.__class__.__name__}"


def send_wechat_alert(title: str, lines: list[str], *, level: str = "ERROR") -> bool:
    """Send an alert to every configured WeChat push channel. Never raises or logs secrets."""
    load_dotenv(os.path.join(BASE_DIR, ".env"))
    sendkey = (os.getenv("SERVERCHAN_SENDKEY") or "").strip()
    pp_token = (os.getenv("PUSHPLUS_TOKEN") or "").strip()
    if not sendkey and not pp_token:
        print(
            "[ALERT] Skipped WeChat push (neither SERVERCHAN_SENDKEY nor PUSHPLUS_TOKEN is set).",
            flush=True,
        )
        return False

    full_title = f"[PSB助手-{level}] {title}"
    body_lines = [f"- **时间**：{_now_str()}", *[f"- {line}" for line in lines if line]]
    body = "\n".join(body_lines)

    any_ok = False
    if sendkey:
        ok, msg = send_serverchan(sendkey, full_title, body)
        print(f"[ALERT] {msg}", flush=True)
        any_ok = any_ok or ok
    if pp_token:
        ok, msg = send_pushplus(pp_token, full_title, body)
        print(f"[ALERT] {msg}", flush=True)
        any_ok = any_ok or ok
    return any_ok


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Test WeChat push notifications for PSB 助手 crawler.")
    parser.add_argument("--test", action="store_true", help="Send a test notification to configured WeChat channels.")
    args = parser.parse_args()

    load_dotenv(os.path.join(BASE_DIR, ".env"))
    print(
        f"Channels: SERVERCHAN_SENDKEY={_mask_hint(bool((os.getenv('SERVERCHAN_SENDKEY') or '').strip()))}, "
        f"PUSHPLUS_TOKEN={_mask_hint(bool((os.getenv('PUSHPLUS_TOKEN') or '').strip()))}"
    )
    if args.test:
        ok = send_wechat_alert(
            "微信告警测试成功",
            [
                "这是一条来自 PSB 助手云端监控的测试消息。",
                "以后爬虫失败、抓到 0 条、AI 翻译出错或数据库同步失败时，会第一时间推送到这里。",
            ],
            level="TEST",
        )
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
