# 계산과학 뉴스룸

[뉴스룸](https://mansuchung314-oss.github.io/computational-science-news/) · [주요 RSS](https://mansuchung314-oss.github.io/computational-science-news/major.xml) · [전체 RSS](https://mansuchung314-oss.github.io/computational-science-news/feed.xml)

복잡계 물리, 기상, 기후, 화학, 유체역학, 기계·항공, 천문학 분야의 계산과학 소식을 모아 읽는 독립 게시판입니다. Max Planck Society나 기사 출처인 매체와 제휴 관계가 없습니다.

## 사용

- 분야를 선택하고 검색창에서 원제, 저널명, 계산 방법으로 찾을 수 있습니다. 글을 누르면 원문이 열립니다.
- 별도로 선정한 글은 한국어로 요약합니다. 자동 수집한 글은 원제와 분류한 방법을 표시합니다. 초록과 기사의 본문은 싣지 않습니다.
- 주요 소식은 선별한 글, 자동으로 분류한 뉴스·논평, Nature·Science와 Physical Review Letters 편집진 추천 논문 등을 대상으로 합니다. 인용 수나 학계의 합의를 측정하는 지표는 아닙니다.
- RSS 주소를 구독하면 게시판을 닫은 동안에도 RSS 앱에서 새 소식을 받을 수 있습니다. 브라우저 알림은 탭이 열려 있을 때에만 동작합니다. 알림 설정과 북마크는 해당 브라우저에 저장됩니다.

## 수집과 배포

GitHub Actions가 매시 7, 22, 37, 52분에 실행을 요청합니다. GitHub 대기열 및 매체 발행 간격에 따라 지연될 수 있습니다. [공개 저장소에서 60일 동안 활동이 없으면 예약 실행이 중단될 수 있습니다.](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) 이 경우 Actions에서 Science news를 다시 활성화하면 됩니다.

1. 이전에 게시한 board.json을 가져옵니다. collect.py는 각 출처에서 새 글을 확인하고, 일부 저널의 RSS를 읽을 수 없으면 Crossref에 등록된 서지 정보를 확인합니다.
2. 제목과 설명에서 분야와 계산 방법이 모두 일치하는 글을 분류합니다. 규칙은 TOPICS와 METHODS에, 출처는 FEEDS에 있습니다. 검색어 기반이라 누락과 오분류가 가능합니다. DOI 또는 제목이 같은 글은 하나로 합치며 curated.json의 글을 우선합니다.
3. 최근 90일의 자동 수집 결과와 선별 기사를 합쳐 최대 300건을 유지합니다. 수집 장애가 발생하면 기존 글을 보존합니다. build.py가 두 RSS와 정적 웹 파일만 dist에 모읍니다.
4. 배포는 Settings → Pages → Source에서 GitHub Actions를 사용합니다. 다른 저장소로 옮길 때는 워크플로의 SITE_URL, build.py의 기본 주소와 하단 GitHub 링크도 바꾸세요.

로컬 확인은 Python 3.11 이상에서 다음 명령으로 실행합니다. 외부 네트워크가 없다면 수집 단계에 --offline을 붙입니다.

```sh
python -m unittest -v
python collect.py
python build.py
python -m http.server 8000 --directory dist --bind 127.0.0.1
```

이미지는 NASA 등에서 제공한 주제별 참고 자료이며, 개별 저작자와 원본 링크는 하단 ‘이미지 출처’에 표기합니다. 글꼴은 Pretendard Variable을 사용합니다.
