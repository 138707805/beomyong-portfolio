# beomyong-portfolio

이범용(Beomyong Lee)의 이직용 포트폴리오 정적 사이트입니다.

- 라이브: <https://beomyong-portfolio.pages.dev>
- GitHub 프로필: <https://github.com/138707805>
- 문의: <lby76027108@gmail.com>

## 구성

| 파일 | 역할 |
| --- | --- |
| `index.html` | 전체 페이지(소개 · 역량 · 프로젝트 9개 · 케이스 스터디 2개 · 배경/공모전 · 연락) |
| `assets/styles.css` | 디자인 토큰, 라이트/다크 테마, 반응형(390px~), A4 인쇄 스타일 |
| `assets/app.js` | 테마 토글, 카테고리 필터, PDF 저장(`window.print`), 링크 복사 |
| `og.html`, `og.png` | Open Graph 대표 이미지(1200×630) |
| `404.html` | Cloudflare Pages 404 페이지 |
| `robots.txt`, `sitemap.xml` | 검색엔진용 |

빌드 도구 없이 동작하는 순수 정적 사이트(HTML + CSS + Vanilla JS)이며, 외부 폰트·스크립트·트래커를 불러오지 않습니다.

## 기능

- **카테고리 필터**: 전체 / AI Agent(4) / 웹앱·PWA(3) / 데이터·과학(1) / 게임(1)
- **라이트·다크 모드**: `localStorage`에 선택을 기억하고, 처음에는 OS 설정을 따릅니다.
- **이력서 PDF 저장**: `PDF로 저장` 버튼이 `window.print()`를 호출합니다. 인쇄용 CSS에서 A4 여백·숨김 요소·필터로 숨겨진 카드까지 모두 펼쳐 보여 줍니다.
- **링크 복사**: 현재 URL을 클립보드에 복사하고 토스트로 알립니다.

## 검증

```bash
# 정적 서버로 미리 보기
python3 -m http.server 8787
```

공개 전에 개인정보·민감 표현이 페이지와 소스에 없는지 별도 검사 스크립트로 확인했습니다. 라이브 검증(Playwright)은 데스크톱 1280×800 · 모바일 390×844 · 다크 모드 · 카테고리 필터 · 인쇄 보기에서 콘솔 오류 0건과 가로 넘침 0을 확인합니다.

배포는 Cloudflare Pages 직접 업로드(`wrangler pages deploy`)를 사용합니다. `main` 브랜치에 푸시한 뒤 같은 디렉터리를 배포하면 됩니다.

## 라이선스

MIT (`LICENSE`)
