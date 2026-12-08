---
title: "SeaweedFS 정리: Haystack 구조부터 S3 API까지"
pubDatetime: 2026-11-27T08:50:51+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "작은 파일 수십억 개를 위한 분산 스토리지 SeaweedFS의 구조, 복제와 Erasure Coding, tiered storage, S3 API를 정리했다."
tags: [seaweedfs, object-storage, s3]
topic: "레이크하우스·테이블 포맷"
---

예전에 MinIO를 정리한 적이 있는데, 최근에 SeaweedFS README를 보다가 "MinIO가 2026년 4월에 개발을 멈췄다"는 문장을 봤다.
object storage를 다시 골라야 하는 상황이 오면 후보로 계속 나오는 게 SeaweedFS라서, 어떤 구조인지 정리해본다.

> SeaweedFS는 수십억 개 파일을 저장하고 빠르게 서빙하는 걸 목표로 만든 분산 스토리지다.
> Facebook의 Haystack 논문에서 출발했고, 작은 파일을 큰 volume 파일 하나에 묶어 저장하는 방식으로 파일 하나를 디스크 한 번에 읽는다.
> 그 위에 S3 API, POSIX(FUSE), WebDAV, HDFS 호환 인터페이스를 올려서 쓴다. 라이선스는 Apache 2.0이다.

---

## 1. 왜 나왔나

일반 파일시스템이나 HDFS는 파일마다 metadata(inode, NameNode 항목)를 따로 들고 있다.
파일이 크고 개수가 적으면 문제가 없는데, 작은 파일이 수십억 개가 되면 얘기가 달라진다.

| 문제                        | 이유                                            |
| --------------------------- | ----------------------------------------------- |
| metadata가 너무 커짐        | 파일마다 inode나 NameNode 메모리를 차지         |
| 읽을 때 disk seek가 여러 번 | metadata 읽고, 위치 찾고, 데이터 읽고           |
| 디스크 낭비                 | 블록 단위 할당이라 작은 파일도 최소 크기를 차지 |

Facebook이 사진 저장용으로 만든 Haystack이 이걸 해결한 방식은 단순하다.
작은 파일을 큰 파일 하나에 이어 붙이고, 파일 위치는 메모리 index로 찾는다.
SeaweedFS의 blob store가 이 구조를 그대로 가져왔고, erasure coding은 후속 논문인 f4에서 가져왔다.

---

## 2. 구조

![SeaweedFS 구조 다이어그램: S3 클라이언트와 FUSE·WebDAV는 S3 gateway·Filer를 거쳐 접근하고, Filer는 메타데이터를 외부 DB에 두며, Master가 volume 위치와 file id를 관리하고 실제 데이터는 volume server에 저장된다](./images/seaweedfs/architecture.svg)
_SeaweedFS GitHub README의 아키텍처 그림을 바탕으로 다시 그림_

| 컴포넌트          | 하는 일                                                                              |
| ----------------- | ------------------------------------------------------------------------------------ |
| Master            | 어떤 volume이 어느 volume server에 있는지 관리하고 file id를 발급. 1대 또는 Raft 3대 |
| Volume server     | 실제 데이터 저장. append-only volume 파일에 blob을 쌓음                              |
| Filer (선택)      | 디렉터리와 파일 이름을 붙여줌. metadata는 외부 DB에 저장                             |
| S3 gateway (선택) | filer 앞에 붙는 stateless S3 API 서버                                                |

Master + Volume만 있으면 file id로 읽고 쓰는 blob store다.
여기에 Filer를 붙이면 `/buckets/a/b.parquet` 같은 경로를 쓸 수 있고, 그 위에 S3, FUSE, WebDAV가 올라간다.

### 2-1. 읽기/쓰기 흐름

```
[쓰기]
Client ──▶ Master : file id 발급 요청
Client ◀── Master : file id + 쓸 volume server 주소
Client ──▶ Volume server : 데이터 업로드

[읽기]
Client ──▶ Volume server : file id로 바로 요청 (volume 위치는 client가 캐시)
```

중요한 건 master가 읽기 경로에 끼지 않는다는 점이다.
master는 파일이 아니라 volume만 관리한다. README 표현으로는 파일이 수십억 개인 클러스터도 volume은 수천 개 수준이라 master가 작게 유지된다.

### 2-2. Volume

volume은 작은 파일 여러 개를 이어 붙인 큰 파일 하나다.

