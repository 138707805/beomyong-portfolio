# beomyong-portfolio

이범용(Beomyong Lee)의 이직용 포트폴리오 정적 사이트입니다.

- 공개본(라이브): <https://beomyong-portfolio.pages.dev>
- 블라인드 제출용: <https://beomyong-portfolio.pages.dev/blind> · PDF <https://beomyong-portfolio.pages.dev/blind.pdf>
- GitHub 프로필: <https://github.com/138707805>
- 문의: <lby76027108@gmail.com>

## 구성

| 파일 | 역할 |
| --- | --- |
| `index.html` | **공개본** 전체 페이지(소개 · 역량 · 프로젝트 11개 · 케이스 스터디 2개 · 공모전 7건 + 제작 사례 · 연락) |
| `blind.html` | **블라인드본** — 학교·이름·이니셜·사진·생년/나이·현직 관련 정보를 모두 뺀 제출용 페이지 (`noindex, nofollow`) |
| `blind.pdf` | 블라인드본 A4 인쇄 PDF (인쇄용 CSS로 생성, `scripts/render_assets.py`) |
| `assets/styles.css` | 디자인 토큰, 라이트/다크 테마, 반응형(390px~), A4 인쇄 스타일 (공개본·블라인드본 공용) |
| `assets/app.js` | 테마 토글, 카테고리 필터, PDF 저장(`window.print`), 링크 복사 (공용) |
| `assets/favicon.svg` · `assets/favicon-blind.svg` | 공개본(BL) · 블라인드본(무문자 아이콘) 파비콘 |
| `og.html`, `og.png` | Open Graph 대표 이미지(1200×630, 공개본 전용) |
| `404.html` | Cloudflare Pages 404 페이지 |
| `robots.txt`, `sitemap.xml` | 검색엔진용 (블라인드 경로는 `Disallow`, 사이트맵에는 공개본만) |
| `_headers` | Cloudflare Pages 보안 헤더(CSP 해시 포함) + `/blind`·`/blind.html`·`/blind.pdf` `X-Robots-Tag: noindex, nofollow` |
| `scripts/test_site.py` | 정적 검증 — 블라인드본(HTML·PDF·공용 자산) 금지어 0건 assert, 공개본 최신 성과·구조·CSP 해시 검사 |
| `scripts/render_assets.py` | `og.html` → `og.png`, `blind.html` → `blind.pdf` (Playwright Chromium) |
| `scripts/build.mjs` | 배포 폴더 `dist/` 조립 (정적 복사) |
| `scripts/verify_live.py` | 라이브 검증 — PC 1440 · 모바일 390, 공개본/블라인드본, 콘솔 오류 0, 넘침 0, 라이브 PDF 금지어 0건, 스크린샷·리포트 저장 |

빌드 도구 없이 동작하는 순수 정적 사이트(HTML + CSS + Vanilla JS)이며, 외부 폰트·스크립트·트래커를 불러오지 않습니다.

## 기능

- **카테고리 필터**: 전체 11 / AI Agent 5 / 웹앱·PWA 3 / 데이터·과학 1 / 게임 2
- **라이트·다크 모드**: `localStorage`에 선택을 기억하고, 처음에는 OS 설정을 따릅니다.
- **이력서 PDF 저장**: `PDF로 저장` 버튼이 `window.print()`를 호출합니다. 인쇄용 CSS에서 A4 여백·숨김 요소·필터로 숨겨진 카드까지 모두 펼쳐 보여 줍니다.
- **링크 복사**: 현재 URL을 클립보드에 복사하고 토스트로 알립니다.

## 공개본과 블라인드본

- **공개본(`/`)**: 이름 · 학교·전공 · GitHub · 이메일 · 모든 프로젝트의 저장소/라이브 링크 포함. 최신 성과(2026-12-25 ~ 12-27 실측) 반영 — 범용 비서실 v2.23.0(E2E 411/411), IRONFRONT v0.6.0(365/365), SpeakFlow v11(585), 비비의 찻잎 언덕 v6(125), 대성 AI 영상광고 4편(유튜브 공개 업로드), 밝은성모안과 'ㅅㅁ' 디자인 공모전 2점(제작 완료).
- **블라인드본(`/blind`, `blind.pdf`)**: 블라인드 채용 공고 제출용입니다. 지원자를 알아볼 수 있는 모든 항목이 **0건**이어야 합니다.
  - 이름/이니셜/핸들, 이메일·전화번호
  - 학교·전공·학위·재학 기간, 생년월일·나이
  - 현직 관련 표현(직무·기관·부대·근무 형태 등), 사진/이미지
  - 이름이 드러나는 앱 링크(비서실 앱)와 GitHub 링크. 외부 링크는 이름이 드러나지 않는 라이브 데모와 유튜브 영상만 허용
- 두 페이지의 프로젝트 목록·카테고리 수·케이스 수·공모전 표(7행)·제작 사례 카드·수치는 같습니다. 금지어 목록은 `scripts/test_site.py` 에 조각으로 조합해 두었고(파일에 그대로 적지 않음), 소스·DOM·PDF 텍스트에서 자동 검사합니다.
- 공개본 footer의 `블라인드 제출용 버전` 링크는 `rel="nofollow"` 이고, 블라인드 페이지는 `meta robots noindex, nofollow` · `robots.txt Disallow` · `_headers X-Robots-Tag` 세 겹으로 검색엔진에서 제외합니다.

## 검증과 배포

```bash
# 의존 도구: Python 3(+ playwright, pypdf), Node 22+
npm test                 # 정적 검증 (블라인드 금지어 0건 assert 포함)
npm run assets           # og.png · blind.pdf 재생성 (Chromium 공유 라이브러리가 필요하면 CHROME_LIB_PATH=...)
npm run build            # prebuild(test) → dist/ 조립
npx wrangler pages deploy dist --project-name beomyong-portfolio --branch main
npm run verify:live      # 라이브 검증 + 스크린샷 → /workspace/deliverables/beomyong-portfolio-update-20261227
```

- 정적 서버 미리 보기: `python3 -m http.server 8787` (공개본 `/`, 블라인드본 `/blind.html`)
- 라이브 검증은 공개본·블라인드본을 PC 1440×900 · 모바일 390×844 · 다크 모드 · 필터 · 인쇄 보기에서 확인하고 콘솔 오류 0건과 가로 넘침 0을 검사합니다. 블라인드본은 라이브 DOM·HTML·인쇄 PDF 에서도 금지어 0건을 다시 확인합니다.
- 배포는 Cloudflare Pages 직접 업로드(`wrangler pages deploy`)를 사용합니다. `main` 브랜치에 푸시한 뒤 `dist/`를 배포하면 됩니다.

## 라이선스

MIT (`LICENSE`)
