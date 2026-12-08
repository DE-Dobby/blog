---
title: "Apache Iceberg 테이블 최적화: 파티션·버킷·MOR·Compaction"
pubDatetime: 2026-04-05T14:59:18+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Hive(ORC) 테이블을 Iceberg로 옮기면서 정한 파티션·버킷 설계, MOR 쓰기 전략, Compaction 주기와 Trino로 성능을 재는 방법을 정리했다."
tags: [iceberg, trino, compaction, partitioning]
topic: "레이크하우스·테이블 포맷"
featured: true
---

> 2026년 4월, Trino + Iceberg(MOR) 환경에서 정리한 내용이다. 프로시저 이름과 파라미터는 Trino 버전에 따라 다를 수 있다.

Hive(ORC) 테이블을 Iceberg로 옮기면서 파티션, 버킷, 쓰기 방식, Compaction을 어떻게 정했는지와 그 이유를 정리했다.

> **대상 테이블**: Hive(ORC) → Apache Iceberg  
> **규모**: 일 약 6억 건 / ~1TB  
> **쿼리 엔진**: Trino (DBeaver로 성능 측정)  
> **Write 모드**: MOR (Merge-on-Read)

---

## 1. 파티션 설계

### 1.1 최종 구성

```
PARTITIONED BY (dt, code1)
```

| 파티션 컬럼 | 카디널리티   | 특이사항           |
| ----------- | ------------ | ------------------ |
| `dt`        | 일 단위 날짜 | 증분 적재 기준     |
| `code1`     | ~15          | 비교적 균등한 분포 |

### 1.2 설계 판단

- `dt × code1` 조합으로 파티션 프루닝 효과 확보
- 파티션 역할: **쿼리 프루닝(Partition Pruning)** 에 한정

---

## 2. 버킷(Bucket) 설계

### 2.1 버킷 컬럼 선정

| 항목       | 내용                 |
| ---------- | -------------------- |
| 버킷 컬럼  | `code2`              |
| 카디널리티 | **266**              |
| 버킷 수    | **64** (작업 기준값) |

**선정 이유**

- 조회 조건에 필수적으로 포함되는 컬럼 → 버킷 프루닝 효과 보장
- 조회 조건에 해당하는 후보 컬럼들 중 카디널리티가 가장 높아 버킷 분산에 유리

![Iceberg 테이블 레이아웃과 버킷 프루닝 다이어그램: dt 파티션 아래 code1 파티션, 그 아래 code2 기준 버킷 64개가 있다. 일부 버킷에만 파일이 몰려 있고 빈 버킷도 있다. dt와 code2 조건으로 조회하면 해당 파티션의 버킷 하나만 읽는다.](./images/iceberg-optimization/table-layout.svg)

### 2.2 Skew 이슈

- `code2`는 카디널리티 266이지만 데이터 분포가 극도로 불균형
- 상위 소수 값이 전체 데이터의 대부분을 차지
- 버킷 해시 분산을 적용해도 특정 버킷에 데이터 집중 불가피
- **결론**: 버킷 설계 목표를 데이터 균등 분산이 아닌 **스캔 범위 축소(1/N 프루닝)** 로 한정

### 2.3 버킷 수 결정 근거

- 빈 버킷은 파일을 생성하지 않음 → 버킷 수를 늘려도 파일 증가 없음
- 버킷 폴더는 실제 데이터가 존재할 때만 생성됨
- 128 버킷으로 상향 시 더 세밀한 프루닝 가능, 파일 수 비용 없음
- **현재 64 버킷 유지**
- **버킷을 늘린다고 해도 데이터 스큐가 심하기 때문에 테이블 재설계가 아닌 이상 의미가 없음**

### 2.4 주요 학습 사항

- 파티션 컬럼(`dt`, `code1`)은 DELETE 조건에 포함되지 않음
- 버킷 컬럼(`code2`)은 DELETE 조건에 포함됨 → 버킷 프루닝 작동
- Skew 데이터의 균등 분산은 구조적으로 불가 → 프루닝 이득이 현실적 목표

---

## 3. Write 전략: MOR (Merge-on-Read) 채택

### 3.1 비교 검토

