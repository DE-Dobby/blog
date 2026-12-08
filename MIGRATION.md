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
canonicalURL: "https://velog.io/@<velog-id>/<velog-slug>" # 선택, 아래 참고
draft: false # true면 빌드에서 제외
featured: false # true면 홈의 '추천 글'에 표시
# ogImage: "./assets/cover.png"  # 선택, 생략 시 제목으로 OG 이미지 자동 생성
---
```

| 필드                     | 필수 | 설명                                                                                                                              |
| ------------------------ | ---- | --------------------------------------------------------------------------------------------------------------------------------- |
| `title`                  | ✅   | 글 제목                                                                                                                           |
| `description`            | ✅   | 요약. velog의 "소개" 문구를 그대로 써도 됩니다                                                                                    |
| `pubDatetime`            | ✅   | **원래 작성일.** 이 값으로 정렬·표시·RSS `pubDate`가 정해집니다                                                                   |
| `modDatetime`            |      | 수정일. `pubDatetime`보다 늦으면 "수정일"로 표시되고 RSS `pubDate`로 쓰입니다. 이전 작업 자체는 수정으로 치지 않으려면 생략하세요 |
| `tags`                   |      | 생략 시 `others`. 한글 태그도 가능하지만 영문 소문자·하이픈을 권장합니다                                                          |
| `canonicalURL`           |      | velog 원문을 정본으로 두려면 지정. 이 블로그를 정본으로 삼으려면 생략하세요                                                       |
| `timezone`               |      | 기본값 `Asia/Seoul`. 다른 시간대 기준으로 날짜를 표시할 때만 지정                                                                 |
| `author`                 |      | 기본값 `DE-Dobby`                                                                                                                 |
| `hideToc`                |      | `true`면 목차 숨김                                                                                                                |

### 날짜 형식 주의

- 반드시 **시간대 오프셋(`+09:00`)을 포함한 ISO 8601** 형식으로 쓰세요.
  `2023-04-12` 처럼 날짜만 쓰면 UTC 자정으로 해석됩니다 (한국 시간으로는 같은 날 09:00이라 표시상 문제는 없지만, 오프셋을 명시하는 편이 안전합니다).
- 따옴표로 감싸지 마세요. YAML 날짜로 파싱되어야 합니다 (`pubDatetime: "2023-04-12"` ❌).
- 미래 날짜의 글은 해당 날짜(한국 시간 기준)가 되기 전까지 빌드에서 제외됩니다.

## 본문 이전 시 체크리스트

- velog 이미지(`velog.velcdn.com/...`)는 외부 링크로 그대로 둬도 되지만, 장기적으로는
  `src/content/posts/<slug>/` 또는 `src/assets/`로 내려받아 상대 경로로 바꾸는 것을 권장합니다.
- 본문 첫 줄의 `# 제목`은 지우세요 (제목은 frontmatter `title`로 렌더링됩니다).
- 글 안의 다른 velog 글 링크는 새 URL(`/blog/posts/<slug>/`)로 바꿔 주세요.
- 코드 블록 언어 지정(` ```python `)은 그대로 동작합니다.
