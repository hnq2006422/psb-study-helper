"""Synchronize prepared APK notices (`apk_feed_synced.json`) to Supabase `psb_member_news`."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_FEED_PATH = BASE_DIR / "crawled_notices" / "apk_feed_synced.json"
DEFAULT_SUPABASE_URL = "https://rgkjdnyvkpcrylaqfjgl.supabase.co"
DEFAULT_PUBLISHABLE_KEY = "sb_publishable_21QBigseTqPznRkNtFa3vQ_-OhNG-IB"
TABLE_NAME = "psb_member_news"


def configure_stdio() -> None:
    """Ensure UTF-8 output on Windows."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def build_headers(key: str, *, prefer: str = "") -> dict[str, str]:
    """Build Supabase REST headers supporting both `sb_secret_` and legacy JWT keys."""
    headers = {"apikey": key, "Content-Type": "application/json"}
    if not key.startswith(("sb_secret_", "sb_publishable_")):
        headers["Authorization"] = f"Bearer {key}"
    if prefer:
        headers["Prefer"] = prefer
    return headers


def fetch_remote_rows(supabase_url: str, key: str, *, full_columns: bool) -> list[dict[str, object]]:
    """Fetch current rows from the existing Supabase `psb_member_news` table."""
    select = "*" if full_columns else "article"
    url = f"{supabase_url.rstrip('/')}/rest/v1/{TABLE_NAME}?select={select}&order=sort_order.asc,id.asc"
    resp = requests.get(url, headers=build_headers(key), timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"Supabase GET failed ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    if not isinstance(data, list):
        raise RuntimeError("Unexpected Supabase response format.")
    return data


def rows_equal(remote_row: dict[str, object], local_item: dict[str, object]) -> bool:
    """Check whether remote `article` and `sort_order` already match the local target."""
    if remote_row.get("article") != local_item["article"]:
        return False
    if "sort_order" in remote_row and remote_row.get("sort_order") != local_item["sort_order"]:
        return False
    return True


def infer_string_pk(remote_rows: list[dict[str, object]]) -> bool:
    """Detect whether the table uses string primary keys rather than auto-increment IDs."""
    for row in remote_rows:
        if "id" in row:
            return isinstance(row["id"], str)
    return False


def item_school_key(article: object) -> str:
    """Resolve school key ('psb' or 'uon') from an article payload."""
    if not isinstance(article, dict):
        return "psb"
    if article.get("school") == "uon" or "UON" in str(article.get("source") or "").upper():
        return "uon"
    if "newcastle.edu.au" in str(article.get("url") or ""):
        return "uon"
    return "psb"


def school_healthy_for_deletion(school_key: str, notices_dir: Path, local_counts: dict[str, int]) -> bool:
    """Allow deleting stale remote rows for a school only when its latest crawl succeeded cleanly."""
    if local_counts.get(school_key, 0) == 0:
        return False
    config_path = BASE_DIR / "sources_config.json"
    if config_path.is_file():
        try:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
            active = cfg.get("active_schools") or []
            if active and school_key not in active:
                return False
        except Exception:
            pass
    status_path = notices_dir / school_key / "crawl_status.json"
    if not status_path.is_file():
        return False
    sources: dict[str, object] = json.loads(status_path.read_text(encoding="utf-8")).get("sources", {})
    required_keys = (
        ("psb_home_banner", "psb_events", "psb_highlights", "psb_newsroom", "psb_permanent")
        if school_key == "psb"
        else ("uon_dates", "uon_calendar", "uon_orientation", "uon_forms")
    )
    return all(sources.get(k) is True for k in required_keys)


def sync_to_supabase(feed_path: Path, *, dry_run: bool = False) -> dict[str, int]:
    """Sync local `apk_feed_synced.json` against Supabase (insert, update, and delete stale rows safely)."""
    load_dotenv(BASE_DIR / ".env")
    supabase_url = (os.getenv("SUPABASE_URL") or DEFAULT_SUPABASE_URL).strip()
    secret_key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    pub_key = (os.getenv("SUPABASE_PUBLISHABLE_KEY") or DEFAULT_PUBLISHABLE_KEY).strip()

    if not feed_path.is_file():
        raise FileNotFoundError(f"Synced feed not found: {feed_path}. Run sync_prepare.py first.")

    local_items: list[dict[str, object]] = json.loads(feed_path.read_text(encoding="utf-8"))
    if not local_items:
        raise RuntimeError("Refusing to sync empty local notice list (anti-wipe protection).")

    if not dry_run and not secret_key:
        raise RuntimeError(
            "Missing SUPABASE_SECRET_KEY in .env. Add your Supabase Secret key first, or run with --dry-run."
        )

    use_secret = bool(secret_key)
    remote_rows = fetch_remote_rows(supabase_url, secret_key if use_secret else pub_key, full_columns=use_secret)

    sg_now = datetime.now(timezone(timedelta(hours=8)))
    now_iso = sg_now.isoformat(timespec="seconds")
    today_sg = sg_now.strftime("%Y-%m-%d")

    remote_meta_row: dict[str, object] | None = None
    remote_by_article_id: dict[str, dict[str, object]] = {}
    remote_by_identity: dict[tuple[str, str], dict[str, object]] = {}
    for row in remote_rows:
        article = row.get("article")
        if not isinstance(article, dict):
            continue
        aid = article.get("id")
        if aid == "sync-meta" or article.get("type") == "meta":
            remote_meta_row = row
            continue
        if aid == "app-release" or article.get("type") == "release":
            continue
        if isinstance(aid, str):
            remote_by_article_id[aid] = row
            ident = (str(article.get("url") or "").rstrip("/"), str(article.get("title") or "").strip())
            if ident[0] and ident[1]:
                remote_by_identity[ident] = row

    for item in local_items:
        art = dict(item["article"])
        ident = (str(art.get("url") or "").rstrip("/"), str(art.get("title") or "").strip())
        existing_row = remote_by_article_id.get(str(item["id"])) or remote_by_identity.get(ident)
        if existing_row:
            prev_art = existing_row.get("article") if isinstance(existing_row.get("article"), dict) else {}
            prev_added = str(prev_art.get("added_at") or "").strip()
            art["added_at"] = prev_added if prev_added else "2026-12-21"
        else:
            art["added_at"] = now_iso
        item["article"] = art

    local_counts: dict[str, int] = {}
    for item in local_items:
        sk = str(item.get("school_key") or item_school_key(item.get("article")))
        local_counts[sk] = local_counts.get(sk, 0) + 1

    local_by_id = {str(item["id"]): item for item in local_items}
    to_insert = [item for item in local_items if str(item["id"]) not in remote_by_article_id]
    to_update = [
        (remote_by_article_id[str(item["id"])], item)
        for item in local_items
        if str(item["id"]) in remote_by_article_id
        and not rows_equal(remote_by_article_id[str(item["id"])], item)
    ]

    healthy_cache: dict[str, bool] = {}
    to_delete: list[dict[str, object]] = []
    preserved_by_guard: dict[str, int] = {}
    for aid, row in remote_by_article_id.items():
        if aid in local_by_id:
            continue
        sk = item_school_key(row.get("article"))
        if sk not in healthy_cache:
            healthy_cache[sk] = school_healthy_for_deletion(sk, feed_path.parent, local_counts)
        if healthy_cache[sk]:
            to_delete.append(row)
        else:
            preserved_by_guard[sk] = preserved_by_guard.get(sk, 0) + 1

    for sk, cnt in preserved_by_guard.items():
        print(f"[GUARD] Preserved {cnt} existing remote rows for '{sk}' (crawl incomplete or inactive).")

    today_new_count = sum(1 for item in local_items if str(item["article"].get("added_at") or "").startswith(today_sg))
    prev_meta_art = (
        remote_meta_row.get("article")
        if isinstance(remote_meta_row, dict) and isinstance(remote_meta_row.get("article"), dict)
        else {}
    )
    meta_article = {
        "id": "sync-meta",
        "type": "meta",
        "school": "psb",
        "kind": 0,
        "lastCheckedAt": now_iso,
        "lastChangedAt": now_iso if (to_insert or to_delete) else str(prev_meta_art.get("lastChangedAt") or now_iso),
        "insertedCount": len(to_insert),
        "deletedCount": len(to_delete),
        "todayNewCount": today_new_count,
        "totalCount": len(local_items),
    }

    print(
        f"[PLAN] Remote={len(remote_by_article_id)}, Target={len(local_items)} | "
        f"+{len(to_insert)} insert, ~{len(to_update)} update, -{len(to_delete)} delete | "
        f"todayNew={today_new_count}"
    )
    if dry_run:
        for item in to_insert[:5]:
            print(f"  + INSERT [{item['sort_order']}] {item['id']} | {item['article']['title']}")
        if len(to_insert) > 5:
            print(f"  ... and {len(to_insert) - 5} more inserts")
        for _, item in to_update[:5]:
            print(f"  ~ UPDATE [{item['sort_order']}] {item['id']} | {item['article']['title']}")
        for row in to_delete:
            print(f"  - DELETE {row['article']['id']} | {row['article'].get('title', '')}")
        print(f"  [META] sync-meta lastCheckedAt={now_iso}, todayNew={today_new_count}")
        return {"inserted": len(to_insert), "updated": len(to_update), "deleted": len(to_delete)}

    base_rest = f"{supabase_url.rstrip('/')}/rest/v1/{TABLE_NAME}"
    string_pk = infer_string_pk(remote_rows)

    for remote_row, item in to_update:
        row_id = remote_row.get("id")
        if row_id is None:
            continue
        payload = {"sort_order": item["sort_order"], "article": item["article"]}
        resp = requests.patch(
            f"{base_rest}?id=eq.{row_id}",
            headers=build_headers(secret_key, prefer="return=minimal"),
            json=payload,
            timeout=20,
        )
        if resp.status_code not in (200, 204):
            raise RuntimeError(f"PATCH failed for {item['id']} ({resp.status_code}): {resp.text[:300]}")

    if to_insert:
        payloads = []
        for item in to_insert:
            row_data: dict[str, object] = {"sort_order": item["sort_order"], "article": item["article"]}
            if string_pk:
                row_data["id"] = item["id"]
            payloads.append(row_data)
        resp = requests.post(
            base_rest,
            headers=build_headers(secret_key, prefer="return=minimal"),
            json=payloads,
            timeout=25,
        )
        if resp.status_code not in (200, 201, 204):
            raise RuntimeError(f"POST insert failed ({resp.status_code}): {resp.text[:300]}")

    for row in to_delete:
        row_id = row.get("id")
        if row_id is None:
            continue
        resp = requests.delete(
            f"{base_rest}?id=eq.{row_id}",
            headers=build_headers(secret_key, prefer="return=minimal"),
            timeout=20,
        )
        if resp.status_code not in (200, 204):
            raise RuntimeError(f"DELETE failed for id={row_id} ({resp.status_code}): {resp.text[:300]}")

    if isinstance(remote_meta_row, dict) and remote_meta_row.get("id") is not None:
        meta_resp = requests.patch(
            f"{base_rest}?id=eq.{remote_meta_row['id']}",
            headers=build_headers(secret_key, prefer="return=minimal"),
            json={"sort_order": 0, "article": meta_article},
            timeout=20,
        )
        if meta_resp.status_code not in (200, 204):
            raise RuntimeError(f"PATCH sync-meta failed ({meta_resp.status_code}): {meta_resp.text[:300]}")
    else:
        meta_row_payload: dict[str, object] = {"sort_order": 0, "article": meta_article}
        if string_pk:
            meta_row_payload["id"] = "sync-meta"
        meta_resp = requests.post(
            base_rest,
            headers=build_headers(secret_key, prefer="return=minimal"),
            json=[meta_row_payload],
            timeout=20,
        )
        if meta_resp.status_code not in (200, 201, 204):
            raise RuntimeError(f"POST sync-meta failed ({meta_resp.status_code}): {meta_resp.text[:300]}")

    print(
        f"[OK] Synced Supabase: +{len(to_insert)} inserted, ~{len(to_update)} updated, -{len(to_delete)} deleted "
        f"| sync-meta={now_iso} (todayNew={today_new_count})."
    )
    return {"inserted": len(to_insert), "updated": len(to_update), "deleted": len(to_delete)}


def parse_args() -> argparse.Namespace:
    """Parse CLI options."""
    parser = argparse.ArgumentParser(description="将整理好的通知列表同步到 Supabase 现有 psb_member_news 单表。")
    parser.add_argument("--feed", type=Path, default=DEFAULT_FEED_PATH, help="同步输入 JSON 文件路径。")
    parser.add_argument("--dry-run", action="store_true", help="只对比预览将要新增/更新/删除的条目，不写入数据库。")
    return parser.parse_args()


def main() -> int:
    """Run Supabase sync CLI."""
    configure_stdio()
    args = parse_args()
    try:
        sync_to_supabase(args.feed, dry_run=args.dry_run)
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
