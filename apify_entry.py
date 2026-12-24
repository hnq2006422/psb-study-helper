"""Apify Actor entrypoint wrapping run_sync.py for cloud scheduled execution."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import requests

from alert_notify import send_wechat_alert

BASE_DIR = Path(__file__).resolve().parent


def read_apify_input() -> dict[str, object]:
    """Read Actor input from local Apify storage or Apify KV store API if available."""
    storage_dir = Path(os.getenv("APIFY_LOCAL_STORAGE_DIR") or (BASE_DIR / "storage"))
    local_input = storage_dir / "key_value_stores" / "default" / "INPUT.json"
    if local_input.is_file():
        try:
            data = json.loads(local_input.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    store_id = (os.getenv("APIFY_DEFAULT_KEY_VALUE_STORE_ID") or "").strip()
    token = (os.getenv("APIFY_TOKEN") or "").strip()
    if store_id and token:
        try:
            resp = requests.get(
                f"https://api.apify.com/v2/key-value-stores/{store_id}/records/INPUT",
                params={"token": token},
                timeout=15,
            )
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict):
                    return data
        except Exception as exc:
            print(f"[WARN] Could not fetch Apify INPUT record: {exc}", file=sys.stderr)
    return {}


def main() -> int:
    """Run the notice crawl, Chinese preparation, and Supabase sync inside Apify."""
    actor_input = read_apify_input()
    school = str(actor_input.get("school") or os.getenv("SYNC_SCHOOL") or "all").strip()
    dry_run_raw = actor_input.get("dryRun")
    if dry_run_raw is None:
        dry_run = (os.getenv("DRY_RUN") or "").strip().lower() in ("1", "true", "yes")
    else:
        dry_run = bool(dry_run_raw)

    secret = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not dry_run and not secret:
        msg = (
            "Missing SUPABASE_SECRET_KEY in Apify Actor Environment Variables. "
            "Add it as a Secret in Actor Settings before running live sync."
        )
        print(f"[ERROR] {msg}", file=sys.stderr)
        send_wechat_alert("Apify 缺少 Supabase 密钥", [msg])
        return 1

    cmd = [sys.executable, str(BASE_DIR / "run_sync.py")]
    if school and school != "all":
        cmd.extend(["--school", school])
    if dry_run:
        cmd.append("--dry-run")

    print(f"[APIFY] Starting sync: school={school}, dry_run={dry_run}", flush=True)
    proc = subprocess.run(cmd, cwd=str(BASE_DIR))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
