# MANMIN 블로그 성과 리포트 (manmin-blog-report)

네이버 블로그 **manmin72**(건축사 김만민)의 월간 통계를 색인·시각화하는 GitHub Pages 사이트입니다.
매월 초 네이버 블로그 통계 엑셀을 내려받아 업로드하면, 월별 인덱스와 대시보드가 자동 생성됩니다.

## 폴더 구조
```
manmin-blog-report/
├── index.html          ← 랜딩(월 목록, 자동 갱신)
├── assets/favicon.svg  ← MANMIN 아이콘
├── build_month.py      ← 월간 자동 생성 스크립트
├── trendkit.py         ← 세 리포트 공용 머리 · 배경 · 차트
├── youtube/ · web/     ← 유튜브 · 엔지니어링 웹 리포트
├── 2026-06/
│   ├── index.html      ← 그 달 데이터 인덱스(통계 지표 색인)
│   ├── dashboard.html  ← 성과 대시보드(차트)
│   └── data/*.xlsx     ← 네이버 통계 원본
└── README.md
```

## 매월 작업 순서
1. 매월 1일 09:30 이후 네이버 블로그 통계 엑셀 23종을 내려받는다.
2. `python build_month.py --src "엑셀폴더" --month YYYY-MM --period "YYYY.MM 월간"` 으로 월 인덱스와 랜딩을 만든다.
3. 대시보드(`dashboard.html`)의 DATA를 그 달 수치로 바꾼다.
4. 매월 3일 10:30 예약 작업이 푸시한다. GitHub Desktop · 웹 편집기는 함께 쓰지 않는다.
5. 1~10분 뒤 `https://manminkim-eng.github.io/manmin-blog-report/` 에서 확인한다.

배경 · 머리 · 차트는 `trendkit.py` 한 곳에서 고친다(블로그 · 유튜브 · 웹 공용).

## GitHub 최초 설정 (한 번만)
1. GitHub Desktop 설치·로그인 (github.com 계정)
2. File → Add local repository → 이 폴더 선택 → "create a repository" → 이름 `manmin-blog-report`
3. Publish repository (Public 체크 — Pages는 공개 저장소 필요)
4. github.com → 저장소 → Settings → Pages → Source: `main` / `/(root)` → Save
5. 몇 분 후 `https://<계정>.github.io/manmin-blog-report/` 공개

## 데이터
네이버 블로그 통계 지표 다운로드(월간). 원본 xlsx는 각 달 `data/` 폴더에 보관됩니다.
