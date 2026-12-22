"""Crawl official notices per school into isolated `crawled_notices/<school>/` folders."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

os.environ.setdefault("CRAWL4AI_NO_CLOUD_NOTICE", "1")

from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "sources_config.json"
PSB_ORIGIN = "https://www.psb-academy.edu.sg"
DEFAULT_SUPABASE_URL = "https://rgkjdnyvkpcrylaqfjgl.supabase.co"
DEFAULT_PUBLISHABLE_KEY = "sb_publishable_21QBigseTqPznRkNtFa3vQ_-OhNG-IB"

SCHOOL_SECTIONS: dict[str, dict[int, str]] = {
    "psb": {
        1: "官方公告板",
        2: "学生资源",
        3: "校园生活",
    },
}


def configure_stdio() -> None:
    """Ensure stdout/stderr support UTF-8 and line buffering."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)


def load_config(path: Path) -> dict[str, object]:
    """Load the user-editable sources_config.json file."""
    return json.loads(path.read_text(encoding="utf-8"))


def fetch_remote_psb_by_url() -> dict[str, dict[str, object]]:
    """Fetch existing PSB articles from Supabase keyed by normalized URL for incremental comparison."""
    try:
        from dotenv import load_dotenv

        load_dotenv(BASE_DIR / ".env")
    except Exception:
        pass
    supabase_url = (os.getenv("SUPABASE_URL") or DEFAULT_SUPABASE_URL).strip()
    key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_PUBLISHABLE_KEY") or DEFAULT_PUBLISHABLE_KEY).strip()
    headers = {"apikey": key}
    if not key.startswith(("sb_secret_", "sb_publishable_")):
        headers["Authorization"] = f"Bearer {key}"
    try:
        resp = requests.get(
            f"{supabase_url.rstrip('/')}/rest/v1/psb_member_news?select=article",
            headers=headers,
            timeout=15,
        )
        if resp.status_code != 200:
            return {}
        rows = resp.json()
    except Exception as exc:
        print(f"[WARN] Remote comparison baseline unavailable ({exc}); running full crawl.", file=sys.stderr)
        return {}
    by_url: dict[str, dict[str, object]] = {}
    for row in rows if isinstance(rows, list) else []:
        art = row.get("article") if isinstance(row, dict) else None
        if not isinstance(art, dict) or art.get("school") != "psb" or art.get("type") == "meta" or art.get("id") == "sync-meta":
            continue
        url = str(art.get("url") or "").strip()
        if url:
            by_url[normalize_url(url)] = art
    return by_url


def resolve_target_schools(cfg: dict[str, object], school_arg: str | None) -> list[str]:
    """Resolve which school keys to crawl based on CLI flag or active_schools config."""
    schools_cfg: dict[str, object] = cfg.get("schools") or {}  # type: ignore[assignment]
    if school_arg == "all":
        return list(schools_cfg.keys())
    if school_arg:
        if school_arg not in schools_cfg:
            raise ValueError(f"Unknown school '{school_arg}'. Available: {list(schools_cfg.keys())}")
        return [school_arg]
    active = cfg.get("active_schools") or list(schools_cfg.keys())
    return [str(s) for s in active if str(s) in schools_cfg]


