---
title: "오픈소스 기여기 2: iceberg-rust 잘못 기록된 delete 파일 크기 무시하기"
series: "오픈소스 기여기"
seriesOrder: 2
pubDatetime: 2026-12-17T00:00:00+09:00
description: "옛 도구로 경로를 옮긴 Iceberg 테이블은 delete 파일 크기가 틀리게 기록돼 iceberg-rust에서 읽히지 않았다. 기록된 크기를 무시하는 스캔 옵션을 붙여 apache/iceberg-rust에 병합되기까지의 기록."
tags: [iceberg, iceberg-rust, rust, opensource, contribution]
topic: "레이크하우스·테이블 포맷"
ogImage: "./images/iceberg-rust-ignore-delete-file-sizes/pr-merged.png"
---

> apache/iceberg-rust [#3811](https://github.com/apache/iceberg-rust/pull/3811) (이슈 [#3575](https://github.com/apache/iceberg-rust/issues/3575)), 2026-12-16 병합

![apache/iceberg-rust PR #3811이 main에 병합된 화면](./images/iceberg-rust-ignore-delete-file-sizes/pr-merged.png)

## 어떻게 시작했나

Apache Iceberg 쪽 오픈소스 기여를 해 보겠다고 마음먹고 **가장 처음 맡은 이슈**가 이거다. 데이터 파이프라인이 Iceberg 위에서 돌고 있어서 Iceberg 생태계부터 보기로 했고, 그중 Rust 구현체인 iceberg-rust의 열린 이슈를 훑다가 담당자도, 연결된 PR도 없는 #3575를 골랐다.

이 이슈는 직접 찾은 버그가 아니라 다른 기여자가 올린 것이었다. 별생각 없이 고른 이슈였는데, 알고 보니 등록자가 예전 회사에서 아끼던 후배였다. 반가운 마음에 연락을 주고받으며 첫 기여를 이 이슈로 해 보기로 했다.

이슈에 맡아도 되는지 댓글로 물었고, 후배가 7분 만에 "아직 시작 안 했으니 가져가라"며 동의해 줬다. 같은 날 PR까지 열었다.

![이슈 #3575에서 DE-Dobby가 맡겠다는 댓글을 남기고 등록자가 동의한 화면](./images/iceberg-rust-ignore-delete-file-sizes/issue-pickup.png)

순서로는 처음이었지만 병합은 늦었다. 그 사이 나중에 시작한 [PyIceberg 기여](/blog/posts/pyiceberg-expire-snapshots-noop/)가 먼저 병합됐다.

## 문제: 기록된 크기가 실제 파일과 다르다

Iceberg 매니페스트에는 데이터 파일과 delete 파일마다 크기(`file_size_in_bytes`)가 적혀 있다. 읽는 쪽은 이 값을 믿고 Parquet 파일 끝(footer)부터 읽는다.

그런데 Iceberg Java 1.12.0 이전의 `rewrite_table_path`로 테이블 경로를 옮기면 이 값이 틀어질 수 있다([apache/iceberg#12554](https://github.com/apache/iceberg/issues/12554)). position delete 파일 안에는 데이터 파일 경로가 들어 있어서, 경로를 옮기면 delete 파일도 새로 써진다. 파일 크기는 바뀌는데 매니페스트에는 옛 크기가 그대로 남는다.

이런 테이블을 iceberg-rust로 읽으면 이렇게 된다.

|             | 매니페스트에 적힌 크기 | 실제 크기   | 결과                              |
| ----------- | ---------------------- | ----------- | --------------------------------- |
| delete 파일 | 960바이트              | 1,000바이트 | footer 위치를 잘못 잡아 읽기 실패 |

사실 iceberg-rust에는 크기가 비어 있으면(`None`) 저장소에 실제 크기를 물어보는 기능이 이미 있었다([#3433](https://github.com/apache/iceberg-rust/pull/3433)). 문제는 스캔(`plan_files`)이 항상 매니페스트의 크기를 채워 넘긴다는 점이었다. 그래서 일반 스캔으로는 그 길을 탈 수 없었다.

## 수정: 옵션을 켜면 기록된 크기를 비운다

![옵션이 꺼지면 기록된 크기 960바이트를 써서 읽기에 실패하고, 켜면 크기를 비워 저장소에서 실제 크기를 조회해 정상으로 읽는 흐름 비교](./images/iceberg-rust-ignore-delete-file-sizes/flow.svg)

스캔 빌더에 옵션 하나를 추가했다. 기본값은 꺼짐이다.

```rust
let scan = table
    .scan()
    .with_ignore_delete_file_sizes(true)
    .build()?;
```

켜면 이렇게 동작한다.

1. 옵션 값이 스캔 계획 단계를 거쳐 delete 파일 목록을 관리하는 `DeleteFileIndex`까지 전달된다.
2. `DeleteFileIndex`가 delete 파일을 돌려줄 때 크기를 `None`으로 비운다.
3. delete 파일 로더는 크기가 없으니 #3433에서 만든 길을 따라 저장소에서 실제 크기를 조회한다.

크기를 비우는 위치는 고민이 있었다. 스캔 작업으로 바꾸는 변환 단계에서 할 수도 있었지만, 그러면 기존 테스트 30곳 가까이를 고쳐야 했다. 결과는 같으니 `DeleteFileIndex`에서 처리했고, 원하면 옮기겠다고 PR에 적어 뒀다.

비용도 따져 봤다.

- 옵션을 켜면 delete 파일마다 메타데이터 요청이 한 번씩 더 나간다. 그래서 기본은 꺼 두고, 문제가 있는 테이블에서만 켜도록 했다.
- deletion vector는 이 크기를 쓰지 않으므로, 모든 delete 파일에 똑같이 적용해도 문제가 없다.

새로 공개되는 건 빌더 메서드 하나뿐이다.

## 테스트

- **스캔 테스트**: position delete 파일이 있는 테이블에서 옵션을 안 줬을 때, `false`일 때, `true`일 때 `plan_files` 결과를 확인했다.
- **`DeleteFileIndex` 단위 테스트**: equality delete와 position delete 모두 크기가 비워지는지 확인했다.
- 리뷰 중 요청을 받아, 크기가 실제로 틀린 상황을 재현하는 테스트도 추가했다.

## 리뷰와 병합

이슈를 올린 후배가 먼저 직접 돌려 봤다. 기록된 크기를 -40, -8, +8, +4096바이트씩 틀리게 해 보니, 옵션 없이는 모든 스캔이 footer에서 실패했고 옵션을 켜면 네 경우 모두 delete가 제대로 적용된 298행이 나왔다고 한다.

같은 리뷰에서 범위 밖 지적도 하나 받았다. 행 단위 삭제 때 쓰는 재작성(`plan_cow_rewrite_files`)은 스캔을 따로 만들어서 이 옵션이 먹히지 않는다는 것이었다. 이건 이 PR에 섞지 않고 후속 이슈([#3846](https://github.com/apache/iceberg-rust/issues/3846))로 뺐다.

![이슈 등록자의 승인 리뷰: 크기를 틀리게 한 시험 결과와 범위 밖 지적](./images/iceberg-rust-ignore-delete-file-sizes/pr-review.png)

이후 커미터가 승인했고, 그 사이 main에 들어온 다른 변경과 충돌이 나서 맞춰 준 뒤 12월 16일 병합됐다. PR을 연 지 2주 만이다.

## 배운 점

처음 시작한 기여가 나중에 시작한 것보다 늦게 병합됐다. PyIceberg는 하루 만에 병합됐는데, 이번에는 2주가 걸렸다. 저장소마다 리뷰 속도와 방식이 다르다. iceberg-rust는 공개 API가 바뀌면 `public-api.txt`를 같이 갱신해야 하고, 리뷰 중에는 force push 대신 merge로 main을 따라가는 등 지켜야 할 규칙이 꽤 있었다. 처음 기여하는 저장소라면 최근 병합된 PR 몇 개를 먼저 읽어 보는 게 가장 빠른 길이었다.

범위를 좁게 잡은 것도 도움이 됐다. 리뷰에서 나온 추가 지적을 그 자리에서 다 고치려 했다면 PR이 커지고 리뷰도 길어졌을 것이다. 지금 PR은 스캔 옵션 하나로 두고, 나머지는 후속 이슈로 나눠 따로 진행하고 있다.

---

- 이슈: [apache/iceberg-rust#3575](https://github.com/apache/iceberg-rust/issues/3575)
- PR: [apache/iceberg-rust#3811](https://github.com/apache/iceberg-rust/pull/3811)
- 후속 이슈: [apache/iceberg-rust#3846](https://github.com/apache/iceberg-rust/issues/3846)
- 원인이 된 Java 버그: [apache/iceberg#12554](https://github.com/apache/iceberg/issues/12554)
