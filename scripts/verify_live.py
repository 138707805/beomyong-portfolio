#!/usr/bin/env python3
"""Live verification for https://beomyong-portfolio.pages.dev

Checks layout, interactions, dark mode, print view, console errors, overflow,
and saves screenshots into deliverables/portfolio/.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("PORTFOLIO_URL", "https://beomyong-portfolio.pages.dev/")
OUT = "/workspace/deliverables/portfolio"
os.makedirs(OUT, exist_ok=True)

report = {"url": URL, "checks": [], "console_errors": [], "page_errors": [], "failed_requests": [], "overflows": []}


def ok(name, cond, detail=""):
    report["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    return bool(cond)


def watch(page, label):
    page.on("console", lambda m: report["console_errors"].append({"page": label, "text": m.text}) if m.type == "error" else None)
    page.on("pageerror", lambda e: report["page_errors"].append({"page": label, "text": str(e)}))
    page.on("requestfailed", lambda r: report["failed_requests"].append({"page": label, "url": r.url, "failure": r.failure}))
    page.on("response", lambda r: report["failed_requests"].append({"page": label, "url": r.url, "status": r.status}) if r.status >= 400 and r.url.startswith(URL.rstrip("/")) else None)


def overflow(page, label):
    d = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    report["overflows"].append({"page": label, "scrollWidth": d["sw"], "innerWidth": d["iw"], "overflow": d["sw"] - d["iw"]})
    return d["sw"] - d["iw"]


def visible_cards(page):
    return page.locator(".project-card:not([hidden])").count()


def goto_section(page, selector):
    """Instant scroll so the section starts just below the sticky header."""
    page.evaluate(
        """(sel) => {
            document.documentElement.style.scrollBehavior = 'auto';
            const el = document.querySelector(sel);
            const y = el.getBoundingClientRect().top + window.scrollY - 78;
            window.scrollTo(0, Math.max(0, y));
        }""",
        selector,
    )
    page.wait_for_timeout(200)


with sync_playwright() as p:
    browser = p.chromium.launch()

    # ---------------- Desktop light ----------------
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", locale="ko-KR")
    page = ctx.new_page()
    watch(page, "desktop-light")
    resp = page.goto(URL, wait_until="networkidle")
    page.wait_for_timeout(300)

    ok("desktop HTTP 200", resp is not None and resp.status == 200, resp.status if resp else "no response")
    ok("title", "이범용" in page.title(), page.title())
    ok("hero h1", "AI 에이전트" in page.locator("h1").inner_text(), page.locator("h1").inner_text().replace("\n", " / "))
    ok("9 project cards", page.locator(".project-card").count() == 9, page.locator(".project-card").count())
    ok("2 case studies", page.locator(".case").count() == 2, page.locator(".case").count())
    ok("5 contest rows", page.locator(".contest-table tbody tr").count() == 5, page.locator(".contest-table tbody tr").count())
    ok("desktop no overflow", overflow(page, "desktop-light") <= 0, overflow(page, "desktop-light"))
    ok("initial theme light", page.evaluate("document.documentElement.dataset.theme") == "light")
    ok("all visible at start", visible_cards(page) == 9, visible_cards(page))

    # filter interaction
    for f, n in [("ai", 4), ("web", 3), ("data", 1), ("game", 1), ("all", 9)]:
        page.click(f'.filter[data-filter="{f}"]')
        page.wait_for_timeout(120)
        c = visible_cards(page)
        pressed = page.get_attribute(f'.filter[data-filter="{f}"]', "aria-pressed")
        status = page.locator("#filter-status").inner_text()
        ok(f"filter {f} -> {n}", c == n and pressed == "true" and status == f"9개 중 {n}개 표시", f"cards={c}, pressed={pressed}, status={status}")

    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "01-desktop-light.png"))

    # projects section screenshot
    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "05-desktop-projects.png"))

    # case study screenshot
    goto_section(page, "#cases")
    page.screenshot(path=os.path.join(OUT, "03-case-study.png"))

    # print preview checks (filter a category first -> hidden cards must print too)
    page.click('.filter[data-filter="ai"]')
    page.wait_for_timeout(120)
    page.emulate_media(media="print")
    toolbar_disp = page.evaluate("getComputedStyle(document.querySelector('.toolbar')).display")
    header_disp = page.evaluate("getComputedStyle(document.querySelector('.site-header')).display")
    hidden_card_disp = page.evaluate("getComputedStyle(document.querySelector('.project-card[hidden]')).display")
    ok("print hides toolbar", toolbar_disp == "none", toolbar_disp)
    ok("print hides sticky header", header_disp == "none", header_disp)
    ok("print shows filtered-out cards", hidden_card_disp == "flex", hidden_card_disp)
    pdf_path = os.path.join(OUT, "portfolio-print-A4.pdf")
    page.pdf(path=pdf_path, format="A4", print_background=True, margin={"top": "0mm", "bottom": "0mm", "left": "0mm", "right": "0mm"})
    ok("print PDF created", os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 50_000, os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0)
    page.emulate_media(media="screen")
    page.click('.filter[data-filter="all"]')

    # copy link
    page.click("#copy-link")
    page.wait_for_timeout(250)
    ok("copy link toast", "복사" in page.locator("#toast").inner_text(), page.locator("#toast").inner_text())

    # theme toggle persists
    page.click("#theme-toggle")
    page.wait_for_timeout(200)
    dark_now = page.evaluate("document.documentElement.dataset.theme")
    saved = page.evaluate("localStorage.getItem('bp-theme')")
    ok("theme toggle -> dark", dark_now == "dark" and saved == "dark", f"theme={dark_now}, saved={saved}")
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(250)
    ok("theme persists after reload", page.evaluate("document.documentElement.dataset.theme") == "dark")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "04-dark.png"))
    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "07-desktop-dark-projects.png"))
    page.evaluate("localStorage.removeItem('bp-theme')")
    ctx.close()

    # ---------------- Desktop dark (fresh, OS preference) ----------------
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark", locale="ko-KR")
    page = ctx.new_page()
    watch(page, "desktop-os-dark")
    page.goto(URL, wait_until="networkidle")
    page.wait_for_timeout(250)
    ok("OS dark preference applies", page.evaluate("document.documentElement.dataset.theme") == "dark")
    ok("dark no overflow", overflow(page, "desktop-os-dark") <= 0, overflow(page, "desktop-os-dark"))
    ctx.close()

    # ---------------- Mobile light ----------------
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="light", is_mobile=True, has_touch=True, device_scale_factor=2, locale="ko-KR")
    page = ctx.new_page()
    watch(page, "mobile-light")
    resp = page.goto(URL, wait_until="networkidle")
    page.wait_for_timeout(300)
    ok("mobile HTTP 200", resp is not None and resp.status == 200, resp.status if resp else "no response")
    ok("mobile no overflow", overflow(page, "mobile-light") <= 0, overflow(page, "mobile-light"))
    ok("mobile nav collapsed", page.evaluate("getComputedStyle(document.querySelector('.main-nav')).display") == "none")
    ok("mobile theme toggle hit area >= 38px", page.evaluate("document.querySelector('#theme-toggle').getBoundingClientRect().height") >= 38)
    page.screenshot(path=os.path.join(OUT, "02-mobile-light.png"))

    goto_section(page, "#projects")
    page.screenshot(path=os.path.join(OUT, "06-mobile-projects.png"))

    # mobile filter + dark
    page.click('.filter[data-filter="game"]')
    page.wait_for_timeout(150)
    ok("mobile filter works", visible_cards(page) == 1, visible_cards(page))
    page.click('.filter[data-filter="all"]')
    page.click("#theme-toggle")
    page.wait_for_timeout(200)
    ok("mobile dark toggle", page.evaluate("document.documentElement.dataset.theme") == "dark")
    ok("mobile dark no overflow", overflow(page, "mobile-dark") <= 0, overflow(page, "mobile-dark"))
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(OUT, "08-mobile-dark.png"))
    goto_section(page, "#cases")
    page.screenshot(path=os.path.join(OUT, "09-mobile-case-study.png"))
    ctx.close()

    # ---------------- links on page ----------------
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded")
    hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    ext = sorted(set(h for h in hrefs if h.startswith("http")))
    report["external_links"] = ext
    ok("no javascript: links", all(not h.startswith("javascript:") for h in hrefs))
    ok("all external links https", all(h.startswith("https://") for h in ext), len(ext))
    ok("no phone/address links", all(not h.startswith("tel:") for h in hrefs))
    ctx.close()

    browser.close()

# page count of print PDF
try:
    from pypdf import PdfReader

    report["print_pdf_pages"] = len(PdfReader(os.path.join(OUT, "portfolio-print-A4.pdf")).pages)
except Exception as exc:  # pragma: no cover
    report["print_pdf_pages"] = f"unknown: {exc}"

report["console_errors_count"] = len(report["console_errors"])
report["page_errors_count"] = len(report["page_errors"])
report["failed_requests_count"] = len(report["failed_requests"])
report["all_checks_passed"] = all(c["ok"] for c in report["checks"])
report["checks_passed"] = sum(1 for c in report["checks"] if c["ok"])
report["checks_total"] = len(report["checks"])

with open(os.path.join(OUT, "verify-report.json"), "w", encoding="utf-8") as fh:
    json.dump(report, fh, ensure_ascii=False, indent=2)

print(
    f"\nSUMMARY: {report['checks_passed']}/{report['checks_total']} checks passed · "
    f"console errors {report['console_errors_count']} · page errors {report['page_errors_count']} · "
    f"failed requests {report['failed_requests_count']} · print pages {report['print_pdf_pages']}"
)
if report["console_errors"] or report["page_errors"] or report["failed_requests"]:
    print("errors:", json.dumps({k: report[k] for k in ("console_errors", "page_errors", "failed_requests")}, ensure_ascii=False)[:2000])
sys.exit(0 if report["all_checks_passed"] and not report["console_errors"] and not report["page_errors"] and not report["failed_requests"] else 1)
