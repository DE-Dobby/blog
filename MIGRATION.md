# velog 글 이전 가이드 (Migrating posts from velog)

velog에서 작성했던 글을 이 블로그로 옮길 때, **원래 작성일을 유지**하도록
frontmatter를 아래 형식으로 작성합니다.

## 파일 위치

- `src/content/posts/<slug>.md` (또는 `.mdx`)
- 파일 이름이 URL이 됩니다: `src/content/posts/iceberg-compaction.md` →
  `https://de-dobby.github.io/blog/posts/iceberg-compaction/`
- 하위 폴더도 URL에 반영됩니다 (`posts/velog/foo.md` → `/posts/velog/foo/`).
  URL에 넣고 싶지 않은 폴더는 이름 앞에 `_`를 붙이세요 (`posts/_velog/foo.md` → `/posts/foo/`).
- 영문 소문자·하이픈 slug를 권장합니다 (velog의 한글 slug를 그대로 써도 동작은 합니다).

## Frontmatter 형식

```yaml
---
title: "Iceberg 테이블 컴팩션 정리"
description: "목록·검색·RSS·OG 이미지에 쓰이는 한두 문장 요약 (필수)"
pubDatetime: 2023-04-12T21:30:00+09:00 # velog 최초 작성일 (필수)
modDatetime: 2023-05-01T10:00:00+09:00 # velog 마지막 수정일 (선택)
tags:
  - iceberg
  - data-lakehouse
topic: "레이크하우스·테이블 포맷" # 필수, 아래 6개 중 하나
canonicalURL: "https://velog.io/@<velog-id>/<velog-slug>" # 선택, 아래 참고
draft: false # true면 빌드에서 제외
featured: false # true면 홈의 '주요 글'에 크게 표시 (가장 최근 featured 글 1개)
series: "Iceberg 운영기" # 선택, 같은 이름끼리 시리즈로 묶임
seriesOrder: 1 # 선택, 시리즈 안에서의 순번 (1부터)
# ogImage: "./assets/cover.png"  # 선택, 카드 썸네일 + OG 이미지
---
```

