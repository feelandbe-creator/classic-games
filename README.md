# MindDeck — 고전 카드·두뇌 게임 사이트

프리셀(FreeCell), 클론다이크 솔리테어, 스파이더 솔리테어, 스도쿠, 지뢰찾기, 마작 솔리테어 6종을 설치·회원가입 없이 브라우저에서 바로 즐기는 무료 고전 카드·두뇌 게임 사이트입니다.

- 라이브 URL: https://feelandbe-creator.github.io/classic-games/
- 저장소: https://github.com/feelandbe-creator/classic-games
- 임시 브랜드명: **MindDeck** (전용 `.com` 도메인·브랜드 확정 시 교체 가능하도록 구성)

모든 카드·마작패 그림(SVG), 게임 규칙·판정 로직, 스도쿠 퍼즐 생성기, 마작의 풀리는 배치 생성기까지 **외부 라이브러리·CDN·타사 이미지·사운드 없이 100% 자체 제작**했습니다. 페이지는 정적 HTML/CSS/JS이며 GitHub Pages에서 그대로 서빙됩니다.

## 수록 게임 6종

| 게임 | 파일 | 주요 기능 |
| --- | --- | --- |
| 프리셀 | `freecell.html` | 4 프리셀 + 4 파운데이션 + 8 캐스케이드, 클릭·더블클릭(파운데이션/빈 셀)·드래그, 스마트 원탭 자동 이동, 무제한 Undo, 힌트, 자동 완성, 게임 번호(1~1,000,000 시드), 오늘의 도전, 승수·연승 로컬 저장 |
| 클론다이크 솔리테어 | `klondike.html` | 1장/3장 뽑기 전환, 클릭·더블클릭·드래그, 스마트 원탭 자동 이동, Undo, 힌트, 자동 완성, 게임 번호, 오늘의 도전, 빈 덱 재활용 |
| 스파이더 솔리테어 | `spider.html` | 1수트(쉬움)·2수트(보통)·4수트(어려움), 같은 수트 내림차순 묶음 이동, 스마트 원탭 자동 이동(같은 수트 우선), 덱 5회 나눔(빈 열 있으면 불가), K→A 세트 자동 제거, Undo, 힌트, 게임 번호, 오늘의 도전 |
| 스도쿠 | `sudoku.html` | 쉬움·보통·어려움 + 오늘의 퍼즐(날짜 시드, 유일해 보장), 메모(연필) 모드, 숫자·행열박스 하이라이트, 실수 체크, Undo, 키보드 입력, 타이머 |
| 지뢰찾기 | `minesweeper.html` | 초급(9×9·10)·중급(16×16·40)·고급(30×16·99, 모바일·세로 화면에서는 16×30 세로 회전), 첫 클릭 안전 보장(주변 8칸 포함), 우클릭 깃발, 모바일 깃발 모드, 코드(두 번 누르기), 타이머·남은 지뢰 수 |
| 마작 솔리테어 | `mahjong.html` | 전통 마작패 144장(만수·통수·삭수 27종×4 + 바람 4종×4 + 삼원 3종×4 + 화패 4 + 계절 4), 자체 SVG 타일 42종, 거북이(Turtle)·성(Fortress)·피라미드(Pyramid) 3종 레이아웃, 역산 방식으로 **항상 풀 수 있는 패 배치**만 생성(시드 게임 번호·오늘의 도전), 열린 패 강조·같은 패 표시 토글, 무제한 Undo, 힌트, 남은 패 재셔플(풀 수 있는 배치 보장), 팝·페이드 애니메이션·Web Audio 효과음, 타이머·점수·연승 |

### 공통 UI

- 데스크톱 고정 좌측 사이드바(256px) + 모바일 `☰` 왼쪽 드로어
- `시스템 | 라이트 | 다크` 3단 슬라이드 테마 단추 (`localStorage['md:theme']`, 첫 페인트 전 적용)
- 눈이 편한 딥 그린 펠트 카드판, 다크 모드 전용 색상 토큰
- 게임 페이지 상단 탭: `게임 플레이` | `규칙 및 공략` | `FAQ` — 첫 화면은 게임판이 바로 보이고, 규칙·공략·FAQ는 DOM에 충실히 포함(애드센스 승인 대비 콘텐츠), `#tab=guide` / `#tab=faq` 해시 지원
- 모든 기록(승리·연승·최고 기록·최근 플레이·오늘의 도전 완료)은 `localStorage`에만 저장 — 서버 전송 없음
- PWA: `manifest.json` + `sw.js`(오프라인 캐시, HTML network-first, 정적 자산 stale-while-revalidate)
- 모바일(`≤720px`) 컴팩트 게임 화면: 게임 플레이 탭에서 큰 제목·설명·배지를 접고 작은 ‘소개·정보’ 토글로 펼침, 보드 위 핵심 컨트롤바 1줄(새 게임 · 되돌리기 · 힌트 · 이동/시간) + `⋯` 더 보기, 보드 패딩 3px·카드 간격 2px로 카드 폭 최대 확보(가로 잘림·가로 스크롤 0)
- 스마트 원탭(1-Tap) 이동: 모바일에서 기본 ON(‘⋯’ 더 보기 안의 ‘원탭 이동’ 단추로 끄고 켜기, 데스크톱은 기본 OFF). 카드를 한 번 탭하면 파운데이션 → 이어 붙일 열 → 빈 열/빈 프리셀 순으로 자동 이동하며 선택 후 클릭·드래그도 그대로 지원
- 스도쿠는 390×844 화면에서 9×9 보드·1~9 키패드·메모 토글이 스크롤 없이 한 화면에 들어오며, 지뢰찾기 고급은 모바일·세로 화면에서 16열 × 30행 세로 배치로 자동 회전
- 마작 솔리테어는 144패 전체가 390×844 화면 폭에 맞춰(타일 폭 24px) 가로 스크롤 없이 한 화면에 들어오며, 층별 반 칸 오프셋·3D 베벨·그림자로 다층 적층감을 표현합니다. 다크 모드에서는 펠트와 타일 베벨 색을 따로 조정합니다
- 외부 요청 0건: 외부 폰트·CDN·분석 도구·광고 스크립트 미포함

