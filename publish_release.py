"""Publish a signed APK release + `latest.json` manifest to Supabase Storage (`releases` bucket)."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sys

from dotenv import load_dotenv
import requests

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SUPABASE_URL = "https://rgkjdnyvkpcrylaqfjgl.supabase.co"
BUCKET_NAME = "releases"
APK_MIME = "application/vnd.android.package-archive"
JSON_MIME = "application/json; charset=utf-8"
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def storage_headers(secret_key: str, *, content_type: str | None = None, upsert: bool = False) -> dict[str, str]:
    headers = {"apikey": secret_key}
    if not secret_key.startswith(("sb_secret_", "sb_publishable_")):
        headers["Authorization"] = f"Bearer {secret_key}"
    if content_type:
        headers["Content-Type"] = content_type
    if upsert:
        headers["x-upsert"] = "true"
    return headers


def ensure_bucket(supabase_url: str, secret_key: str) -> None:
    """Ensure public `releases` bucket exists in Supabase Storage."""
    base = f"{supabase_url}/storage/v1/bucket"
    r = requests.get(base, headers=storage_headers(secret_key), timeout=15)
    if r.status_code != 200:
        raise RuntimeError(f"List buckets failed ({r.status_code}): {r.text[:300]}")
    buckets = r.json()
    existing = next((b for b in buckets if isinstance(b, dict) and b.get("id") == BUCKET_NAME), None)
    if existing:
        if not existing.get("public"):
            u = requests.put(
                f"{base}/{BUCKET_NAME}",
                headers=storage_headers(secret_key, content_type="application/json"),
                json={"id": BUCKET_NAME, "name": BUCKET_NAME, "public": True},
                timeout=15,
            )
            if u.status_code not in (200, 204):
                raise RuntimeError(f"Update bucket public failed ({u.status_code}): {u.text[:300]}")
        print(f"[OK] Bucket '{BUCKET_NAME}' already exists (public=True).")
        return

    c = requests.post(
        base,
        headers=storage_headers(secret_key, content_type="application/json"),
        json={
            "id": BUCKET_NAME,
            "name": BUCKET_NAME,
            "public": True,
            "file_size_limit": 52428800,
            "allowed_mime_types": [APK_MIME, "application/json"],
        },
        timeout=20,
    )
    if c.status_code not in (200, 201):
        raise RuntimeError(f"Create bucket failed ({c.status_code}): {c.text[:300]}")
    print(f"[OK] Created public bucket '{BUCKET_NAME}'.")


def upload_object(supabase_url: str, secret_key: str, object_path: str, data: bytes, mime: str, *, cache_control: str = "3600") -> str:
    """Upload or overwrite an object inside the `releases` bucket and return its public URL."""
    url = f"{supabase_url}/storage/v1/object/{BUCKET_NAME}/{object_path}"
    headers = storage_headers(secret_key, content_type=mime, upsert=True)
    headers["cache-control"] = cache_control
    r = requests.post(url, headers=headers, data=data, timeout=60)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Upload '{object_path}' failed ({r.status_code}): {r.text[:300]}")
    return f"{supabase_url}/storage/v1/object/public/{BUCKET_NAME}/{object_path}"


LATEST_OBJECT_NAME = "PSB-Assistant-latest.apk"
DEFAULT_DOWNLOAD_PAGE = "https://hnq2006422.github.io/psb-study-helper/"
TABLE_NAME = "psb_member_news"
RELEASE_ROW_ID = "app-release"


def upsert_release_row(supabase_url: str, secret_key: str, manifest: dict[str, object]) -> None:
    """Upsert `app-release` row in `psb_member_news` so Android WebView DEX allowlist permits update checks."""
    article = {"id": RELEASE_ROW_ID, "type": "release", "school": "system", "kind": 0, **manifest}
    rest_base = f"{supabase_url}/rest/v1/{TABLE_NAME}"
    check = requests.get(
        f"{rest_base}?select=id&id=eq.{RELEASE_ROW_ID}&limit=1",
        headers=storage_headers(secret_key),
        timeout=15,
    )
    if check.status_code != 200:
        raise RuntimeError(f"Check app-release row failed ({check.status_code}): {check.text[:300]}")
    exists = bool(check.json())
    headers = storage_headers(secret_key, content_type="application/json")
    headers["Prefer"] = "return=minimal"
    if exists:
        r = requests.patch(
            f"{rest_base}?id=eq.{RELEASE_ROW_ID}",
            headers=headers,
            json={"sort_order": -1, "published": True, "article": article},
            timeout=20,
        )
        if r.status_code not in (200, 204):
            raise RuntimeError(f"PATCH app-release failed ({r.status_code}): {r.text[:300]}")
        print(f"[OK] Updated '{RELEASE_ROW_ID}' row in {TABLE_NAME}.")
    else:
        r = requests.post(
            rest_base,
            headers=headers,
            json=[{"id": RELEASE_ROW_ID, "sort_order": -1, "published": True, "article": article}],
            timeout=20,
        )
        if r.status_code not in (200, 201, 204):
            raise RuntimeError(f"POST app-release failed ({r.status_code}): {r.text[:300]}")
        print(f"[OK] Inserted '{RELEASE_ROW_ID}' row in {TABLE_NAME}.")


def verify_public_release(supabase_url: str, manifest_url: str, apk_url: str, latest_apk_url: str, expected_version: str, expected_size: int) -> None:
    """Verify `app-release` REST query, `latest.json`, and APK public URLs are reachable without auth."""
    pub_key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or "sb_publishable_21QBigseTqPznRkNtFa3vQ_-OhNG-IB"
    rr = requests.get(
        f"{supabase_url}/rest/v1/{TABLE_NAME}?select=article&id=eq.{RELEASE_ROW_ID}&limit=1",
        headers={"apikey": pub_key, "Origin": "https://appassets.androidplatform.net"},
        timeout=15,
    )
    if rr.status_code != 200:
        raise RuntimeError(f"Anon app-release REST check failed ({rr.status_code}): {rr.text[:200]}")
    rows = rr.json()
    art = rows[0]["article"] if rows else {}
    if art.get("latestVersion") != expected_version:
        raise RuntimeError(f"app-release version mismatch: {art.get('latestVersion')} != {expected_version}")
    print(f"[VERIFY] app-release REST HTTP 200 | version={expected_version} | CORS={rr.headers.get('access-control-allow-origin', '')}")

    mr = requests.get(
        manifest_url,
        headers={"Origin": "https://appassets.androidplatform.net"},
        timeout=15,
    )
    if mr.status_code != 200:
        raise RuntimeError(f"Public latest.json check failed ({mr.status_code}): {mr.text[:200]}")
    data = mr.json()
    if data.get("latestVersion") != expected_version:
        raise RuntimeError(f"latest.json version mismatch: {data.get('latestVersion')} != {expected_version}")
    cors = mr.headers.get("access-control-allow-origin", "")
    print(f"[VERIFY] latest.json HTTP 200 | version={expected_version} | CORS={cors or '(none)'}")

    hr = requests.head(apk_url, timeout=15, allow_redirects=True)
    if hr.status_code != 200:
        raise RuntimeError(f"Public APK HEAD failed ({hr.status_code})")
    cl = int(hr.headers.get("content-length") or 0)
    if cl != expected_size:
        raise RuntimeError(f"Public APK size mismatch: {cl} != {expected_size}")
    print(f"[VERIFY] APK HTTP 200 | bytes={cl} | url={apk_url}")

    lr = requests.head(latest_apk_url, timeout=15, allow_redirects=True)
    if lr.status_code != 200:
        raise RuntimeError(f"Public latest APK HEAD failed ({lr.status_code})")
    lcl = int(lr.headers.get("content-length") or 0)
    if lcl != expected_size:
        raise RuntimeError(f"Public latest APK size mismatch: {lcl} != {expected_size}")
    print(f"[VERIFY] latest APK HTTP 200 | bytes={lcl} | url={latest_apk_url}")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Upload APK and latest.json to Supabase Storage `releases` bucket.")
    p.add_argument("--apk", type=Path, required=True, help="Path to the signed APK file.")
    p.add_argument("--version", required=True, help="Semantic version string, e.g. 0.4.6.")
    p.add_argument("--version-code", type=int, required=True, help="Android integer versionCode.")
    p.add_argument("--notes-zh", default="", help="Chinese release notes.")
    p.add_argument("--notes-en", default="", help="English release notes.")
    p.add_argument("--object-name", default=None, help="Optional APK filename in bucket (defaults to local filename).")
    p.add_argument("--download-page", default=DEFAULT_DOWNLOAD_PAGE, help="HTML download page URL opened by the app.")
    return p.parse_args()


def main() -> int:
    configure_stdio()
    args = parse_args()
    load_dotenv(BASE_DIR / ".env")
    supabase_url = (os.getenv("SUPABASE_URL") or DEFAULT_SUPABASE_URL).strip().rstrip("/")
    secret_key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not secret_key:
        print("[ERROR] Missing SUPABASE_SECRET_KEY in .env", file=sys.stderr)
        return 1
    if not SEMVER_RE.match(args.version):
        print("[ERROR] --version must match X.Y.Z", file=sys.stderr)
        return 1
    if not args.apk.is_file():
        print(f"[ERROR] APK not found: {args.apk}", file=sys.stderr)
        return 1

    apk_bytes = args.apk.read_bytes()
    obj_name = args.object_name or args.apk.name
    ensure_bucket(supabase_url, secret_key)

    apk_url = upload_object(supabase_url, secret_key, obj_name, apk_bytes, APK_MIME, cache_control="86400")
    latest_apk_url = upload_object(supabase_url, secret_key, LATEST_OBJECT_NAME, apk_bytes, APK_MIME, cache_control="60")
    published_at = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    manifest = {
        "latestVersion": args.version,
        "versionCode": args.version_code,
        "apkUrl": apk_url,
        "latestApkUrl": latest_apk_url,
        "downloadPageUrl": args.download_page,
        "fileSizeBytes": len(apk_bytes),
        "publishedAt": published_at,
        "notesZh": args.notes_zh,
        "notesEn": args.notes_en,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    manifest_url = upload_object(supabase_url, secret_key, "latest.json", manifest_bytes, JSON_MIME, cache_control="60")
    upsert_release_row(supabase_url, secret_key, manifest)

    verify_public_release(supabase_url, manifest_url, apk_url, latest_apk_url, args.version, len(apk_bytes))
    print(f"[DONE] Published V{args.version} (code {args.version_code}) to Supabase Storage & {TABLE_NAME}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