| 항목        | COW (Copy-on-Write)     | MOR (Merge-on-Read)       |
| ----------- | ----------------------- | ------------------------- |
| Write 비용  | 높음 (전체 파일 재작성) | 낮음 (Delta 파일 추가)    |
| Read 비용   | 낮음                    | 높음 (읽기 시 병합)       |
| DELETE 처리 | 파일 전체 재작성        | Equality Delete 파일 생성 |
| 적합 패턴   | 읽기 중심               | 쓰기/삭제 중심            |

### 3.2 MOR 채택 이유

- **10분 주기 Equality DELETE 작업** 상시 실행 중
- COW 모드에서는 DELETE마다 해당 파일 전체 재작성 → 수용 불가 수준의 I/O 발생
- MOR에서 DELETE → **Equality Delete 파일** 행 단위 생성, Write 비용 최소화

### 3.3 MOR DELETE 동작 특성

```
DELETE 실행
  └─▶ Equality Delete 파일 생성 (행 단위, 메타데이터 업데이트 아님)
        └─▶ Manifest 파일은 Delete 파일과 1:1 확장되지 않음
              └─▶ Compaction 실행 시 병합 및 제거
```

---

## 4. Compaction 전략

### 4.1 스케줄링 설계

| 구분             | 주기           | 목적                                           |
| ---------------- | -------------- | ---------------------------------------------- |
| Delete 파일 병합 | **6시간** 간격 | Equality Delete 파일 누적 해소, Read 성능 유지 |
| 메타데이터 정리  | **일 1회**     | Snapshot, Manifest 파일 정리                   |

![Iceberg 유지보수 주기 다이어그램: 10분마다 DELETE가 들어와 delete 파일이 쌓이고, 6시간마다 optimize가 data 파일과 delete 파일을 128MB 파일로 다시 쓰며 delete 파일을 없애고, 하루 한 번 expire_snapshots와 remove_orphan_files가 오래된 snapshot과 파일을 지운다.](./images/iceberg-optimization/maintenance-timeline.svg)

### 4.2 Compaction 쿼리 (단일 테이블 기준)

```sql
-- Delete 파일 병합
ALTER TABLE iceberg_table
EXECUTE optimize(file_size_threshold => '128MB')
WHERE dt = current_date;

-- 메타데이터 정리 (일 배치)
ALTER TABLE iceberg_table
EXECUTE expire_snapshots(retention_threshold => '7d');

ALTER TABLE iceberg_table
EXECUTE remove_orphan_files(retention_threshold => '7d');
```

- 단일 테이블 구성이므로 `dt` 기반 단일 Compaction 쿼리로 충분

---

## 5. 성능 측정 방법

### 5.1 측정 기준

- **도구**: Trino + DBeaver
- **측정 지표**:
  - `EXPLAIN ANALYZE` → SOURCE 프래그먼트의 **Physical Input size** 및 **Splits count**
  - DBeaver 결과 탭의 **Elapsed Time**

### 5.2 측정 예시

```sql
EXPLAIN ANALYZE
SELECT *
FROM iceberg_table
WHERE dt = '2025-01-01'
  AND code2 = 'target_value';
```

- Physical Input size 감소 → 파티션/버킷 프루닝 효과 확인
- Splits count 감소 → 스캔 파일 수 감소 확인

---

## 6. 주요 설계 원칙 정리

| 원칙                                  | 내용                                                  |
| ------------------------------------- | ----------------------------------------------------- |
| 빈 버킷 비용 없음                     | 버킷 수 증가가 파일 수 증가로 이어지지 않음           |
| MOR DELETE = Equality Delete 파일     | 메타데이터 업데이트가 아닌 행 단위 파일 생성          |
| Manifest와 Delete 파일은 1:1 아님     | Manifest는 Delete 파일 수에 비례해 선형 증가하지 않음 |
| 파티션 컬럼 ≠ DELETE 대상             | `dt`, `code1`은 DELETE WHERE 절에 포함되지 않음       |
| 버킷 컬럼 Skew는 구조적으로 해소 불가 | `code2` 기준 프루닝 이득이 현실적 목표                |

---

## 7. 향후 검토 항목

- [ ] 버킷 수 64 → 128 상향 여부 결정 (프루닝 효과 실측 후)
- [ ] Compaction 6시간 주기 적정성 검증 (Delete 파일 누적 모니터링)

---

> 이 글은 velog에 올렸던 「Apache Iceberg 최적화」(2026-04-05)를 다듬은 글입니다.
