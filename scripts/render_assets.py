#!/usr/bin/env python3
"""정적 자산 생성: og.png (1200×630) · blind.pdf (A4 인쇄용).

사용법:
    python3 scripts/render_assets.py            # 저장소 루트에서 실행
    CHROME_LIB_PATH=/path/to/libs python3 scripts/render_assets.py   # 추가 공유 라이브러리가 필요할 때

- 임시 로컬 HTTP 서버(127.0.0.1, 랜덤 포트)로 저장소 루트를 띄워 Playwright(Chromium)로 렌더링한다.
- og.html → og.png, blind.html → blind.pdf (인쇄용 @page A4, 배경 인쇄, 헤더/푸터 없음).
- PDF 와 PNG 안에는 이름·학교 등 식별 정보가 들어가지 않는다(blind.pdf 는 scripts/test_site.py 가 금지어 0건을 검사).
"""
from __future__ import annotations

import functools
import http.server
import os
import pathlib
import socketserver
import sys
import threading

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _ensure_lib_path() -> None:
    lib = os.environ.get("CHROME_LIB_PATH")
    if lib:
        cur = os.environ.get("LD_LIBRARY_PATH", "")
        os.environ["LD_LIBRARY_PATH"] = lib + (":" + cur if cur else "")


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # noqa: D401
        pass


def main() -> int:
    _ensure_lib_path()
    from playwright.sync_api import sync_playwright

    handler = functools.partial(_QuietHandler, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            # ---- og.png (1200×630) ----
            ctx = browser.new_context(viewport={"width": 1200, "height": 630}, device_scale_factor=1, locale="ko-KR")
            page = ctx.new_page()
            page.goto(f"{base}/og.html", wait_until="networkidle")
            page.wait_for_timeout(400)
            page.screenshot(path=str(ROOT / "og.png"), clip={"x": 0, "y": 0, "width": 1200, "height": 630})
            ctx.close()
            print(f"og.png  · {(ROOT / 'og.png').stat().st_size:,} bytes")

            # ---- blind.pdf (A4) ----
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR")
            page = ctx.new_page()
            page.goto(f"{base}/blind.html", wait_until="networkidle")
            page.emulate_media(media="print")
            page.wait_for_timeout(300)
            page.pdf(
                path=str(ROOT / "blind.pdf"),
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
                display_header_footer=False,
            )
            ctx.close()
            browser.close()
            print(f"blind.pdf · {(ROOT / 'blind.pdf').stat().st_size:,} bytes")
    finally:
        httpd.shutdown()
        httpd.server_close()

    try:
        from pypdf import PdfReader

        r = PdfReader(str(ROOT / "blind.pdf"))
        text = "\n".join((pg.extract_text() or "") for pg in r.pages)
        print(f"blind.pdf pages: {len(r.pages)} · extracted text: {len(text)} chars")
    except Exception as exc:  # pragma: no cover
        print(f"[warn] pypdf check skipped: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