| 항목            | 내용                                         |
| --------------- | -------------------------------------------- |
| 기본 크기       | 30GB (`-volumeSizeLimitMB`로 변경)           |
| 최대 크기       | large-disk 빌드에서 8TB                      |
| 파일당 metadata | 디스크에 40 bytes                            |
| 메모리 index    | blob당 16 bytes                              |
| 큰 파일         | 몇 MB 단위 chunk로 나눠서 각각 blob으로 저장 |

volume server는 index를 메모리에 들고 있어서 파일 하나를 disk seek 한 번으로 읽는다. 이게 README가 말하는 O(1) disk read다.

> **tradeoff**: S3 bucket마다 collection이 따로 생기고, collection마다 volume이 여러 개 필요하다. volume 기본값이 30GB라 bucket이 많으면 디스크가 빨리 찬다. wiki에서는 volume 크기를 1GB나 512MB로 줄이라고 권한다.

---

## 3. Filer와 metadata store

Filer는 디렉터리 구조를 담당하는데, metadata를 직접 저장하지 않고 고른 DB에 맡긴다.

| 종류    | 예시                               | lookup  |
| ------- | ---------------------------------- | ------- |
| 내장    | leveldb2 (기본값)                  | O(logN) |
| KV      | Redis                              | O(1)    |
| RDB     | MySQL, Postgres, TiDB, CockroachDB | O(logN) |
| 분산 KV | Cassandra, TiKV, etcd, HBase       | O(logN) |

wiki 기준으로 25종 정도를 지원한다. 일부(RocksDB, TiKV 등)는 직접 빌드해야 한다.

즉, O(1)은 volume server에서 blob을 읽는 부분 얘기다.
경로로 파일을 찾는 Filer 단계는 metadata store를 따라가서 대부분 O(logN)이고, 디렉터리 rename은 O(N)이다.

---

## 4. 복제와 Erasure Coding

### 4-1. Replication

volume 단위로 복제하고, 세 자리 숫자로 배치를 정한다.

```
x y z
│ │ └─ 같은 rack의 다른 서버에 추가 복제 수
│ └── 같은 DC의 다른 rack에 추가 복제 수
└─── 다른 DC에 추가 복제 수
```

| 값  | 의미                        | 총 복제 수 |
| --- | --------------------------- | ---------- |
| 000 | 복제 없음                   | 1          |
| 001 | 같은 rack 다른 서버에 1벌   | 2          |
| 010 | 같은 DC 다른 rack에 1벌     | 2          |
| 100 | 다른 DC에 1벌               | 2          |
| 110 | 다른 rack 1벌 + 다른 DC 1벌 | 3          |

총 복제 수는 각 자리 숫자의 합 + 1이다.

> **tradeoff**: 쓰기는 모든 replica가 성공해야 한다(W=N). replica 하나가 빠졌을 때 자동으로 복구하지 않고 volume이 read-only가 된다. `weed shell`에서 `volume.fix.replication`으로 직접 고쳐야 한다.

### 4-2. Erasure Coding

자주 안 쓰는 warm 데이터는 EC로 바꿔서 저장 공간을 줄인다.

| 항목      | 내용                                                       |
| --------- | ---------------------------------------------------------- |
| 방식      | RS(10,4). 오픈소스 버전 기본값                             |
| 저장 공간 | 원본의 1.4배. shard 4개까지 잃어도 복구                    |
| 변환 시점 | 쓰기 시점이 아니라 백그라운드. 쓰기에는 인코딩 비용이 없음 |
| 예시      | 30GB volume이 3GB shard 14개로 나뉨                        |

```
weed shell
> ec.encode -collection logs -fullPercent=95 -quietFor=1h
```

> **tradeoff**: EC volume은 삭제만 되고 수정은 안 된다. wiki의 벤치마크(서버 4대)에서 읽기 처리량은 일반 volume 31,435 req/s, EC 13,966 req/s, EC에서 서버 하나 내렸을 때 9,152 req/s였다. 비율 커스터마이징은 Enterprise 기능이다.

---

## 5. Tiered storage와 Cloud tier

disk type을 나눠서 collection별로 다른 디스크에 둘 수 있다.

```
weed volume -dir=/data1,/data2 -disk=ssd,hdd -master=master:9333
```

| 기능           | 하는 일                                                                        |
| -------------- | ------------------------------------------------------------------------------ |
| Tiered storage | NVMe, SSD, HDD처럼 disk type을 붙이고 collection을 원하는 tier로 배치          |
| Cloud tier     | 꽉 찬 volume의 `.dat` 파일을 S3 같은 cloud storage로 옮김. index는 로컬에 남음 |

cloud tier로 옮긴 volume은 read-only가 되고, 읽을 때 index로 위치를 찾아서 range request 한 번으로 가져온다.

