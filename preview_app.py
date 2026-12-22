"""Serve the PSB 留学助手 assets locally in a desktop phone-frame preview."""

from __future__ import annotations

import argparse
import functools
import json
import mimetypes
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
SYNCED_FEED_PATH = BASE_DIR / "crawled_notices" / "apk_feed_synced.json"

PREVIEW_SHELL_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>PSB 留学助手 · 本地电脑预览</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 14px;
      padding: 20px;
      font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
      background: #eef2f7;
      color: #172033;
    }
    .bar {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      justify-content: center;
      font-size: 14px;
    }
    .badge {
      background: #2563eb;
      color: #fff;
      padding: 4px 10px;
      border-radius: 999px;
      font-weight: 600;
      font-size: 12px;
    }
    .btn {
      border: 1px solid #cbd5e1;
      background: #fff;
      color: #172033;
      padding: 6px 12px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 13px;
      text-decoration: none;
    }
    .btn:hover { background: #f8fafc; }
    .btn.active {
      background: #2563eb;
      border-color: #2563eb;
      color: #fff;
      font-weight: 600;
    }
    .device {
      width: 393px;
      height: 844px;
      max-height: calc(100vh - 104px);
      border-radius: 38px;
      padding: 10px;
      background: #111827;
      box-shadow: 0 24px 60px rgba(15, 23, 42, 0.25);
    }
    iframe {
      width: 100%;
      height: 100%;
      border: 0;
      border-radius: 28px;
      background: #f5f7fb;
    }
  </style>
</head>
<body>
  <div class="bar">
    <span class="badge">本地预览 V0.4.8</span>
    <button class="btn" id="mode-local" type="button" onclick="setMode('local')">本地爬虫全量（含置顶）</button>
    <button class="btn" id="mode-cloud" type="button" onclick="setMode('cloud')">线上 Supabase 原数据</button>
    <button class="btn" type="button" onclick="reloadFrame()">刷新界面</button>
    <a class="btn" href="/app/index.html" target="_blank" rel="noopener">全屏查看</a>
  </div>
  <div class="device">
    <iframe id="frame" src="/app/index.html" title="PSB 留学助手预览"></iframe>
  </div>
  <script>
    const MODE_KEY = 'psb_preview_mode_v1';
    const NEWS_KEY = 'psb_preview_news_v1';
    function currentMode() {
      return localStorage.getItem(MODE_KEY) || 'local';
    }
    function syncButtons() {
      const m = currentMode();
      document.getElementById('mode-local').classList.toggle('active', m === 'local');
      document.getElementById('mode-cloud').classList.toggle('active', m === 'cloud');
    }
    function reloadFrame() {
      document.getElementById('frame').contentWindow.location.reload();
    }
    function setMode(mode) {
      localStorage.setItem(MODE_KEY, mode);
      localStorage.removeItem(NEWS_KEY);
      syncButtons();
      reloadFrame();
    }
    syncButtons();
  </script>
</body>
</html>
"""

PREVIEW_PHONE_JS = """'use strict';
(() => {
  const STATE_KEY = 'psb_preview_state_v1';
  const NEWS_KEY = 'psb_preview_news_v1';
  const MODE_KEY = 'psb_preview_mode_v1';
  const PHOTO_PREFIX = 'psb_preview_photo_v1_';

  function notify(msg) {
    const el = document.getElementById('feedback');
    if (el) {
      el.textContent = msg;
      setTimeout(() => {
        if (el.textContent === msg) el.textContent = '';
      }, 2200);
    }
  }

  const nativeFetch = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : (input && input.url) || '';
    const mode = localStorage.getItem(MODE_KEY) || 'local';
    if (mode === 'local' && url.includes('psb_member_news') && !url.includes('id=eq.app-release')) {
      return nativeFetch('/local-feed.json', { cache: 'no-store' });
    }
    return nativeFetch(input, init);
  };

  window.Phone = {
    read() {
      return localStorage.getItem(STATE_KEY) || '{}';
    },
    save(jsonStr) {
      try {
        localStorage.setItem(STATE_KEY, String(jsonStr || '{}'));
        return true;
      } catch {
        return false;
      }
    },
    readNews() {
      const mode = localStorage.getItem(MODE_KEY) || 'local';
      if (mode === 'local') return '[]';
      return localStorage.getItem(NEWS_KEY) || '[]';
    },
    cacheNews(jsonStr) {
      try {
        if ((localStorage.getItem(MODE_KEY) || 'local') !== 'local') {
          localStorage.setItem(NEWS_KEY, String(jsonStr || '[]'));
        }
      } catch {}
    },
    open(url) {
      if (url) window.open(url, '_blank', 'noopener');
    },
    openAttendance() {
      notify('预览模式：手机端将打开 Qwickly Attendance');
    },
    clearCache() {
      localStorage.removeItem(NEWS_KEY);
      notify('已清理临时资讯缓存');
    },
    share() {
      notify('预览模式：手机端将调用系统分享');
    },
    photo(name, data) {
      try {
        localStorage.setItem(PHOTO_PREFIX + name, String(data || ''));
        return true;
      } catch {
        return false;
      }
    },
    discard(name) {
      localStorage.removeItem(PHOTO_PREFIX + name);
    },
  };
})();
"""


class PreviewHandler(BaseHTTPRequestHandler):
    """Serve the desktop phone-frame wrapper, assets directory, and local synced feed."""

    def __init__(self, *args, assets_dir: Path, synced_feed_path: Path, **kwargs):
        self.assets_dir = assets_dir
        self.synced_feed_path = synced_feed_path
        super().__init__(*args, **kwargs)

    def send_bytes(self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self.send_bytes(PREVIEW_SHELL_HTML.encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/preview_phone.js":
            self.send_bytes(PREVIEW_PHONE_JS.encode("utf-8"), "application/javascript; charset=utf-8")
            return
        if path == "/local-feed.json":
            if self.synced_feed_path.is_file():
                from datetime import datetime, timedelta, timezone

                items = json.loads(self.synced_feed_path.read_text(encoding="utf-8"))
                rows = [{"article": entry["article"]} for entry in items if isinstance(entry, dict) and "article" in entry]
                mtime = datetime.fromtimestamp(self.synced_feed_path.stat().st_mtime, timezone(timedelta(hours=8))).isoformat(timespec="seconds")
                rows.append({"article": {"id": "sync-meta", "type": "meta", "school": "psb", "kind": 0, "lastCheckedAt": mtime, "todayNewCount": 0}})
            else:
                rows = []
            self.send_bytes(json.dumps(rows, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            return
        if path == "/app" or path == "/app/":
            path = "/app/index.html"
        if path.startswith("/app/"):
            rel = path[len("/app/") :]
            target = (self.assets_dir / rel).resolve()
            if not target.is_relative_to(self.assets_dir.resolve()) or not target.is_file():
                self.send_bytes(b"Not Found", "text/plain; charset=utf-8", HTTPStatus.NOT_FOUND)
                return
            data = target.read_bytes()
            if rel == "index.html":
                html = data.decode("utf-8")
                html = html.replace(
                    "connect-src https://rgkjdnyvkpcrylaqfjgl.supabase.co;",
                    "connect-src 'self' https://rgkjdnyvkpcrylaqfjgl.supabase.co;",
                    1,
                )
                injected = html.replace(
                    '<script src="data.js">',
                    '<script src="/preview_phone.js"></script><script src="data.js">',
                    1,
                )
                self.send_bytes(injected.encode("utf-8"), "text/html; charset=utf-8")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            if target.suffix in (".js", ".css", ".html"):
                ctype = f"{ctype or 'text/plain'}; charset=utf-8"
            self.send_bytes(data, ctype or "application/octet-stream")
            return

        self.send_bytes(b"Not Found", "text/plain; charset=utf-8", HTTPStatus.NOT_FOUND)

    def log_message(self, fmt: str, *args) -> None:
        """Keep server output concise."""
        return


def parse_args() -> argparse.Namespace:
    """Parse CLI options."""
    parser = argparse.ArgumentParser(description="在本地启动 PSB 留学助手网页预览服务。")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）。")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）。")
    parser.add_argument("--open", action="store_true", help="启动后自动用默认浏览器打开预览。")
    return parser.parse_args()


def main() -> int:
    """Start the local preview HTTP server."""
    args = parse_args()
    if not ASSETS_DIR.is_dir():
        raise FileNotFoundError(f"Assets directory not found: {ASSETS_DIR}")

    handler = functools.partial(
        PreviewHandler,
        assets_dir=ASSETS_DIR,
        synced_feed_path=SYNCED_FEED_PATH,
    )
    server = ThreadingHTTPServer((args.host, args.port), handler)
    url = f"http://{args.host}:{args.port}/"
    print(f"[OK] Preview server running at {url}", flush=True)

    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
