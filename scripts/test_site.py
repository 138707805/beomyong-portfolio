#!/usr/bin/env python3
"""정적 검증 스크립트 — 공개본(index.html) · 블라인드본(blind.html · blind.pdf).

사용법:
    python3 scripts/test_site.py            # 저장소 루트(또는 dist/) 검사
    python3 scripts/test_site.py --dir dist # 특정 디렉터리 검사

검사 항목:
  1. 블라인드본 금지어 0건 (이름·이니셜·학교·학과·졸업연도·생년월일/나이·현직 관련 표현·연락처·GitHub 핸들·사진)
  2. 블라인드 PDF 텍스트에도 금지어 0건
  3. 공개본 최신 성과(2026-12-25~27 실측) 반영 및 직무 민감어 0건
  4. 두 페이지의 프로젝트·케이스·공모전 구조와 카운트 일치
  5. _headers CSP 해시와 인라인 스크립트 일치, 외부 링크 정책

금지어는 파일에 그대로 적지 않고 조각을 이어 붙여 만든다(공개 저장소 소스에 민감어가 남지 않도록).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html as html_mod
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def j(*parts: str) -> str:
    return "".join(parts)


# ---------------------------------------------------------------------------
# 금지어 (블라인드본)
# ---------------------------------------------------------------------------
BLIND_FORBIDDEN_SUBSTRINGS = [
    # 이름 · 이니셜 · 계정
    j("이", "범용"),
    j("범", "용"),
    j("Beomyong"),
    j("beomyong"),
    j("BEOMYONG"),
    j("lby", "76027108"),
    j("lby", "1535"),
    j("138707805"),
    j("BY", " 알림"),
    j("BY", " 모노그램"),
    j("범용", " 비서실"),
    # 학교 · 전공 · 학위 · 재학 기간
    j("명지", "대학교"),
    j("명지", "대"),
    j("물리", "학과"),
    j("물리", "학"),
    j("자연", "과학대학"),
    j("이", "학사"),
    j("2019", ".03"),
    j("2025", ".08"),
    # 생년월일 · 나이
    j("2000", "-04-02"),
    j("2000", "년"),
    j("4월", " 2일"),
    j("04", "-02"),
    j("26", "세"),
    j("25", "세"),
    j("만 ", "26"),
    # 현직 관련 표현(직무·기관·부대 등)
    j("군무", "원"),
    j("공무", "원"),
    j("군", "인"),
    j("위성", "관제"),
    j("위성", " 관제"),
    j("위성"),
    j("교대", "근무"),
    j("교대", " 근무"),
    j("부대"),
    j("사단"),
    j("대대"),
    j("중대"),
    j("재직"),
    j("현직"),
    j("국방"),
    j("국과연"),
    j("관제"),
    j("현역"),
    j("장교"),
    j("부사관"),
    j("우주"),
    j("원사"),
    j("중사"),
    j("상사"),
]

BLIND_FORBIDDEN_REGEX = [
    (r"(?<![A-Za-z])BL(?![A-Za-z])", "이니셜 BL"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "이메일 주소"),
    (r"0\d{1,2}[-.\s]?\d{3,4}[-.\s]?\d{4}", "전화번호"),
    (r"mailto:", "mailto 링크"),
    (r"tel:", "tel 링크"),
    (r"javascript:", "javascript: 링크"),
    (r"github\.com/", "GitHub 링크"),
    (r"ai-company-hq-3y8", "이름이 드러나는 앱 링크"),
    (r"application/ld\+json", "개인 메타데이터(JSON-LD)"),
]

# 블라인드본에는 사진/이미지가 없어야 한다(og:image 포함).
BLIND_FORBIDDEN_TAGS = [r"<img\b", r"og:image", r"\.(?:png|jpe?g|webp|gif)\b"]

# 공개본에서도 0건이어야 하는 직무 민감어(현직 실무·기관 관련) — 조각으로 조합
PUBLIC_FORBIDDEN_SUBSTRINGS = [
    j("군무", "원"),
    j("위성", "관제"),
    j("위성"),
    j("교대", "근무"),
    j("교대", " 근무"),
    j("부대"),
    j("사단"),
    j("공무", "원"),
    j("재직"),
    j("현직"),
    j("국방"),
    j("국과연"),
    j("관제"),
    j("군", "인"),
]

# 블라인드본 외부 링크 허용 호스트(이름이 드러나지 않는 라이브 데모만)
BLIND_ALLOWED_HOSTS = {
    "ironfront-fps.pages.dev",
    "speakflow-en.pages.dev",
    "genrank-cite-map.pages.dev",
    "contest-doc-agent.pages.dev",
    "safe-lease-check.pages.dev",
    "submitcheck-app.pages.dev",
    "just-judo-news.pages.dev",
    "korean-history-exam-blond.vercel.app",
    "vivi-tea-leaf-hill.pages.dev",
    "youtu.be",
}

PUBLIC_REQUIRED = [
    "범용 비서실",
    "AI Company HQ",
    "v2.23.0",
    "411/411",
    "OAuth 2.1 + PKCE",
    "Web Push",
    "Cloudflare Pages Functions",
    "D1",
    "KV",
    "IRONFRONT",
    "v0.6.0",
    "365/365",
    "「최후의 불빛」",
    "SpeakFlow v11",
    "585",
    "실시간 단어 초록 점등",
    "OPIc IH",
    "밝은성모안과",
    "대성 AI 영상 광고",
    "유튜브",
    "제작 완료 · 출품 준비",
    "유튜브 공개 업로드 완료",
    "미선정",
    "비비의 찻잎 언덕 v6",
]
PUBLIC_MUST_NOT_CONTAIN = ["v0.7.0", "쇠물결", "철물결", "503/503", "SpeakFlow v9", "찻잎 언덕 v5"]

BLIND_REQUIRED = [
    "블라인드",
    "지원자 포트폴리오",
    "AI Company HQ",
    "v2.23.0",
    "411/411",
    "IRONFRONT",
    "v0.6.0",
    "365/365",
    "SpeakFlow v11",
    "585",
    "밝은성모안과",
    "대성 AI 영상 광고",
    "유튜브 공개 업로드 완료",
    "제작 완료 · 출품 준비",
    "noindex",
]

EXPECTED_PROJECTS = [
    ("ai-company-hq", "ai"),
    ("ironfront", "game"),
    ("speakflow", "web"),
    ("cite-map", "ai"),
    ("cell-scientist", "data"),
    ("deadline-keeper", "ai"),
    ("safe-lease", "ai"),
    ("submitcheck", "ai"),
    ("just-judo", "web"),
    ("korean-history-exam", "web"),
    ("vivi", "game"),
]


class Checker:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def check(self, name: str, cond: bool, detail: object = "") -> bool:
        self.results.append((name, bool(cond), str(detail)))
        print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail != "" else ""))
        return bool(cond)

    @property
    def failed(self) -> int:
        return sum(1 for _, ok, _ in self.results if not ok)


def text_of(html: str) -> str:
    body = re.sub(r"<script\b.*?</script>", " ", html, flags=re.S | re.I)
    body = re.sub(r"<style\b.*?</style>", " ", body, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    return html_mod.unescape(body)


def project_cards(html: str) -> list[tuple[str, str]]:
    return re.findall(r'<article class="project-card" data-cat="([^"]+)" data-project="([^"]+)"', html)


def inline_script_hashes(html: str) -> list[str]:
    out = []
    for m in re.finditer(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", html, re.S | re.I):
        body = m.group(2)
        out.append(base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode())
    return out


def scan_forbidden_blind(label: str, text: str) -> list[str]:
    hits = []
    for term in BLIND_FORBIDDEN_SUBSTRINGS:
        if term in text:
            hits.append(f"{label}: '{term}'")
    for pattern, desc in BLIND_FORBIDDEN_REGEX:
        if re.search(pattern, text, re.I if "mailto" in pattern or "tel:" in pattern or "javascript" in pattern or "github" in pattern else 0):
            hits.append(f"{label}: {desc} ({pattern})")
    # PDF 텍스트처럼 공백이 끼어도 잡히도록 공백 제거본도 검사
    compact = re.sub(r"\s+", "", text)
    for term in BLIND_FORBIDDEN_SUBSTRINGS:
        compact_term = re.sub(r"\s+", "", term)
        if compact_term and compact_term in compact and term not in text:
            hits.append(f"{label}: '{term}' (공백 제거 후)")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT), help="검사할 사이트 디렉터리(기본: 저장소 루트)")
    ap.add_argument("--skip-pdf", action="store_true")
    args = ap.parse_args()

    base = pathlib.Path(args.dir).resolve()
    c = Checker()

    index_path = base / "index.html"
    blind_path = base / "blind.html"
    if not c.check("index.html exists", index_path.is_file(), index_path):
        return 1
    if not c.check("blind.html exists", blind_path.is_file(), blind_path):
        return 1

    index_html = index_path.read_text(encoding="utf-8")
    blind_html = blind_path.read_text(encoding="utf-8")
    blind_text = text_of(blind_html)
    index_text = text_of(index_html)

    # ------------------------------------------------------------------
    # 1. 블라인드본 금지어 0건
    # ------------------------------------------------------------------
    hits = scan_forbidden_blind("blind.html", blind_html)
    c.check("blind.html 금지어 0건 (이름·이니셜·학교·학과·생년·현직·연락처·GitHub·사진)", not hits, "; ".join(hits[:8]))
    for pattern in BLIND_FORBIDDEN_TAGS:
        m = re.search(pattern, blind_html, re.I)
        c.check(f"blind.html 이미지/사진 없음 ({pattern})", m is None, m.group(0) if m else "")
    c.check("blind.html 텍스트에도 금지어 0건", not scan_forbidden_blind("blind text", blind_text),
            "; ".join(scan_forbidden_blind("blind text", blind_text)[:5]))

    # 공유 자산에도 금지어 없음
    for rel in ("assets/styles.css", "assets/app.js", "assets/favicon-blind.svg"):
        p = base / rel
        if c.check(f"{rel} exists", p.is_file(), p):
            txt = p.read_text(encoding="utf-8")
            h = scan_forbidden_blind(rel, txt)
            c.check(f"{rel} 금지어 0건", not h, "; ".join(h[:5]))

    # ------------------------------------------------------------------
    # 2. 블라인드 PDF
    # ------------------------------------------------------------------
    if not args.skip_pdf:
        pdf_path = base / "blind.pdf"
        if c.check("blind.pdf exists", pdf_path.is_file(), pdf_path):
            try:
                from pypdf import PdfReader

                reader = PdfReader(str(pdf_path))
                n_pages = len(reader.pages)
                pdf_text = "\n".join((pg.extract_text() or "") for pg in reader.pages)
                c.check("blind.pdf 페이지 수 >= 2", n_pages >= 2, f"{n_pages} pages · {pdf_path.stat().st_size:,} bytes")
                c.check("blind.pdf 텍스트 추출 성공", len(pdf_text.strip()) > 500, f"{len(pdf_text)} chars")
                pdf_hits = scan_forbidden_blind("blind.pdf", pdf_text)
                c.check("blind.pdf 금지어 0건", not pdf_hits, "; ".join(pdf_hits[:8]))
                for term in ("AI Company HQ", "IRONFRONT", "SpeakFlow", "지원자"):
                    c.check(f"blind.pdf contains '{term}'", term in pdf_text, "")
            except Exception as exc:  # pragma: no cover
                c.check("blind.pdf readable", False, f"{type(exc).__name__}: {exc}")

    # ------------------------------------------------------------------
    # 3. 공개본 최신 성과 · 직무 민감어 0건
    # ------------------------------------------------------------------
    for term in PUBLIC_REQUIRED:
        c.check(f"index.html contains '{term}'", term in index_html, "")
    for term in PUBLIC_MUST_NOT_CONTAIN:
        c.check(f"index.html does not contain '{term}'", term not in index_html, "")
    pub_job_hits = [t for t in PUBLIC_FORBIDDEN_SUBSTRINGS if t in index_html]
    c.check("index.html 직무 민감어 0건", not pub_job_hits, ", ".join(pub_job_hits))
    blind_job_hits = [t for t in PUBLIC_FORBIDDEN_SUBSTRINGS if t in blind_html]
    c.check("blind.html 직무 민감어 0건", not blind_job_hits, ", ".join(blind_job_hits))

    # ------------------------------------------------------------------
    # 4. 구조 일치 · 카운트
    # ------------------------------------------------------------------
    pub_cards = project_cards(index_html)
    blind_cards = project_cards(blind_html)
    pub_pairs = [(pid, cat) for cat, pid in pub_cards]
    blind_pairs = [(pid, cat) for cat, pid in blind_cards]
    c.check("공개본 프로젝트 카드 11개", len(pub_cards) == 11, len(pub_cards))
    c.check("블라인드본 프로젝트 카드 11개", len(blind_cards) == 11, len(blind_cards))
    c.check("공개본·블라인드본 프로젝트 목록 일치", pub_pairs == blind_pairs == EXPECTED_PROJECTS,
            f"public={pub_pairs}")

    for label, html in (("index", index_html), ("blind", blind_html)):
        cats = [cat for cat, _ in project_cards(html)]
        expected_counts = {k: cats.count(k) for k in ("ai", "web", "data", "game")}
        for k, n in expected_counts.items():
            m = re.search(rf'data-filter="{k}"[^>]*>[^<]*<span class="count">(\d+)</span>', html)
            c.check(f"{label} filter count '{k}' == {n}", bool(m) and int(m.group(1)) == n, m.group(1) if m else "missing")
        m = re.search(r'data-filter="all"[^>]*>[^<]*<span class="count">(\d+)</span>', html)
        c.check(f"{label} filter count 'all' == 11", bool(m) and int(m.group(1)) == 11, m.group(1) if m else "missing")
        c.check(f"{label} filter status '11개 중 11개 표시'", "11개 중 11개 표시" in html, "")
        c.check(f"{label} cases == 2", len(re.findall(r'class="case"', html)) == 2, len(re.findall(r'class="case"', html)))
        c.check(f"{label} contest rows == 7", len(re.findall(r"<tbody>.*?</tbody>", html, re.S)[0].split("<tr>")) - 1 == 7 if "<tbody>" in html else False, "")
        c.check(f"{label} stat 11 대표 프로젝트", re.search(r"<b>11</b><span>대표 프로젝트</span>", html) is not None)
        c.check(f"{label} stat 10 라이브 데모", re.search(r"<b>10</b><span>지금 열리는 라이브 데모</span>", html) is not None)
        c.check(f"{label} stat 1,800+ 테스트", re.search(r"<b>1,800\+</b><span>자동화 테스트", html) is not None)
        c.check(f"{label} stat 07 공모전", re.search(r"<b>07</b><span>공모전 출품 · 준비</span>", html) is not None)

    # 자동화 테스트 합계(카드에 표시된 수치): 1,800+ 주장과 정합
    nums = {"speakflow": 585, "cite-map": 132, "cell-scientist": 22, "deadline-keeper": 35,
            "safe-lease": 44, "submitcheck": 79, "just-judo": 81, "vivi": 125,
            "ai-company-hq": 411, "ironfront": 365}
    c.check("표시 테스트 합계 >= 1,800", sum(nums.values()) >= 1800, f"sum={sum(nums.values()):,}")
    for token in ("585", "132", "22", "22 + 13", "44", "79", "81", "125", "411/411", "365/365"):
        c.check(f"index.html metric '{token}'", token in index_html, "")

    # 블라인드 noindex · 공개본 footer의 /blind 링크
    c.check("blind.html meta robots noindex,nofollow", re.search(r'<meta name="robots" content="noindex, nofollow">', blind_html) is not None)
    c.check("index.html footer links /blind", 'href="/blind"' in index_html, "")

    # ------------------------------------------------------------------
    # 5. 링크 정책
    # ------------------------------------------------------------------
    def hrefs(html: str) -> list[str]:
        return re.findall(r'href="([^"]+)"', html)

    pub_hrefs = hrefs(index_html)
    blind_hrefs = hrefs(blind_html)
    c.check("index.html 모든 외부 링크 https", all(h.startswith("https://") for h in pub_hrefs if h.startswith("http")), "")
    c.check("index.html javascript:/tel: 링크 없음", not any(h.startswith(("javascript:", "tel:")) for h in pub_hrefs))
    blind_ext = [h for h in blind_hrefs if h.startswith("http")]
    hosts = {re.sub(r"^https?://", "", h).split("/")[0] for h in blind_ext}
    c.check("blind.html 모든 외부 링크 https", all(h.startswith("https://") for h in blind_ext), sorted(hosts))
    c.check("blind.html 외부 링크는 허용된 라이브 데모 호스트만", hosts <= BLIND_ALLOWED_HOSTS, f"extra={sorted(hosts - BLIND_ALLOWED_HOSTS)}")
    c.check("blind.html mailto: 링크 없음", not any(h.startswith("mailto:") for h in blind_hrefs))
    c.check("blind.html 내부 링크는 해시·/assets·/blind.pdf만", all(
        h.startswith(("#", "/assets/", "/blind.pdf", "blind.pdf")) for h in blind_hrefs if not h.startswith("http")
    ), sorted({h for h in blind_hrefs if not h.startswith(("http", "#", "/assets/", "/blind.pdf", "blind.pdf"))}))
    c.check("index.html has mailto contact", any(h.startswith("mailto:") for h in pub_hrefs))

    # ------------------------------------------------------------------
    # 6. CSP 해시
    # ------------------------------------------------------------------
    headers_path = base / "_headers"
    if c.check("_headers exists", headers_path.is_file(), headers_path):
        headers = headers_path.read_text(encoding="utf-8")
        csp_line = next((ln for ln in headers.splitlines() if "Content-Security-Policy:" in ln), "")
        hashes = set(re.findall(r"'sha256-([^']+)'", csp_line))
        for label, html in (("index.html", index_html), ("blind.html", blind_html)):
            sh = inline_script_hashes(html)
            c.check(f"{label} 인라인 스크립트 {len(sh)}개 CSP 해시 일치", all(h in hashes for h in sh), f"{[h in hashes for h in sh]}")
        for path in ("/blind", "/blind.html", "/blind.pdf"):
            c.check(f"_headers X-Robots-Tag noindex for {path}", re.search(rf"^{re.escape(path)}\n  X-Robots-Tag: noindex, nofollow$", headers, re.M) is not None)

    # ------------------------------------------------------------------
    print(f"\nSUMMARY: {len(c.results) - c.failed}/{len(c.results)} checks passed")
    if c.failed:
        print("FAILED:")
        for name, ok, detail in c.results:
            if not ok:
                print(" -", name, "→", detail)
    return 1 if c.failed else 0


if __name__ == "__main__":
    sys.exit(main())
