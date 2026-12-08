---
title: "MinIO 설치하고 mc로 써보기"
pubDatetime: 2024-04-05T16:06:43+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "AWS 없이 쓸 S3 대체 오브젝트 스토리지로 MinIO를 설치하고 mc 클라이언트로 bucket 생성과 파일 업로드·다운로드를 해본 기록이다."
tags: [minio, object-storage, s3, til]
topic: "레이크하우스·테이블 포맷"
---

> 2024년 4월에 MinIO RELEASE.2024-03-30 기준으로 정리한 메모입니다.

회사에서 오브젝트 스토리지 관련하여 S3를 사용하던 도중, AWS가 없을 때 대체할 오브젝트 스토리지를 찾아보다가 MinIO를 알게 됐다.
오픈소스로서 분산 모드로 사용도 가능하여 데이터 레이크나 저장소로 활용하기 좋을 것 같아서 설치하고 기록해본다.

> 05/01 추가: 기존 단일 모드 → Distributed Mode 변경 완료

## 1. MinIO 설치

```
# MinIO install
wget https://dl.min.io/server/minio/release/linux-amd64/minio

# MinIO 권한 부여
chmod +x minio
```

## 2. MinIO Client 설치

```
# MinIO client install
wget https://dl.min.io/client/mc/release/linux-amd64/mc

# MinIO client 권한 부여
chmod +x mc
```

## 3. MinIO 서버 구동

```
# 서버 포트 및 스토리지로 사용될 폴더 위치 기입
./minio server --address :28089 ./data01
```

## 4. MinIO 서버 접속 정보

기본적으로 제공해주는 `minioadmin` / `minioadmin` 정보로 접속하면 된다.

## 5. MinIO client를 이용한 오브젝트 스토리지 이용

```
# MinIO를 사용하기 위한 설정 등록
./mc alias set minio http://<minio-host>:28089 minioadmin minioadmin
```

## 6. MinIO client 사용

### 1) Bucket 생성

```
./mc mb minio/testbucket
```

### 2) Bucket File PUT

```
./mc put ./test1.csv minio/testbucket
./mc ls minio/testbucket
```

### 3) Bucket File GET

```
./mc get minio/testbucket/test1.csv ./test2.csv
```

---

> 이 글은 velog에 올렸던 「minIO」(2024-04-05)를 다듬은 글입니다.