def slugify(text: str) -> str:
    """Build a short filesystem-safe slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", text).strip("_")
    return cleaned[:80] or "notice"


def normalize_official_date(raw: str) -> str:
    """Normalize English date strings like '18th November, 2026' into ISO 'YYYY-MM-DD'."""
    s = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", raw.strip(), flags=re.I)
    s = re.sub(r"\s+", " ", s.replace(",", " "))
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return raw.strip()


def extract_official_date(text: str) -> str:
    """Extract the official publication date, preferring explicit 'Posted on:' labels."""
    posted = re.search(
        r"Posted\s+on\s*:?\s*\*?\*?\s*(\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]+,?\s+20\d{2})",
        text,
        flags=re.I,
    )
    if posted:
        return normalize_official_date(posted.group(1))
    generic = re.search(r"\b(\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]+,?\s+20\d{2})\b", text)
    if generic:
        return normalize_official_date(generic.group(1))
    iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    return iso.group(1) if iso else ""


def clean_markdown(raw_markdown: str, *, trim_to_heading: bool = False) -> str:
    """Trim navigation echoes, popups, and optional footer boilerplate from markdown output."""
    skip_exact = {"* 1", "Scroll Down", "Share this on:", "All items displayed.", "PreviousNext"}
    skip_substrings = (
        "TOP](javascript:void",
        "#close-popup)",
        "#close-lightbox)",
        "#uon-body)",
        "#uon-area-header-nav-toggle)",
    )
    footer_markers = (
        "quick links",
        "follow us",
        "subscribe to our",
        "related news",
        "related articles",
        "you may also like",
        "psb academy pte ltd",
        "back to top",
        "cpe reg",
        "erfp reg",
        "© 20",
    )
    lines = [
        line
        for line in raw_markdown.splitlines()
        if line.strip() not in skip_exact and not any(sub in line for sub in skip_substrings)
    ]
    if trim_to_heading:
        start_idx = 0
        for i, line in enumerate(lines):
            stripped = line.strip()
            if re.match(r"^(?:\*\s+)?#\s+", stripped) or stripped.lower().startswith("**posted on:**"):
                start_idx = i
                break
        if start_idx > 0:
            lines = lines[start_idx:]
        trimmed: list[str] = []
        for line in lines:
            low = line.strip().lower()
            if len(trimmed) >= 6 and any(m in low for m in footer_markers):
                break
            trimmed.append(line)
        lines = trimmed
    return "\n".join(lines).strip()


def normalize_url(url: str) -> str:
    """Strip query/fragment and trailing slash for deterministic deduplication."""
    clean = url.split("#", 1)[0].split("?", 1)[0].strip()
    if clean in (PSB_ORIGIN, f"{PSB_ORIGIN}/"):
        return PSB_ORIGIN
    return clean.rstrip("/")


def fetch_sitemap_locs(sitemap_url: str) -> tuple[bool, list[str]]:
    """Fetch `<loc>` URLs from an XML sitemap using regex to tolerate minor markup quirks."""
    try:
        resp = requests.get(sitemap_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        if resp.status_code != 200:
            return False, []
        locs = re.findall(r"<loc>(.*?)</loc>", resp.text)
        return True, [u.strip() for u in locs if u.strip()]
    except Exception as exc:
        print(f"[WARN] Sitemap fetch failed {sitemap_url}: {exc}", file=sys.stderr)
        return False, []


def extract_same_origin_links(html: str, base_url: str, origin: str) -> list[str]:
    """Extract normalized same-origin links from a page's main content container."""
    soup = BeautifulSoup(html, "html.parser")
    main_el = soup.select_one("div.mainContents") or soup.select_one("main") or soup.body or soup
    found: list[str] = []
    seen: set[str] = set()
    for anchor in main_el.find_all("a", href=True):
        raw_href = anchor["href"].strip()
        if not raw_href or raw_href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        joined = normalize_url(urljoin(base_url, raw_href))
        if not joined.startswith(origin):
            continue
        if joined in seen:
            continue
        seen.add(joined)
        found.append(joined)
    return found


def is_psb_permanent_url_allowed(url: str, cfg: dict[str, object]) -> bool:
    """Apply sources_config rules to decide whether a PSB URL belongs to permanent student pages."""
    norm = normalize_url(url)
    parsed = urlparse(norm)
    if f"{parsed.scheme}://{parsed.netloc}" != PSB_ORIGIN:
        return False
    path = parsed.path
    if not path or path == "/":
        return False

    exclude_prefixes = tuple(str(p).rstrip("/") for p in (cfg.get("sitemap_exclude_prefixes") or []))
    for ex in exclude_prefixes:
        if path == ex or path.startswith(ex + "/"):
            return False

    include_prefixes = tuple(str(p).rstrip("/") for p in (cfg.get("sitemap_include_prefixes") or []))
    if not any(path == inc or path.startswith(inc + "/") for inc in include_prefixes):
        return False

    sched_prefix = "/student-resources/class-schedules"
    if path == sched_prefix or path.startswith(sched_prefix + "/"):
        if path == sched_prefix:
            return False
        uni_slug = path[len(sched_prefix) + 1 :].split("/", 1)[0]
        allowed_unis = {str(u) for u in (cfg.get("class_schedule_allow_unis") or [])}
        if uni_slug not in allowed_unis:
            return False

    return True