> **tradeoff**: cloud로 올라간 chunk는 SeaweedFS 밖에서는 못 쓴다. S3 bucket에 파일 형태로 보이는 게 아니라 volume 파일 덩어리로 올라간다.

---

## 6. S3 API

`weed s3`는 filer 앞에 붙는 stateless gateway다. bucket 하나가 `/buckets/<bucket>` 경로와 collection 하나에 대응한다.

| 구분      | 내용                                                                                            |
| --------- | ----------------------------------------------------------------------------------------------- |
| 지원      | bucket/object/multipart 대부분, versioning, Object Lock, SSE(S3/KMS/C), presigned URL, IAM, STS |
| 부분 지원 | lifecycle은 transition rule 미지원                                                              |
| 미지원    | bucket replication, bucket notification, SelectObjectContent, static website                    |
| 추가      | S3 Tables(Iceberg 테이블 버킷)와 내장 Iceberg REST Catalog                                      |

로컬에서 띄워보는 건 `weed mini` 하나면 된다.

```
./weed mini -dir=./data
```

S3 Tables는 README에 나와 있지만 직접 써보지는 않았다. Polaris 같은 외부 catalog 대신 쓸 만한지는 따로 봐야 할 것 같다.

---

## 7. 다른 스토리지와 비교

SeaweedFS README에 있는 비교를 정리한 거라 한쪽 시각이라는 걸 감안해야 한다. README도 "금방 낡을 수 있다"고 적어뒀다.

| 비교 대상      | 차이                                                                                                   |
| -------------- | ------------------------------------------------------------------------------------------------------ |
| HDFS           | HDFS는 큰 파일에 맞춰져 있고 NameNode가 파일 metadata를 메모리에 들고 있음. SeaweedFS는 작은 파일 위주 |
| Ceph           | Ceph는 CRUSH 해시로 배치해서 topology가 바뀌면 데이터가 이동함. SeaweedFS는 master가 쓸 volume을 지정  |
| MinIO / RustFS | 작은 파일 최적화가 없고 POSIX API가 없음. README는 MinIO가 2026.04에 개발을 멈췄다고 적음              |

---

## 8. 언제 쓰면 좋을까

| 상황                                                | 선택                                 |
| --------------------------------------------------- | ------------------------------------ |
| 이미지, 썸네일, 로그 조각처럼 작은 파일이 아주 많음 | SeaweedFS                            |
| 온프레미스에서 S3 호환 storage가 필요               | SeaweedFS (S3 gateway)               |
| S3와 FUSE mount를 같은 데이터로 같이 써야 함        | SeaweedFS + Filer                    |
| 오래된 데이터는 싸게, 최신 데이터는 SSD에           | Tiered storage + EC                  |
| 큰 파일 위주 배치 분석, 이미 HDFS 운영 중           | 굳이 옮길 이유 적음                  |
| block storage까지 한 시스템에서 필요                | Ceph                                 |
| replica 장애를 자동으로 복구해줘야 함               | 운영 스크립트나 Enterprise 검토 필요 |

> 2026.11 기준 최신 버전은 4.55(2026.11.23)다.

---

## 참조

- [SeaweedFS GitHub](https://github.com/seaweedfs/seaweedfs)
- [SeaweedFS Wiki - Components](https://github.com/seaweedfs/seaweedfs/wiki/Components)
- [SeaweedFS Wiki - Replication](https://github.com/seaweedfs/seaweedfs/wiki/Replication)
- [SeaweedFS Wiki - Erasure Coding for warm storage](https://github.com/seaweedfs/seaweedfs/wiki/Erasure-Coding-for-warm-storage)
- [SeaweedFS Wiki - Filer Stores](https://github.com/seaweedfs/seaweedfs/wiki/Filer-Stores)
- [SeaweedFS Wiki - Tiered Storage](https://github.com/seaweedfs/seaweedfs/wiki/Tiered-Storage)
- [SeaweedFS Wiki - Cloud Tier](https://github.com/seaweedfs/seaweedfs/wiki/Cloud-Tier)
- [SeaweedFS Wiki - Amazon S3 API](https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API)
- [Finding a needle in Haystack (OSDI 2010)](http://www.usenix.org/event/osdi10/tech/full_papers/Beaver.pdf)
- [f4: Facebook's Warm BLOB Storage System (OSDI 2014)](https://www.usenix.org/system/files/conference/osdi14/osdi14-paper-muralidhar.pdf)

---

> 이 글은 velog에 올렸던 「Apache SeaweedFS」(2026-11-27)를 다듬은 글입니다.
