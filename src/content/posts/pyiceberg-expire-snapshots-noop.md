---
title: "오픈소스 기여기 1: PyIceberg 스냅샷 만료 버그"
series: "오픈소스 기여기"
seriesOrder: 1
pubDatetime: 2026-12-08T00:00:00+09:00
description: "아무것도 만료하지 않는 expire_snapshots()가 새 metadata.json을 쓰던 버그를 찾아 이슈를 올리고, 6줄짜리 수정으로 apache/iceberg-python에 병합되기까지의 기록."
tags: [iceberg, pyiceberg, opensource, contribution]
topic: "레이크하우스·테이블 포맷"
featured: true
ogImage: "./images/pyiceberg-expire-snapshots-noop/pr-merged.png"
---

> apache/iceberg-python [#4638](https://github.com/apache/iceberg-python/pull/4638) (이슈 [#4637](https://github.com/apache/iceberg-python/issues/4637)), 2026-12-08 병합

![PR #4638 병합 완료](./images/pyiceberg-expire-snapshots-noop/pr-merged.png)

## 어떻게 발견했나

운영 중인 데이터 레이크에서 작은 append가 잦은 테이블에 스냅샷 만료(`expire_snapshots`)를 정기 유지보수 작업으로 붙이려고 준비하던 중이었다. 정리 동작을 시험하면서 PyIceberg 코드를 Java 구현과 나란히 놓고 보니, 지울 스냅샷이 0개여도 빈 삭제 요청을 커밋에 넣고 있었다. 운영에서 터진 장애가 아니라, 배치를 붙이기 전에 시험하다 찾은 버그다.

Iceberg 테이블은 커밋할 때마다 새 `metadata.json`을 쓴다. 그래서 스냅샷 만료(`expire_snapshots`) 같은 유지보수 작업은 **바뀐 게 없으면 아무것도 쓰지 않아야** 한다. 그런데 PyIceberg에서는 만료할 스냅샷이 하나도 없어도 새 메타데이터 버전이 생기고 있었다.

## 문제: 아무것도 안 지웠는데 새 버전이 생긴다

```python
table.maintenance.expire_snapshots() \
    .older_than(datetime.now() - timedelta(days=5)) \
    .commit()
# 막 만든 테이블이라 5일 넘은 스냅샷은 없다 → 바뀌는 게 없어야 정상
```

SQL 카탈로그로 직접 돌려 보니 아무것도 안 지웠는데 새 `metadata.json`이 생기고 `metadata-log`가 한 줄씩 늘었다. PyIceberg가 직접 커밋하는 SQL·Glue·Hive 카탈로그가 모두 해당된다.

운영과 같은 구성인 **Polaris REST 카탈로그**에서도 같은 시험을 해 봤는데, 여기서는 재현되지 않았다. 커밋을 서버(Java)가 처리하면서 빈 요청을 무시하기 때문이다. 그래서 당장 운영에 피해는 없었지만, 카탈로그에 따라 결과가 달라지는 건 그대로 둘 문제가 아니었다.

이게 단순히 파일 하나 더 생기는 문제로 끝나지 않는 이유가 있다. `write.metadata.delete-after-commit.enabled`를 켜 두면 메타데이터 로그는 정해진 개수만 유지된다. 그래서 의미 없는 버전이 하나 끼어들 때마다 **진짜 이전 버전 하나가 로그에서 밀려난다.** 매일 도는 유지보수 배치라면 쓸모 있는 이력이 조용히 사라지는 셈이다.

Java 구현은 이 경우 메타데이터를 그대로 둔다. 같은 카탈로그를 Java와 Python이 함께 쓰면 동작이 달라지는 것도 문제였다.

재현 조건과 영향, Java와의 차이를 정리해 이슈를 먼저 올렸다.

![이슈 #4637: 지울 게 없는 expire_snapshots가 새 메타데이터 버전을 쓴다](./images/pyiceberg-expire-snapshots-noop/issue-body.png)

## 원인: 빈 업데이트가 last_updated_ms만 올렸다

![수정 전후 비교: 빈 만료 요청이 새 메타데이터를 쓰던 흐름과, 수정 후 커밋을 건너뛰는 흐름](./images/pyiceberg-expire-snapshots-noop/flow.svg)

흐름을 따라가 보면 이렇다.

1. `expire_snapshots()`는 지울 스냅샷이 없어도 `RemoveSnapshotsUpdate(snapshot_ids=[])`를 스테이징한다.
2. 이 업데이트를 메타데이터에 적용하면서 **`last_updated_ms`가 현재 시각으로 바뀐다.**
3. 카탈로그는 커밋 전에 "기존 메타데이터와 새 메타데이터가 같으면 커밋을 건너뛰는" 검사를 한다. 그런데 `last_updated_ms` 하나가 달라져서 이 검사를 통과하지 못하고 새 버전을 쓴다.

## 수정: 지울 게 없으면 원래 메타데이터를 그대로 돌려준다

```python
@_apply_table_update.register(RemoveSnapshotsUpdate)
def _(update: RemoveSnapshotsUpdate, base_metadata: TableMetadata, context: _TableMetadataUpdateContext) -> TableMetadata:
    if not update.snapshot_ids:
        # 지울 게 없으면 기록할 변경도 없다.
        # 그래도 기록하면 last_updated_ms가 바뀌어 카탈로그의 커밋 생략 검사가 무력화된다.
        return base_metadata
    ...
```

코드는 6줄이다. 프로퍼티 제거(#4545)와 프로퍼티 설정(#4632)에서 같은 문제를 같은 방식으로 고친 선례가 있어서 그 패턴을 따랐다.

![PR #4638의 실제 변경: RemoveSnapshotsUpdate 핸들러에 추가된 6줄](./images/pyiceberg-expire-snapshots-noop/pr-diff-fix.png)

## 테스트

- **카탈로그 동작 테스트** (`test_catalog_behaviors.py`): 지울 게 없는 만료를 두 번 돌려도 `metadata_location`과 메타데이터 로그가 그대로인지 확인했다. 실제로 스냅샷을 지우는 만료는 여전히 커밋되는지도 같이 확인했다.
- **핸들러 단위 테스트** (`test_init.py`): `RemoveSnapshotsUpdate(snapshot_ids=[])`를 적용한 결과가 원래 메타데이터와 같은지 확인했다.

"안 써야 할 때 안 쓴다"와 "써야 할 때는 쓴다"를 같이 확인해야 수정이 다른 동작을 깨지 않았다는 걸 보여줄 수 있다.

## 리뷰와 병합

이슈와 PR을 같은 날 올렸고, 약 14시간 뒤 메인테이너 Fokko가 승인하고 병합했다. 리뷰에서 Java 쪽 `TableMetadata.Builder.removeSnapshots`에 빈 목록을 넣으면 변경이 생기지 않고 `build()`가 기존 메타데이터를 그대로 돌려준다는 점까지 직접 확인해 줬다. "Java와 같게 맞춘다"는 근거가 리뷰에서 검증된 셈이다.

![메인테이너 승인과 병합](./images/pyiceberg-expire-snapshots-noop/pr-review.png)

## 배운 점

처음 오픈소스 기여를 해 보겠다고 마음먹었을 때는 무작정 이슈 목록을 뒤지며 고칠 만한 버그를 찾았다. 그런데 막상 병합까지 간 첫 기여는 그렇게 찾은 게 아니라, **직접 운영하는 파이프라인을 손보다가 마주친 문제**였다.

내가 실제로 쓰는 기능이라 재현 조건과 영향을 정확히 알았고, 왜 고쳐야 하는지도 설명할 수 있었다. 그래서 6줄짜리 작은 수정이었지만 하루도 안 돼 병합됐다.

이번 기여에는 AI 코딩 도구도 한몫했다. 코드를 비교하고 수정 초안을 만드는 건 AI가 빨랐지만, 어떤 상황에서 왜 문제인지, 수정이 맞는지 판단하는 건 결국 직접 운영하며 쌓은 맥락이었다. 도구가 좋아진 만큼, 일하다 부딪힌 문제를 오픈소스로 되돌려 주는 문턱도 낮아졌다고 느낀다.

앞으로도 거창한 기여를 찾기보다, 이렇게 **일하면서 부딪힌 문제를 하나씩 오픈소스로 되돌려 주는 방식**으로 조금씩이나마 기여를 이어가고 싶다.

---

- 이슈: [apache/iceberg-python#4637](https://github.com/apache/iceberg-python/issues/4637)
- PR: [apache/iceberg-python#4638](https://github.com/apache/iceberg-python/pull/4638)
- 같은 패턴의 선행 수정: [#4545](https://github.com/apache/iceberg-python/pull/4545), [#4632](https://github.com/apache/iceberg-python/pull/4632)