def psb_permanent_kind(url: str, cfg: dict[str, object]) -> int:
    """Assign PSB permanent page section strictly by its official website URL path (no AI/keyword guessing)."""
    path = urlparse(normalize_url(url)).path
    campus_prefixes = tuple(str(p).rstrip("/") for p in (cfg.get("campus_life_url_prefixes") or []))
    if any(path == pref or path.startswith(pref + "/") for pref in campus_prefixes):
        return 3
    return 2


def make_run_config() -> CrawlerRunConfig:
    """Create a fast Crawl4AI run config that skips heavy media waits and strips chrome."""
    return CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        word_count_threshold=5,
        wait_until="domcontentloaded",
        page_timeout=20000,
        delay_before_return_html=0.2,
        wait_for_images=False,
        verbose=False,
        excluded_tags=["header", "nav", "footer"],
        excluded_selector="#ai-chat-frame-container, .common-banner-slider .slick-dots",
    )


def extract_psb_banner(html: str) -> str:
    """Extract top campus closure or urgent student notice banner from PSB homepage HTML."""
    soup = BeautifulSoup(html, "html.parser")
    lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
    for idx, line in enumerate(lines):
        if any(kw in line.lower() for kw in ("campus closure", "important notice", "closed from")):
            snippet = " ".join(lines[idx : idx + 5])
            if len(snippet) > 25:
                return snippet
    return ""


def extract_psb_homepage_featured(html: str) -> set[str]:
    """Return official notice URLs featured on PSB homepage carousel or upcoming events."""
    soup = BeautifulSoup(html, "html.parser")
    featured: set[str] = set()
    for anchor in soup.select(".common-banner-slider a[href], .upcoming-events a[href], a[href*='virtual-notice-board']"):
        href = urljoin(PSB_ORIGIN, anchor["href"].strip()).split("?", 1)[0].rstrip("/")
        if href.startswith(PSB_ORIGIN):
            featured.add(href)
    return featured


def extract_psb_board_cards(
    html: str,
    prefix: str,
    exclude_tags: set[str],
    exclude_url_keywords: tuple[str, ...],
) -> list[dict[str, str]]:
    """Extract PSB Events or Newsroom cards along with their official tag and audience."""
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one("div.mainContents") or soup.body or soup
    seen: set[str] = set()
    items: list[dict[str, str]] = []

    for anchor in container.find_all("a", href=True):
        href = urljoin(PSB_ORIGIN, anchor["href"].strip())
        parsed = urlparse(href)
        path = parsed.path.rstrip("/")
        if f"{parsed.scheme}://{parsed.netloc}" != PSB_ORIGIN:
            continue
        if not path.startswith(prefix) or path == prefix.rstrip("/"):
            continue
        if any(kw in path.lower() for kw in exclude_url_keywords):
            continue
        if href in seen:
            continue

        li = anchor.find_parent("li")
        card_parts = list(li.stripped_strings) if li else list(anchor.stripped_strings)
        card_text = " ".join(card_parts)
        official_tag = (
            card_parts[0]
            if card_parts and card_parts[0] in ("Press Releases", "News Reports", "Career Services", "Student Life", "Alumni Engagement")
            else ""
        )
        if official_tag in exclude_tags:
            continue
        if "open to:" in card_text.lower() and "current student" not in card_text.lower():
            continue

        seen.add(href)
        items.append({"url": href, "official_tag": official_tag, "card_text": card_text})
    return items


