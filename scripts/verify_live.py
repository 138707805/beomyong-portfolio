#!/usr/bin/env python3
"""라이브 검증 — https://beomyong-portfolio.pages.dev (공개본 / · 블라인드본 /blind · /blind.pdf)

- PC 1440×900 · 모바일 390×844, 라이트/다크, 카테고리 필터, 인쇄(A4 PDF), 콘솔 오류 0, 가로 넘침 0
- 블라인드본은 DOM 텍스트·HTML·인쇄 PDF 에 금지어 0건을 다시 확인한다(scripts/test_site.py 와 같은 목록).
- 스크린샷·리포트 저장 위치: OUT_DIR (기본 /workspace/deliverables/beomyong-portfolio-update-20261227)

사용법:
    python3 scripts/verify_live.py
    PORTFOLIO_URL=https://... OUT_DIR=/path/to/out python3 scripts/verify_live.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_site import (  # noqa: E402
    BLIND_ALLOWED_HOSTS,
    PUBLIC_FORBIDDEN_SUBSTRINGS,
    scan_forbidden_blind,
    text_of,
)

ROOT_URL = os.environ.get("PORTFOLIO_URL", "https://beomyong-portfolio.pages.dev/").rstrip("/")
BLIND_URL = ROOT_URL + "/blind"
OUT = os.environ.get("OUT_DIR", "/workspace/deliverables/beomyong-portfolio-update-20261227")
os.makedirs(OUT, exist_ok=True)

report: dict = {
    "root_url": ROOT_URL,
    "blind_url": BLIND_URL,
    "checks": [],
    "console_errors": [],
    "page_errors": [],
    "failed_requests": [],
    "overflows": [],
    "http": {},
}


def ok(name: str, cond: bool, detail: object = "") -> bool:
    report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail != "" else ""))
    return bool(cond)


def watch(page, label: str) -> None:
    page.on("console", lambda m: report["console_errors"].append({"page": label, "text": m.text}) if m.type == "error" else None)
    page.on("pageerror", lambda e: report["page_errors"].append({"page": label, "text": str(e)}))
    page.on(
        "requestfailed",
        lambda r: report["failed_requests"].append({"page": label, "url": r.url, "failure": r.failure})
        if r.url.startswith(ROOT_URL)
        else None,
    )
    page.on(
        "response",
        lambda r: report["failed_requests"].append({"page": label, "url": r.url, "status": r.status})
        if r.status >= 400 and r.url.startswith(ROOT_URL)
        else None,
    )


def overflow(page, label: str) -> int:
    d = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    diff = d["sw"] - d["iw"]
    report["overflows"].append({"page": label, "scrollWidth": d["sw"], "innerWidth": d["iw"], "overflow": diff})
    return diff


def visible_cards(page) -> int:
    return page.locator(".project-card:not([hidden])").count()


def goto_section(page, selector: str) -> None:
    page.evaluate(
        """(sel) => {
            document.documentElement.style.scrollBehavior = 'auto';
            const el = document.querySelector(sel);
            const y = el.getBoundingClientRect().top + window.scrollY - 78;
            window.scrollTo(0, Math.max(0, y));
        }""",
        selector,
    )
    page.wait_for_timeout(250)


def http_get(url: str) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "beomyong-portfolio-verify/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except Exception as exc:  # pragma: no cover
        return 0, {}, str(exc).encode()


# ---------------------------------------------------------------------------
# HTTP 헤더·라우트 점검
# ---------------------------------------------------------------------------
status, headers, body = http_get(ROOT_URL + "/")
report["http"]["/"] = {"status": status, "headers": headers}
ok("GET / -> 200", status == 200, status)
ok("/ HTML has latest achievement", "범용 비서실" in body.decode("utf-8", "ignore") and "IRONFRONT" in body.decode("utf-8", "ignore"))
csp = headers.get("content-security-policy", "")
ok("/ CSP has script hashes", "'sha256-Bcx976c11ZIsGUnOMoSdwk7UFi0rM4ZfpGOChyiw3J8='" in csp and "'sha256-0gfApXj1QmPMWRIDmoviCM9LbPMWQBS4VKBqa+4wBu8='" in csp)
ok("/ X-Frame-Options DENY", headers.get("x-frame-options") == "DENY", headers.get("x-frame-options"))
ok("/ Referrer-Policy", headers.get("referrer-policy") == "strict-origin-when-cross-origin", headers.get("referrer-policy"))

status, headers, body = http_get(BLIND_URL)
blind_live_html = body.decode("utf-8", "ignore")
report["http"]["/blind"] = {"status": status, "headers": {k: v for k, v in headers.items() if k != "set-cookie"}}
ok("GET /blind -> 200", status == 200, status)
ok("/blind X-Robots-Tag noindex", "noindex" in headers.get("x-robots-tag", ""), headers.get("x-robots-tag"))
ok("/blind HTML robots noindex,nofollow", 'name="robots" content="noindex, nofollow"' in blind_live_html)
ok("/blind live HTML 금지어 0건", not scan_forbidden_blind("live-blind.html", blind_live_html),
   "; ".join(scan_forbidden_blind("live-blind.html", blind_live_html)[:5]))
ok("/blind live HTML title 블라인드", "블라인드" in (re.search(r"<title>(.*?)</title>", blind_live_html, re.S).group(1) if re.search(r"<title>", blind_live_html) else ""))

status, headers, body = http_get(ROOT_URL + "/blind.pdf")
report["http"]["/blind.pdf"] = {"status": status, "content-type": headers.get("content-type"), "bytes": len(body), "x-robots-tag": headers.get("x-robots-tag")}
ok("GET /blind.pdf -> 200", status == 200, status)
ok("/blind.pdf content-type pdf", "pdf" in headers.get("content-type", ""), headers.get("content-type"))
ok("/blind.pdf X-Robots-Tag noindex", "noindex" in headers.get("x-robots-tag", ""), headers.get("x-robots-tag"))
ok("/blind.pdf size > 100KB", len(body) > 100_000, f"{len(body):,} bytes")
blind_pdf_live = os.path.join(OUT, "blind-live.pdf")
with open(blind_pdf_live, "wb") as fh:
    fh.write(body)
try:
    from pypdf import PdfReader

    r = PdfReader(blind_pdf_live)
    txt = "\n".join((pg.extract_text() or "") for pg in r.pages)
    report["blind_pdf"] = {"pages": len(r.pages), "chars": len(txt)}
    ok("live /blind.pdf 금지어 0건", not scan_forbidden_blind("live-blind.pdf", txt),
       "; ".join(scan_forbidden_blind("live-blind.pdf", txt)[:5]))
except Exception as exc:  # pragma: no cover
    ok("live /blind.pdf readable", False, str(exc))

status, headers, body = http_get(ROOT_URL + "/robots.txt")
report["http"]["/robots.txt"] = {"status": status, "body": body.decode("utf-8", "ignore")[:200]}
ok("robots.txt Disallow /blind", b"Disallow: /blind" in body)
status, headers, body = http_get(ROOT_URL + "/sitemap.xml")
ok("sitemap.xml lastmod 2026-12-27", b"<lastmod>2026-12-27</lastmod>" in body, body.decode("utf-8", "ignore")[:120].replace("\n", " "))

# ---------------------------------------------------------------------------
# 브라우저 검증
# ---------------------------------------------------------------------------
REQUIRED_PUBLIC = ["범용 비서실", "AI Company HQ", "v2.23.0", "411/411", "IRONFRONT", "v0.6.0", "365/365",
                   "최후의 불빛", "SpeakFlow v11", "585", "실시간 단어 초록 점등", "OPIc IH", "밝은성모안과",
                   "대성 AI 영상 광고", "유튜브 공개 업로드 완료", "제작 완료 · 출품 준비", "미선정", "비비의 찻잎 언덕 v6"]
CATS = [("ai", 5), ("web", 3), ("data", 1), ("game", 2), ("all", 11)]

with sync_playwright() as p:
    browser = p.chromium.launch()

    # ================= PUBLIC · DESKTOP 1440 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light", locale="ko-KR")
    page = ctx.new_page()
    watch(page, "public-pc-1440")
    resp = page.goto(ROOT_URL + "/", wait_until="networkidle")
    page.wait_for_timeout(300)
    pub_html_live = page.content()
    with open(os.path.join(OUT, "live-index.html"), "w", encoding="utf-8") as fh:
        fh.write(pub_html_live)
    ok("public PC HTTP 200", resp is not None and resp.status == 200, resp.status if resp else "no response")
    ok("public PC title", "이범용" in page.title(), page.title())
    ok("public PC 11 project cards", page.locator(".project-card").count() == 11, page.locator(".project-card").count())
    ok("public PC 2 cases", page.locator(".case").count() == 2, page.locator(".case").count())
    ok("public PC 7 contest rows", page.locator(".contest-table tbody tr").count() == 7, page.locator(".contest-table tbody tr").count())
    ok("public PC 2 sample cards", page.locator(".sample-card").count() == 2, page.locator(".sample-card").count())
    ok("public PC no overflow", overflow(page, "public-pc-1440") <= 0, overflow(page, "public-pc-1440"))
    pub_body_text = page.inner_text("body")
    for term in REQUIRED_PUBLIC:
        ok(f"public PC text · {term}", term in pub_body_text)
    pub_job_hits = [t for t in PUBLIC_FORBIDDEN_SUBSTRINGS if t in pub_body_text]
    ok("public PC 직무 민감어 0건", not pub_job_hits, ", ".join(pub_job_hits))

    for f, n in CATS:
        page.click(f'.filter[data-filter="{f}"]')
        page.wait_for_timeout(120)
        c = visible_cards(page)
        pressed = page.get_attribute(f'.filter[data-filter="{f}"]', "aria-pressed")
        status_txt = page.locator("#filter-status").inner_text()
        ok(f"public PC filter {f} -> {n}", c == n and pressed == "true" and status_txt == f"11개 중 {n}개 표시",
           f"cards={c}, pressed={pressed}, status={status_txt}")

    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "public-pc-1440-hero.png"))
    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "public-pc-1440-projects.png"))
    goto_section(page, "#contests")
    page.screenshot(path=os.path.join(OUT, "public-pc-1440-contests.png"))

    hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    ext = sorted({h for h in hrefs if h.startswith("http")})
    report["public_external_links"] = ext
    ok("public external links https only", all(h.startswith("https://") for h in ext), len(ext))
    ok("public has no javascript:/tel: links", not any(h.startswith(("javascript:", "tel:")) for h in hrefs))
    for need in ("https://ai-company-hq-3y8.pages.dev", "https://ironfront-fps.pages.dev", "https://speakflow-en.pages.dev", "https://youtu.be/90JVfeuBZBQ"):
        ok(f"public link present · {need}", need in hrefs)

    # print view – filtered cards must still print
    page.click('.filter[data-filter="ai"]')
    page.wait_for_timeout(120)
    page.emulate_media(media="print")
    ok("public print hides toolbar", page.evaluate("getComputedStyle(document.querySelector('.toolbar')).display") == "none")
    ok("public print hides header", page.evaluate("getComputedStyle(document.querySelector('.site-header')).display") == "none")
    ok("public print shows filtered-out cards", page.evaluate("getComputedStyle(document.querySelector('.project-card[hidden]')).display") == "flex")
    pub_pdf = os.path.join(OUT, "public-print-A4.pdf")
    page.pdf(path=pub_pdf, format="A4", print_background=True, prefer_css_page_size=True, display_header_footer=False)
    ok("public print PDF created", os.path.exists(pub_pdf) and os.path.getsize(pub_pdf) > 50_000, os.path.getsize(pub_pdf) if os.path.exists(pub_pdf) else 0)
    page.emulate_media(media="screen")
    page.click('.filter[data-filter="all"]')

    # theme toggle + persist
    page.click("#theme-toggle")
    page.wait_for_timeout(200)
    dark_now = page.evaluate("document.documentElement.dataset.theme")
    saved = page.evaluate("localStorage.getItem('bp-theme')")
    ok("public PC theme toggle -> dark", dark_now == "dark" and saved == "dark", f"theme={dark_now}, saved={saved}")
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(250)
    ok("public PC theme persists after reload", page.evaluate("document.documentElement.dataset.theme") == "dark")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "public-pc-1440-dark.png"))
    page.evaluate("localStorage.removeItem('bp-theme')")
    ctx.close()

    # ================= PUBLIC · MOBILE 390 =================
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light", is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
    page = ctx.new_page()
    watch(page, "public-mobile-390")
    resp = page.goto(ROOT_URL + "/", wait_until="networkidle")
    page.wait_for_timeout(300)
    ok("public mobile HTTP 200", resp is not None and resp.status == 200, resp.status if resp else "no response")
    ok("public mobile 11 cards", page.locator(".project-card").count() == 11, page.locator(".project-card").count())
    ok("public mobile no overflow", overflow(page, "public-mobile-390") <= 0, overflow(page, "public-mobile-390"))
    ok("public mobile nav collapsed", page.evaluate("getComputedStyle(document.querySelector('.main-nav')).display") == "none")
    ok("public mobile theme toggle hit area >= 38px", page.evaluate("document.querySelector('#theme-toggle').getBoundingClientRect().height") >= 38)
    page.screenshot(path=os.path.join(OUT, "public-mobile-390-hero.png"))
    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "public-mobile-390-projects.png"))
    page.click('.filter[data-filter="game"]')
    page.wait_for_timeout(150)
    ok("public mobile filter game -> 2", visible_cards(page) == 2, visible_cards(page))
    page.click('.filter[data-filter="all"]')
    page.click("#theme-toggle")
    page.wait_for_timeout(200)
    ok("public mobile dark no overflow", overflow(page, "public-mobile-390-dark") <= 0, overflow(page, "public-mobile-390-dark"))
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "public-mobile-390-dark.png"))
    ctx.close()

    # ================= BLIND · DESKTOP 1440 =================
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light", locale="ko-KR")
    page = ctx.new_page()
    watch(page, "blind-pc-1440")
    resp = page.goto(BLIND_URL, wait_until="networkidle")
    page.wait_for_timeout(300)
    blind_html_live = page.content()
    with open(os.path.join(OUT, "live-blind.html"), "w", encoding="utf-8") as fh:
        fh.write(blind_html_live)
    ok("blind PC HTTP 200", resp is not None and resp.status == 200, resp.status if resp else "no response")
    ok("blind PC title 블라인드", "블라인드" in page.title(), page.title())
    ok("blind PC 11 project cards", page.locator(".project-card").count() == 11, page.locator(".project-card").count())
    ok("blind PC 2 cases", page.locator(".case").count() == 2, page.locator(".case").count())
    ok("blind PC 7 contest rows", page.locator(".contest-table tbody tr").count() == 7, page.locator(".contest-table tbody tr").count())
    ok("blind PC 2 sample cards", page.locator(".sample-card").count() == 2, page.locator(".sample-card").count())
    ok("blind PC no images", page.locator("img").count() == 0, page.locator("img").count())
    ok("blind PC meta robots", page.get_attribute('meta[name="robots"]', "content") == "noindex, nofollow")
    ok("blind PC no overflow", overflow(page, "blind-pc-1440") <= 0, overflow(page, "blind-pc-1440"))
    blind_body_text = page.inner_text("body")
    blind_hits = scan_forbidden_blind("live-blind-dom", blind_body_text)
    ok("blind PC DOM 텍스트 금지어 0건", not blind_hits, "; ".join(blind_hits[:8]))
    blind_dom_hits = scan_forbidden_blind("live-blind-dom-html", blind_html_live)
    ok("blind PC DOM HTML 금지어 0건", not blind_dom_hits, "; ".join(blind_dom_hits[:8]))
    for term in ("AI Company HQ", "IRONFRONT", "SpeakFlow v11", "365/365", "411/411", "밝은성모안과", "대성 AI 영상 광고"):
        ok(f"blind PC text · {term}", term in blind_body_text)

    for f, n in CATS:
        page.click(f'.filter[data-filter="{f}"]')
        page.wait_for_timeout(120)
        c = visible_cards(page)
        status_txt = page.locator("#filter-status").inner_text()
        ok(f"blind PC filter {f} -> {n}", c == n and status_txt == f"11개 중 {n}개 표시", f"cards={c}, status={status_txt}")

    blind_hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    blind_ext = sorted({h for h in blind_hrefs if h.startswith("http")})
    report["blind_external_links"] = blind_ext
    hosts = sorted({re.sub(r"^https?://", "", h).split("/")[0] for h in blind_ext})
    ok("blind external links https only", all(h.startswith("https://") for h in blind_ext), hosts)
    ok("blind external hosts allowed", set(hosts) <= BLIND_ALLOWED_HOSTS, sorted(set(hosts) - BLIND_ALLOWED_HOSTS))
    ok("blind no mailto/tel/javascript links", not any(h.startswith(("mailto:", "tel:", "javascript:")) for h in blind_hrefs))
    ok("blind no github.com links", not any("github.com" in h for h in blind_hrefs), "")

    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "blind-pc-1440-hero.png"))
    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "blind-pc-1440-projects.png"))
    goto_section(page, "#contests")
    page.screenshot(path=os.path.join(OUT, "blind-pc-1440-contests.png"))

    # blind print view
    page.emulate_media(media="print")
    ok("blind print hides toolbar", page.evaluate("getComputedStyle(document.querySelector('.toolbar')).display") == "none")
    ok("blind print hides header", page.evaluate("getComputedStyle(document.querySelector('.site-header')).display") == "none")
    blind_web_pdf = os.path.join(OUT, "blind-print-A4.pdf")
    page.pdf(path=blind_web_pdf, format="A4", print_background=True, prefer_css_page_size=True, display_header_footer=False)
    ok("blind print PDF created", os.path.exists(blind_web_pdf) and os.path.getsize(blind_web_pdf) > 100_000, os.path.getsize(blind_web_pdf) if os.path.exists(blind_web_pdf) else 0)
    try:
        from pypdf import PdfReader

        rr = PdfReader(blind_web_pdf)
        ptxt = "\n".join((pg.extract_text() or "") for pg in rr.pages)
        report["blind_print_pdf"] = {"pages": len(rr.pages), "chars": len(ptxt)}
        ok("blind print PDF 금지어 0건", not scan_forbidden_blind("blind-print-A4.pdf", ptxt),
           "; ".join(scan_forbidden_blind("blind-print-A4.pdf", ptxt)[:5]))
    except Exception as exc:  # pragma: no cover
        ok("blind print PDF readable", False, str(exc))
    page.emulate_media(media="screen")

    # blind theme toggle
    page.click("#theme-toggle")
    page.wait_for_timeout(200)
    ok("blind PC theme toggle -> dark", page.evaluate("document.documentElement.dataset.theme") == "dark")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "blind-pc-1440-dark.png"))
    page.evaluate("localStorage.removeItem('bp-theme')")
    ctx.close()

    # ================= BLIND · MOBILE 390 =================
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light", is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
    page = ctx.new_page()
    watch(page, "blind-mobile-390")
    resp = page.goto(BLIND_URL, wait_until="networkidle")
    page.wait_for_timeout(300)
    ok("blind mobile HTTP 200", resp is not None and resp.status == 200, resp.status if resp else "no response")
    ok("blind mobile 11 cards", page.locator(".project-card").count() == 11, page.locator(".project-card").count())
    ok("blind mobile no overflow", overflow(page, "blind-mobile-390") <= 0, overflow(page, "blind-mobile-390"))
    ok("blind mobile nav collapsed", page.evaluate("getComputedStyle(document.querySelector('.main-nav')).display") == "none")
    mob_hits = scan_forbidden_blind("blind-mobile-dom", page.inner_text("body"))
    ok("blind mobile DOM 금지어 0건", not mob_hits, "; ".join(mob_hits[:5]))
    page.screenshot(path=os.path.join(OUT, "blind-mobile-390-hero.png"))
    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "blind-mobile-390-projects.png"))
    page.click('.filter[data-filter="game"]')
    page.wait_for_timeout(150)
    ok("blind mobile filter game -> 2", visible_cards(page) == 2, visible_cards(page))
    page.click('.filter[data-filter="all"]')
    page.click("#theme-toggle")
    page.wait_for_timeout(200)
    ok("blind mobile dark no overflow", overflow(page, "blind-mobile-390-dark") <= 0, overflow(page, "blind-mobile-390-dark"))
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "blind-mobile-390-dark.png"))
    ctx.close()

    browser.close()

report["console_errors_count"] = len(report["console_errors"])
report["page_errors_count"] = len(report["page_errors"])
report["failed_requests_count"] = len(report["failed_requests"])
report["checks_passed"] = sum(1 for c in report["checks"] if c["ok"])
report["checks_total"] = len(report["checks"])
report["all_checks_passed"] = all(c["ok"] for c in report["checks"])

with open(os.path.join(OUT, "verify-report.json"), "w", encoding="utf-8") as fh:
    json.dump(report, fh, ensure_ascii=False, indent=2)

print(
    f"\nSUMMARY: {report['checks_passed']}/{report['checks_total']} checks passed · "
    f"console errors {report['console_errors_count']} · page errors {report['page_errors_count']} · "
    f"failed requests {report['failed_requests_count']}"
)
if report["console_errors"] or report["page_errors"] or report["failed_requests"]:
    print("errors:", json.dumps({k: report[k] for k in ("console_errors", "page_errors", "failed_requests")}, ensure_ascii=False)[:2000])
sys.exit(0 if report["all_checks_passed"] and not report["console_errors"] and not report["page_errors"] and not report["failed_requests"] else 1)
