"""Crawl PSB Academy and UON official web pages into clean Markdown using Crawl4AI."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# Suppress promotional banner during script runs.
os.environ.setdefault("CRAWL4AI_NO_CLOUD_NOTICE", "1")

from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

PRESETS: dict[str, str] = {
    "res": "https://www.psb-academy.edu.sg/student-resources",
    "contact": "https://www.psb-academy.edu.sg/contact-hours",
    "campus": "https://www.psb-academy.edu.sg/visit-us/campus-locations",
    "forms": "https://www.psb-academy.edu.sg/student-resources/student-services/forms/",
    "pay": "https://www.psb-academy.edu.sg/student-resources/student-services/modes-of-payment",
    "care": "https://www.psb-academy.edu.sg/student-resources/student-care",
    "int": "https://www.psb-academy.edu.sg/apply-now/international-students",
    "sg": "https://www.psb-academy.edu.sg/new-to-singapore",
    "ins": "https://www.psb-academy.edu.sg/student-resources/student-insurance/",
    "cal": "https://www.newcastle.edu.au/our-uni/academic-calendar",
    "ori": "https://www.newcastle.edu.au/study/new-students/orientation/singapore-orientation",
}


def configure_stdio() -> None:
    """Ensure stdout/stderr can print Chinese and special characters on Windows."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def slug_for_url(url: str, label: str | None = None) -> str:
    """Build a safe filesystem slug from a preset label or URL."""
    base = label or re.sub(r"^https?://", "", url)
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("_")
    return (slug[:80] or "page")


def resolve_targets(args: argparse.Namespace) -> list[tuple[str | None, str]]:
    """Resolve CLI targets into (optional_label, url) pairs."""
    if args.all_presets:
        return list(PRESETS.items())
    if args.presets:
        return [(name, PRESETS[name]) for name in args.presets]
    if args.urls:
        return [(None, url) for url in args.urls]
    return [("res", PRESETS["res"])]


async def crawl_targets(
    targets: list[tuple[str | None, str]],
    output_dir: Path,
) -> list[dict[str, object]]:
    """Crawl each target URL and save its Markdown output and metadata."""
    output_dir.mkdir(parents=True, exist_ok=True)
    browser_config = BrowserConfig(
        headless=True,
        browser_type="chromium",
        ignore_https_errors=True,
        light_mode=True,
    )
    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=10,
        excluded_tags=["header", "nav", "footer"],
        excluded_selector="#ai-chat-frame-container",
    )

    records: list[dict[str, object]] = []
    async with AsyncWebCrawler(config=browser_config) as crawler:
        for label, url in targets:
            result = await crawler.arun(url=url, config=run_config)
            fetched_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
            metadata = result.metadata or {}
            title = str(metadata.get("title") or "").strip()

            if not result.success:
                records.append(
                    {
                        "label": label,
                        "url": url,
                        "success": False,
                        "status_code": result.status_code,
                        "error": result.error_message or "Unknown crawl error",
                        "fetched_at": fetched_at,
                    }
                )
                continue

            markdown_text = str(result.markdown or "").strip()
            filename = f"{slug_for_url(url, label)}.md"
            file_path = output_dir / filename
            header = "\n".join(
                [
                    "---",
                    f"title: {title or filename}",
                    f"url: {result.redirected_url or url}",
                    f"status_code: {result.status_code}",
                    f"fetched_at: {fetched_at}",
                    "---",
                    "",
                ]
            )
            file_path.write_text(header + markdown_text + "\n", encoding="utf-8")

            records.append(
                {
                    "label": label,
                    "url": url,
                    "final_url": result.redirected_url or url,
                    "title": title,
                    "success": True,
                    "status_code": result.status_code,
                    "chars": len(markdown_text),
                    "file": str(file_path),
                    "fetched_at": fetched_at,
                }
            )

    index_path = output_dir / "index.json"
    index_path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return records


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="使用 Crawl4AI 抓取 PSB / UON 官方页面并保存为 Markdown。",
    )
    parser.add_argument(
        "urls",
        nargs="*",
        help="要抓取的网页 URL；留空时默认抓取 PSB 学生资源页 (res)。",
    )
    parser.add_argument(
        "--preset",
        dest="presets",
        action="append",
        choices=sorted(PRESETS.keys()),
        help="按预设别名抓取（可多次指定），如 --preset res --preset campus。",
    )
    parser.add_argument(
        "--all-presets",
        action="store_true",
        help="抓取内置的全部 PSB / UON 常用官网页面。",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent / "crawled_pages",
        help="输出目录（默认为当前文件夹下的 crawled_pages）。",
    )
    return parser.parse_args()


def main() -> int:
    """Run the crawler CLI and report per-URL results."""
    configure_stdio()
    args = parse_args()
    targets = resolve_targets(args)
    records = asyncio.run(crawl_targets(targets, args.out))

    failed = 0
    for item in records:
        if item["success"]:
            print(f"[OK] {item['url']} -> {item['file']} ({item['chars']} chars)")
        else:
            failed += 1
            print(f"[FAIL] {item['url']} -> {item['error']}", file=sys.stderr)

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