def extract_psb_highlights(html: str, exclude_tags: set[str]) -> list[dict[str, object]]:
    """Extract PSB Highlights cards along with their official badge tag."""
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one("div.mainContents") or soup.body or soup
    known_tags = (
        "Spotlight",
        "International Office",
        "Student Care & Guidance",
        "Student Life",
        "Career Services",
        "Alumni Engagement",
    )
    records: list[dict[str, object]] = []
    seen: set[str] = set()

    for li in container.find_all("li"):
        parts = list(li.stripped_strings)
        text = " ".join(parts)
        if len(text) < 40:
            continue
        official_tag = next((tag for tag in known_tags if parts and parts[0] == tag), "")
        if not official_tag:
            official_tag = next((tag for tag in known_tags if text.startswith(tag)), "")
        if official_tag in exclude_tags:
            continue

        heading = li.find(["h2", "h3", "h4", "strong", "b"])
        title = heading.get_text(" ", strip=True) if heading else text[:80]
        if title in seen:
            continue
        seen.add(title)

        anchor = li.find("a", href=True)
        raw_url = urljoin(PSB_ORIGIN, anchor["href"].strip()) if anchor else f"{PSB_ORIGIN}/virtual-notice-board/highlights"
        if not raw_url.startswith(PSB_ORIGIN):
            raw_url = f"{PSB_ORIGIN}/virtual-notice-board/highlights"

        records.append(
            {
                "title": title,
                "url": raw_url,
                "content": text,
                "official_tag": official_tag or "Student Life",
                "pinned": official_tag == "Spotlight",
            }
        )
    return records


def save_item_markdown(items_dir: Path, slug: str, meta: dict[str, object], body: str) -> Path:
    """Write a cleaned notice markdown file with frontmatter."""
    items_dir.mkdir(parents=True, exist_ok=True)
    path = items_dir / f"{slug}.md"
    lines = [f"{k}: {v}" for k, v in meta.items() if v not in ("", None)]
    path.write_text("---\n" + "\n".join(lines) + f"\n---\n\n{body}\n", encoding="utf-8")
    return path


def http_page_state(res: object) -> str:
    """Classify a crawl result as 'ok', 'gone' (404/410 deleted), or 'error' (network/403/5xx)."""
    if not getattr(res, "success", False):
        return "error"
    code = getattr(res, "status_code", None)
    if isinstance(code, int):
        if code in (404, 410):
            return "gone"
        if code >= 400:
            return "error"
    md_lower = str(getattr(res, "markdown", "") or "").strip().lower()
    if "404 - file or directory not found" in md_lower or md_lower.startswith("# 404"):
        return "gone"
    return "ok"


async def fetch_with_retry(crawler: AsyncWebCrawler, url: str, config: CrawlerRunConfig):
    """Fetch a URL once and retry briefly on transient network reset."""
    res = await crawler.arun(url=url, config=config)
    if res.success:
        return res
    await asyncio.sleep(0.6)
    return await crawler.arun(url=url, config=config)


async def fetch_many(
    crawler: AsyncWebCrawler,
    urls: list[str],
    config: CrawlerRunConfig,
    *,
    concurrency: int = 4,
) -> list[object]:
    """Fetch multiple URLs concurrently while bounding active pages for 2 GB memory safety."""
    sem = asyncio.Semaphore(max(1, concurrency))

    async def _one(target_url: str):
        async with sem:
            return await fetch_with_retry(crawler, target_url, config)

    return await asyncio.gather(*(_one(u) for u in urls))


def make_record(
    school_key: str,
    school_label: str,
    kind: int,
    title: str,
    url: str,
    content: str,
    fetched_at: str,
    *,
    official_tag: str = "",
    important: bool = False,
    pinned: bool = False,
    is_permanent: bool = False,
    source_key: str = "",
    date: str = "",
    file_path: str = "",
) -> dict[str, object]:
    """Build a normalized per-school notice record using the website's own sections."""
    sections = SCHOOL_SECTIONS.get(school_key, SCHOOL_SECTIONS["psb"])
    return {
        "school_key": school_key,
        "school": school_label,
        "source_key": source_key,
        "official_tag": official_tag,
        "kind": kind,
        "category": sections[kind],
        "important": important,
        "pinned": pinned,
        "is_permanent": is_permanent,
        "title": title,
        "date": date,
        "url": url,
        "file": file_path,
        "content_markdown": content,
        "fetched_at": fetched_at,
    }