| 필드                     | 필수 | 설명                                                                                                                              |
| ------------------------ | ---- | --------------------------------------------------------------------------------------------------------------------------------- |
| `title`                  | ✅   | 글 제목                                                                                                                           |
| `description`            | ✅   | 요약. velog의 "소개" 문구를 그대로 써도 됩니다                                                                                    |
| `topic`                  | ✅   | 글의 주제. 아래 [주제(topic)](#주제topic) 6개 값 중 하나. 블로그 안내 같은 메타 글만 `null`                                       |
| `pubDatetime`            | ✅   | **원래 작성일.** 이 값으로 정렬·표시·RSS `pubDate`가 정해집니다                                                                   |
| `modDatetime`            |      | 수정일. `pubDatetime`보다 늦으면 "수정일"로 표시되고 RSS `pubDate`로 쓰입니다. 이전 작업 자체는 수정으로 치지 않으려면 생략하세요 |
| `tags`                   |      | 생략 시 `others`. 한글 태그도 가능하지만 영문 소문자·하이픈을 권장합니다                                                          |
| `canonicalURL`           |      | velog 원문을 정본으로 두려면 지정. 이 블로그를 정본으로 삼으려면 생략하세요                                                       |
| `timezone`               |      | 기본값 `Asia/Seoul`. 다른 시간대 기준으로 날짜를 표시할 때만 지정                                                                 |
| `author`                 |      | 기본값 `DE-Dobby`                                                                                                                 |
| `hideToc`                |      | `true`면 목차 숨김                                                                                                                |
| `featured`               |      | `true`면 홈 "주요 글"에 크게 표시. 여러 개면 `pubDatetime`이 가장 최근인 글 하나만 보이고, 나머지는 "최근 글"에 나옵니다         |
| `series`                 |      | 시리즈 이름. 같은 문자열을 쓴 글끼리 묶여 `/series` 페이지, 홈 시리즈 섹션, 글 하단 "시리즈의 다른 글"에 나옵니다               |
| `seriesOrder`            |      | 시리즈 안의 순번(양의 정수). 카드에 `시리즈명 · 01`처럼 표시됩니다. 생략하면 작성일 순으로 정렬됩니다                           |
| `ogImage`                |      | 카드 썸네일과 OG 이미지. 글 기준 상대 경로(`./assets/cover.png`), `public/` 기준 절대 경로(`/images/x.png`) 또는 URL           |

### 주제(topic)

`topic`은 **필수**이며 아래 6개 값 중 하나만 쓸 수 있습니다. 철자가 다르거나 빠지면 빌드가 실패합니다
(가운뎃점은 `·`, U+00B7).

| 값                         | 목록 URL                        |
| -------------------------- | ------------------------------- |
| `레이크하우스·테이블 포맷` | `/blog/posts/topic/lakehouse/`  |
| `스트리밍·Kafka`           | `/blog/posts/topic/streaming/`  |
| `배치·처리 엔진`           | `/blog/posts/topic/batch/`      |
| `오케스트레이션·운영`      | `/blog/posts/topic/orchestration/` |
| `AI`                       | `/blog/posts/topic/ai/`         |
| `CS 노트`                  | `/blog/posts/topic/cs/`         |

- 글 목록(`/blog/posts/`) 위의 주제 버튼(전체 + 6개)으로 해당 주제 글만 모아 볼 수 있습니다.
- 블로그 안내처럼 어느 주제에도 속하지 않는 글은 `topic: null`로 둡니다. 이 경우 "전체"에만 나오고 카드 라벨이 없습니다.
- 주제를 추가·변경하려면 `src/utils/topics.ts`의 `TOPIC_NAMES`와 `TOPIC_SLUGS`를 함께 고칩니다.

### 썸네일과 읽기 시간

- 카드 썸네일은 `ogImage` → 본문의 첫 이미지 순서로 고르고, 둘 다 없으면 글 제목이 들어간 어두운 기본 썸네일을 씁니다. 글마다 따로 손댈 필요는 없습니다.
  본문 이미지를 썸네일로 쓰려면 URL이거나 `src/content/posts/` 아래에 있는 파일(상대 경로)이어야 합니다.
- 카드 위 라벨(eyebrow)은 시리즈 글이면 `시리즈명 · 0N`, 아니면 `topic` 값입니다. `topic: null`인 글은 라벨이 없습니다.
- "약 n분" 읽기 시간은 본문 길이(한글 약 500자/분, 영문 약 200단어/분, 코드는 줄 수 기준)로 자동 계산됩니다.

### 날짜 형식 주의

- 반드시 **시간대 오프셋(`+09:00`)을 포함한 ISO 8601** 형식으로 쓰세요.
  `2023-04-12` 처럼 날짜만 쓰면 UTC 자정으로 해석됩니다 (한국 시간으로는 같은 날 09:00이라 표시상 문제는 없지만, 오프셋을 명시하는 편이 안전합니다).
- 따옴표로 감싸지 마세요. YAML 날짜로 파싱되어야 합니다 (`pubDatetime: "2023-04-12"` ❌).
- 미래 날짜의 글은 해당 날짜(한국 시간 기준)가 되기 전까지 빌드에서 제외됩니다.

## 본문 이전 시 체크리스트

- velog 이미지(`velog.velcdn.com/...`)는 내려받아 `src/content/posts/images/<slug>/`에 두고
  `![설명](./images/<slug>/<name>.png)`처럼 상대 경로로 참조합니다 (빌드 시 최적화되고, 깨진 경로는 빌드 오류가 납니다).
- 본문 첫 줄의 `# 제목`은 지우세요 (제목은 frontmatter `title`로 렌더링됩니다).
- 글 안의 다른 velog 글 링크는 새 URL(`/blog/posts/<slug>/`)로 바꿔 주세요.
- 코드 블록 언어 지정(` ```python `)은 그대로 동작합니다.