## 파일 구조

```
projects/classic-games/
├── index.html            홈(게임 카드 6종 · 오늘의 데일리 챌린지 · 내 기록 · 최근 플레이 · 안내)
├── freecell.html         프리셀
├── klondike.html         클론다이크 솔리테어
├── spider.html           스파이더 솔리테어
├── sudoku.html           스도쿠
├── minesweeper.html      지뢰찾기
├── mahjong.html          마작 솔리테어
├── about.html            사이트 소개
├── privacy.html          개인정보처리방침
├── contact.html          문의 (j2doc@naver.com)
├── manifest.json         PWA 매니페스트
├── sw.js                 서비스 워커 (오프라인 캐시)
├── robots.txt · sitemap.xml · .nojekyll
├── assets/
│   ├── styles.css        전체 스타일시트 (라이트/다크 토큰 · 카드 · 게임판 · 반응형)
│   ├── site.js           테마 3단 전환 · 사이드바 드로어 · 탭 · 토스트 · SW 등록
│   ├── games-common.js   카드 모델/SVG · 시드 난수 · localStorage 기록 · 오버레이 · 드래그 고스트
│   ├── favicon.svg · icon-192.png · icon-512.png · apple-touch-icon.png
├── js/
│   ├── freecell.js · klondike.js · spider.js · sudoku.js · minesweeper.js · mahjong.js
│   └── home.js           홈(데일리 번호·기록 요약·최근 플레이)
├── tools/
│   ├── build_pages.py    공통 레이아웃 + 게임별 규칙·FAQ로 HTML 10종 생성
│   └── make_icons.py     PWA 아이콘 PNG 생성
├── test/
│   ├── verify.py         Playwright 전수 검증 스크립트(339항목)
│   └── verify-result.json
└── preview-*.png         검증 스크린샷
```

## 검증 (Playwright)

```bash
LD_LIBRARY_PATH=/workspace/.build-tools/sysroot/usr/lib/x86_64-linux-gnu \
PLAYWRIGHT_BROWSERS_PATH=/workspace/.build-tools/pw \
PYTHONPATH=/workspace/.build-tools/pylib \
python3 projects/classic-games/test/verify.py
```

- 데스크톱(1440×900) · 모바일(390×844) · 라이트/다크 모드
- 10개 페이지 HTTP 200, 콘솔 에러 0, 요청 실패 0, 외부 요청 0
- 6종 게임 실제 조작: 프리셀 드래그/더블클릭/클릭 이동/힌트/Undo/시드 결정성, 클론다이크 1·3장 뽑기/재활용/힌트/Undo, 스파이더 덱 나눔/수트 전환/힌트/Undo/시드, 스도쿠 난이도·데일리 결정성/입력/메모/실수 체크/키보드/하이라이트/Undo/타이머, 지뢰찾기 첫 클릭 안전/깃발/우클릭/깃발 모드/난이도/패배·재도전, 마작 솔리테어 144패 렌더/열린 패·막힌 패 구분/열린 패 짝 제거·팝 애니메이션/Undo/막힌 패 거부/선택 전환/힌트/섞기·섞기 Undo/레이아웃 3종 전환/시드 결정성/15개 시드×레이아웃 해법 검증/승리 콘페티·모달·기록 저장
- 탭 전환(규칙 및 공략 · FAQ · 아코디언), 테마 3단 전환, 모바일 드로어, 가로 넘침 검사
- 모바일 컴팩트 레이아웃(접힌 머리·소개 토글·핵심 컨트롤 1줄·⋯ 더 보기), 보드 패딩/간격 ≤3px, 카드 폭 하한, 가로 잘림·가로 스크롤 0건
- 스마트 원탭 이동 우선순위(파운데이션 → 이어 붙일 열 → 빈 열/빈 프리셀, 스파이더 같은 수트 우선), 원탭 OFF 시 선택 후 탭 호환, 데스크톱 옵션
- 스도쿠 390×844 한 화면 맞춤, 지뢰찾기 고급 16×30 세로 회전(좌표 매핑·가로 스크롤 0), 초급/중급 화면 폭 맞춤
- 최종 결과: **339 / 339 통과** (`test/verify-result.json`)

## 배포

GitHub Pages(`main` 브랜치 루트)로 `https://feelandbe-creator.github.io/classic-games/`에 서빙됩니다. 모든 경로는 상대 경로이고 `manifest.json`도 `start_url: "./index.html"`, `scope: "./"`로 프로젝트 하위 경로에 맞춰져 있습니다.

## 브랜드·도메인 교체 시 손볼 곳

1. `tools/build_pages.py`의 `BRAND`, `SITE`(사이트 URL), `MAIL` 후 재실행: `python3 projects/classic-games/tools/build_pages.py`
2. `manifest.json`의 `name` / `short_name`
3. `sw.js`의 `VERSION`(캐시 갱신용)과 `CACHE_PREFIX`
4. `assets/favicon.svg`, `assets/icon-*.png`(또는 `tools/make_icons.py` 수정 후 재생성)
5. `robots.txt` · `sitemap.xml`의 URL

## 문의

- 이메일: j2doc@naver.com
- 공개 페이지에는 운영자 개인 정보나 한의원 명칭을 표기하지 않습니다.