def write_school_outputs(
    school_dir: Path,
    school_key: str,
    school_name: str,
    notices: list[dict[str, object]],
    source_status: dict[str, bool],
    fetched_at: str,
) -> None:
    """Persist one school's notices, crawl status, and readable summary in its own folder."""
    school_dir.mkdir(parents=True, exist_ok=True)
    (school_dir / "crawl_status.json").write_text(
        json.dumps({"school": school_key, "fetched_at": fetched_at, "sources": source_status}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (school_dir / "notices.json").write_text(
        json.dumps(notices, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# {school_name} 学生通知汇总",
        "",
        f"- 学校标识：`{school_key}`",
        f"- 抓取时间：`{fetched_at}`",
        f"- 共收录：**{len(notices)}** 条",
        "",
    ]
    for item in notices:
        pin_badge = "[置顶] " if item.get("pinned") else ""
        date_str = f"（{item['date']}）" if item.get("date") else ""
        preview = str(item.get("content_markdown") or "").strip()[:450]
        lines.extend(
            [
                f"## {pin_badge}[{item['category']} | {item.get('official_tag') or '-'}] {item['title']}{date_str}",
                f"- 原文：{item['url']}",
                "",
                preview,
                "",
                "---",
                "",
            ]
        )
    (school_dir / "notices_汇总.md").write_text("\n".join(lines), encoding="utf-8")


async def discover_psb_permanent_urls(
    crawler: AsyncWebCrawler,
    run_config: CrawlerRunConfig,
    cfg: dict[str, object],
    status: dict[str, bool],
) -> list[str]:
    """Discover PSB permanent student pages from sitemap.xml plus hub page links."""
    candidates: set[str] = set()
    sitemap_url = str(cfg.get("sitemap_url") or "")
    if sitemap_url:
        ok_sm, sm_locs = fetch_sitemap_locs(sitemap_url)
        status["psb_sitemap"] = ok_sm
        for loc in sm_locs:
            if is_psb_permanent_url_allowed(loc, cfg):
                candidates.add(normalize_url(loc))

    hub_urls = [str(u) for u in (cfg.get("hub_urls") or [])]
    hub_results = await fetch_many(crawler, hub_urls, run_config, concurrency=3) if hub_urls else []
    for idx, (hub_url, res) in enumerate(zip(hub_urls, hub_results), start=1):
        hub_key = f"psb_hub_{idx}"
        status[hub_key] = bool(res.success)
        if not res.success:
            print(f"[WARN] PSB hub failed {hub_url}: {res.error_message}", file=sys.stderr)
            continue
        candidates.add(normalize_url(hub_url))
        for link in extract_same_origin_links(res.html, hub_url, PSB_ORIGIN):
            if is_psb_permanent_url_allowed(link, cfg):
                candidates.add(normalize_url(link))

    return sorted(candidates)


async def crawl_psb_school(
    crawler: AsyncWebCrawler,
    run_config: CrawlerRunConfig,
    cfg: dict[str, object],
    school_dir: Path,
    limit: int,
    fetched_at: str,
    *,
    full: bool = False,
) -> list[dict[str, object]]:
    """Crawl PSB Academy incrementally: inspect 7 discovery pages, compare vs Supabase, fetch only diffs."""
    items_dir = school_dir / "items"
    exclude_tags = set(cfg.get("exclude_official_tags") or [])  # type: ignore[arg-type]
    exclude_urls = tuple(cfg.get("exclude_url_keywords") or [])  # type: ignore[arg-type]
    remote_psb = {} if full else fetch_remote_psb_by_url()
    if remote_psb:
        print(f"[psb] Loaded {len(remote_psb)} existing PSB items from Supabase for comparison.", flush=True)

    sources = {
        "psb_home_banner": str(cfg["homepage_banner"]),
        "psb_events": str(cfg["events"]),
        "psb_highlights": str(cfg["highlights"]),
        "psb_newsroom": str(cfg["newsroom"]),
        "psb_campus_faq": str(cfg["campus_faq"]),
    }
    pages: dict[str, object] = {}
    status: dict[str, bool] = {}

    print(f"[psb] Phase 1: Fetching {len(sources)} entry pages + hub discovery...", flush=True)
    source_items = list(sources.items())
    source_results = await fetch_many(crawler, [u for _, u in source_items], run_config, concurrency=4)
    for (key, url), res in zip(source_items, source_results):
        st = http_page_state(res)
        status[key] = st != "error"
        if st != "ok":
            if st == "error":
                print(f"[WARN] PSB failed {url}: {getattr(res, 'error_message', None) or getattr(res, 'status_code', '')}", file=sys.stderr)
            continue
        pages[key] = res

    featured_urls = (
        extract_psb_homepage_featured(pages["psb_home_banner"].html)
        if "psb_home_banner" in pages
        else set()
    )

    notices: list[dict[str, object]] = []
    reused_count = 0
    fetched_count = len(pages)

    if "psb_home_banner" in pages:
        banner = extract_psb_banner(pages["psb_home_banner"].html)
        if banner:
            path = save_item_markdown(items_dir, "psb_homepage_notice", {"school": "PSB", "kind": 1, "official_tag": "Homepage Banner", "pinned": True, "url": PSB_ORIGIN, "fetched_at": fetched_at}, banner)
            notices.append(
                make_record("psb", "PSB", 1, "PSB 校区年终假期闭校通知", f"{PSB_ORIGIN}/", banner, fetched_at, official_tag="Homepage Banner", important=True, pinned=True, source_key="psb_home_banner", file_path=str(path))
            )

    if "psb_campus_faq" in pages:
        res = pages["psb_campus_faq"]
        md = clean_markdown(str(res.markdown or ""))
        path = save_item_markdown(items_dir, "psb_campus_faq", {"school": "PSB", "kind": 1, "official_tag": "Campus FAQ", "pinned": True, "url": sources["psb_campus_faq"], "fetched_at": fetched_at}, md)
        notices.append(
            make_record("psb", "PSB", 1, "PSB 新校区搬迁常见问题 (New Campuses FAQ)", sources["psb_campus_faq"], md, fetched_at, official_tag="Campus FAQ", important=True, pinned=True, is_permanent=True, source_key="psb_campus_faq", date="2026-09-29", file_path=str(path))
        )

    detail_specs: list[tuple[str, int, dict[str, str]]] = []
    if "psb_events" in pages:
        for item in extract_psb_board_cards(pages["psb_events"].html, "/virtual-notice-board/events/", exclude_tags, exclude_urls)[:limit]:
            detail_specs.append(("psb_events", 1, item))
    if "psb_newsroom" in pages:
        for item in extract_psb_board_cards(pages["psb_newsroom"].html, "/virtual-notice-board/newsroom/", exclude_tags, exclude_urls)[:limit]:
            detail_specs.append(("psb_newsroom", 1, item))

    new_detail_specs: list[tuple[str, int, dict[str, str]]] = []
    for src_key, section_kind, meta in detail_specs:
        norm_u = normalize_url(meta["url"])
        is_pinned = norm_u in featured_urls or src_key == "psb_events"
        if not full and norm_u in remote_psb:
            art = remote_psb[norm_u]
            rec = make_record(
                "psb",
                "PSB",
                section_kind,
                str(art.get("title") or norm_u.rsplit("/", 1)[-1]),
                norm_u,
                "",
                fetched_at,
                official_tag=meta["official_tag"] or str(art.get("tag") or "").removeprefix("置顶 · "),
                important=(section_kind == 1 or is_pinned),
                pinned=is_pinned,
                source_key=src_key,
                date=str(art.get("date") or ""),
            )
            rec["reused_article"] = art
            notices.append(rec)
            reused_count += 1
        else:
            new_detail_specs.append((src_key, section_kind, meta))

    if new_detail_specs:
        print(f"[psb] Phase 2a: Fetching {len(new_detail_specs)} new news/event detail pages...", flush=True)
        fetched_count += len(new_detail_specs)
    detail_results = await fetch_many(crawler, [m["url"] for _, _, m in new_detail_specs], run_config, concurrency=4) if new_detail_specs else []
    for (src_key, section_kind, meta), res in zip(new_detail_specs, detail_results):
        st = http_page_state(res)
        if st == "error":
            status[src_key] = False
            continue
        if st == "gone":
            continue
        md = clean_markdown(str(res.markdown or ""), trim_to_heading=True)
        soup = BeautifulSoup(res.html, "html.parser")
        h1 = soup.select_one("div.mainContents h1") or soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else meta["url"].rsplit("/", 1)[-1]
        official_tag = meta["official_tag"] or ("Events" if src_key == "psb_events" else "Press Releases")
        kind = section_kind
        is_pinned = meta["url"].rstrip("/") in featured_urls or src_key == "psb_events"
        pub_date = extract_official_date(md) or extract_official_date(meta["card_text"])
        slug = slugify(f"psb_{kind}_{meta['url'].rsplit('/', 1)[-1]}")
        path = save_item_markdown(items_dir, slug, {"school": "PSB", "kind": kind, "official_tag": official_tag, "pinned": is_pinned, "title": title, "url": meta["url"], "fetched_at": fetched_at}, md)
        notices.append(
            make_record("psb", "PSB", kind, title, meta["url"], md, fetched_at, official_tag=official_tag, important=(kind == 1 or is_pinned), pinned=is_pinned, source_key=src_key, date=pub_date, file_path=str(path))
        )

    if "psb_highlights" in pages:
        for item in extract_psb_highlights(pages["psb_highlights"].html, exclude_tags)[:limit]:
            official_tag = str(item["official_tag"])
            kind = 1
            is_pinned = bool(item.get("pinned"))
            notices.append(
                make_record("psb", "PSB", kind, str(item["title"]), str(item["url"]), str(item["content"]), fetched_at, official_tag=official_tag, important=is_pinned, pinned=is_pinned, source_key="psb_highlights")
            )

    # Compare discovered permanent URLs against existing Supabase records and fetch only new/unseen pages.
    permanent_urls = await discover_psb_permanent_urls(crawler, run_config, cfg, status)
    visited_final: set[str] = {normalize_url(str(n["url"])) for n in notices}
    perm_to_fetch: list[str] = []
    for perm_url in permanent_urls:
        if perm_url in visited_final:
            continue
        if not full and perm_url in remote_psb:
            art = remote_psb[perm_url]
            visited_final.add(perm_url)
            kind = psb_permanent_kind(perm_url, cfg)
            rec = make_record(
                "psb",
                "PSB",
                kind,
                str(art.get("title") or perm_url.rsplit("/", 1)[-1]),
                perm_url,
                "",
                fetched_at,
                official_tag=str(art.get("tag") or ("Campus Life" if kind == 3 else "Student Resources")),
                important=False,
                pinned=False,
                is_permanent=True,
                source_key="psb_permanent",
                date=str(art.get("date") or ""),
            )
            rec["reused_article"] = art
            notices.append(rec)
            reused_count += 1
        else:
            perm_to_fetch.append(perm_url)

    if perm_to_fetch:
        print(f"[psb] Phase 2b: Fetching {len(perm_to_fetch)} new/redirected permanent pages...", flush=True)
        fetched_count += len(perm_to_fetch)
    perm_results = await fetch_many(crawler, perm_to_fetch, run_config, concurrency=4) if perm_to_fetch else []
    perm_ok = True
    for perm_url, res in zip(perm_to_fetch, perm_results):
        st = http_page_state(res)
        if st == "error":
            perm_ok = False
            print(f"[WARN] PSB permanent failed {perm_url}: {getattr(res, 'error_message', None) or getattr(res, 'status_code', '')}", file=sys.stderr)
            continue
        if st == "gone":
            continue
        final_url = normalize_url(str(res.redirected_url or perm_url))
        if final_url in visited_final or not is_psb_permanent_url_allowed(final_url, cfg):
            continue
        visited_final.add(final_url)
        md = clean_markdown(str(res.markdown or ""), trim_to_heading=True)
        if len(md) < 80:
            continue
        soup = BeautifulSoup(res.html, "html.parser")
        h1 = soup.select_one("div.mainContents h1") or soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else final_url.rsplit("/", 1)[-1]
        kind = psb_permanent_kind(final_url, cfg)
        section_tag = "Campus Life" if kind == 3 else "Student Resources"
        slug = slugify(f"psb_perm_{final_url.rsplit('/', 1)[-1]}")
        path = save_item_markdown(items_dir, slug, {"school": "PSB", "kind": kind, "official_tag": section_tag, "pinned": False, "title": title, "url": final_url, "fetched_at": fetched_at}, md)
        notices.append(
            make_record("psb", "PSB", kind, title, final_url, md, fetched_at, official_tag=section_tag, important=False, pinned=False, is_permanent=True, source_key="psb_permanent", file_path=str(path))
        )

    # Verify any remote PSB URL that disappeared from live discovery so transient errors never trigger false deletion.
    if remote_psb:
        missing_urls = [
            u
            for u in remote_psb
            if u not in visited_final and "/virtual-notice-board/highlights" not in u
        ]
        if missing_urls:
            print(f"[psb] Phase 2c: Verifying {len(missing_urls)} disappeared URL(s)...", flush=True)
            fetched_count += len(missing_urls)
            miss_results = await fetch_many(crawler, missing_urls, run_config, concurrency=4)
            for m_url, res in zip(missing_urls, miss_results):
                st = http_page_state(res)
                if st == "error":
                    perm_ok = False
                    if "/virtual-notice-board/" in m_url:
                        status["psb_newsroom"] = False
                        status["psb_events"] = False
                    print(f"[WARN] Disappeared URL check errored ({m_url}); protecting remote row.", file=sys.stderr)

    status["psb_permanent"] = perm_ok and bool(permanent_urls)
    print(f"[psb] Compare summary: {reused_count} reused unchanged, {fetched_count} browser pages fetched.", flush=True)

    write_school_outputs(school_dir, "psb", str(cfg.get("display_name") or "PSB Academy"), notices, status, fetched_at)
    return notices


async def run_all(school_arg: str | None, limit: int, out_dir: Path, config_path: Path, *, full: bool = False) -> dict[str, int]:
    """Run crawlers per school with isolated browser lifecycles to keep container RAM below 2 GB."""
    cfg = load_config(config_path)
    targets = resolve_target_schools(cfg, school_arg)
    schools_cfg: dict[str, dict[str, object]] = cfg["schools"]  # type: ignore[assignment]
    fetched_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    extra_args = ["--disable-dev-shm-usage"]
    if sys.platform.startswith("linux"):
        extra_args.extend(["--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu"])

    browser_config = BrowserConfig(
        headless=True,
        browser_type="chromium",
        ignore_https_errors=True,
        light_mode=True,
        memory_saving_mode=True,
        max_pages_before_recycle=30,
        verbose=False,
        extra_args=extra_args,
    )
    run_config = make_run_config()
    counts: dict[str, int] = {}

    for school_key in targets:
        if school_key != "psb":
            continue
        school_dir = out_dir / school_key
        async with AsyncWebCrawler(config=browser_config) as crawler:
            res = await crawl_psb_school(crawler, run_config, schools_cfg[school_key], school_dir, limit, fetched_at, full=full)
        counts[school_key] = len(res)
        print(f"[OK] [{school_key}] Crawled {len(res)} notices into {school_dir}", flush=True)

    return counts


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="按学校分目录抓取官网通知（默认读取 sources_config.json 中的 active_schools）。")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="配置文件路径。")
    parser.add_argument("--school", default=None, help="指定学校（如 uon、psb 或 all；留空则用 active_schools）。")
    parser.add_argument("--limit", type=int, default=20, help="每个动态公告栏目最多抓取条数（默认 20）。")
    parser.add_argument(
        "--out",
        type=Path,
        default=BASE_DIR / "crawled_notices",
        help="输出根目录（默认 crawled_notices）。",
    )
    parser.add_argument("--full", action="store_true", help="强制全量重抓所有常驻与动态页面（默认先对比 Supabase，仅抓新增/变化页）。")
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    configure_stdio()
    args = parse_args()
    asyncio.run(run_all(args.school, args.limit, args.out, args.config, full=args.full))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
