---
title: "오픈소스 개발기 2: Icebrewer 0.5.0, 화면을 바꾸고 예약 실행까지"
series: "오픈소스 개발기"
seriesOrder: 2
pubDatetime: 2026-12-31T20:00:00+09:00
description: "직접 써 보니 불편해서 화면을 바꾸고, 내부 데이터 파이프라인에 쓰려고 Python 수집을 넣었다. 예약 실행과 로그인까지, Icebrewer 0.1에서 0.5.0 사이에 달라진 것을 정리한다."
tags: [icebrewer, iceberg, datafusion, pyiceberg, python, opensource]
topic: "레이크하우스·테이블 포맷"
ogImage: "../../../public/images/icebrewer/v050-tables.png"
draft: false
---

[1편](/blog/posts/icebrewer/)에서 소개한 첫 버전 0.1은 한 사람이 자기 컴퓨터에서 직접 실행하는 도구였다. 그 뒤로 화면을 바꾸고, 수집 단계에 Python 코드를 넣고, 정해진 시각에 돌리고 여러 사람이 로그인해 쓰는 기능을 더해 0.5.0이 됐다. 전체 내용은 [변경 내역](https://de-dobby.github.io/Icebrewer/ko/changelog/)에 있다.

## 화면 바꾸기

직접 써 보니 아무리 생각해도 쓰기 불편했다. 그래서 화면을 바꿨다. 아래는 1편에서 만든 Dobby 매출 작업을 0.1과 0.5.0의 편집기에서 연 모습이다.

![0.1의 편집기. 수집, 변환, 제공 구역을 따라 큰 카드가 위에서 아래로 이어지고 오른쪽에 필터 설정이 있다](./images/icebrewer/editor.png)

![0.5.0의 편집기. 왼쪽에 메뉴가 있고 네 단계가 왼쪽에서 오른쪽으로 이어진다. 아래에 단계 도구와 결과, 오른쪽에 필터 설정이 있다](/blog/images/icebrewer/v050-editor.png)

- 그래프를 **왼쪽에서 오른쪽**으로 읽는다. 큰 카드 대신 작은 도형이라 네 단계가 한 줄에 들어온다.
- 결과가 **그래프 아래**로 내려왔다. 0.1에서는 오른쪽 칸에서 결과와 설정 탭을 오갔는데, 이제 설정을 고치면서 결과를 같이 본다.
- 구역마다 있던 + 버튼 대신 **단계 도구**가 한 줄로 놓였다. 넣을 수 있는 단계가 처음부터 보인다.
- 위쪽 메뉴에 작업 목록 하나만 있던 것이 왼쪽의 **작업, 테이블, 실행 기록, 연결** 메뉴가 됐다. 실행 기록은 날짜별로 모아 본다.
- 0.1에서 편집기의 테이블 카드를 눌러 보던 테이블은 메뉴에서 바로 연다. 데이터가 먼저 보이고, 이전 시점을 보거나 거르고 정렬해 내보낼 수 있다.

![0.5.0의 테이블 화면. dobby.daily_sales의 사흘 치 9행이 보이고 아래에 이 테이블을 만드는 과정이 있다](/blog/images/icebrewer/v050-tables.png)

## Python으로 수집하기

내부 데이터 파이프라인에 Icebrewer를 쓰려니 수집 단계에도 Python 코드가 필요해 보였다. 그래서 추가했다. Python 함수로 변환하는 단계는 0.4에서 먼저 들어갔고, 0.5.0에서는 읽어 오는 일도 `collect` 함수로 만들 수 있다. 함수는 행을 `pyarrow` 테이블로 내고, 어디까지 읽었는지를 `Position`으로 남긴다. 다음 실행은 거기부터 읽는다.

Dobby 가게의 주문 API가 `/orders?after=번호`로 그 번호 다음 주문을 100건씩 돌려준다고 해 보자. `code/orders.py`는 이렇다.

```python
import json
from urllib.request import urlopen

import pyarrow as pa

from icebrewer import Position


def collect(position=None, *, shop: str):
    last = position or 0
    with urlopen(f"{shop}/orders?after={last}") as response:
        rows = json.load(response)
    if not rows:
        return
    last = rows[-1]["order_id"]
    yield pa.Table.from_pylist(rows)
    yield Position(last, label=f"{last}번 주문까지", more=len(rows) == 100)
```

작업 파일 `orders.yaml`에서는 함수와 연결 이름을 적는다.

```yaml
name: Dobby 주문 모으기
collect:
  orders:
    python: code/orders.py
    connections: [shop]
serve:
  dobby.orders: { from: orders, mode: append }
```

API 주소는 작업 파일에 적지 않고 연결에 저장하거나 환경 변수 `ICEBREWER_CONNECTION_SHOP`으로 준다. 코드는 `icebrewer python on`으로 허용해야 실행된다.

```sh
icebrewer python on
icebrewer run orders.yaml
icebrewer position orders.yaml   # 어디까지 읽었는지
```

주문 250건을 준비해 실행하니 함수가 세 번 돌아 250행이 들어갔다. 바로 다시 실행하면 새 데이터가 없다고 하고, 주문을 40건 늘린 뒤에는 40행만 들어갔다. 읽은 위치는 행과 같은 커밋에 저장되므로 둘이 어긋나지 않는다. 더 긴 예시는 [Python으로 수집하기](https://de-dobby.github.io/Icebrewer/ko/docs/collect/)에 있다.

## 예약 실행

시각은 작업 파일 옆의 `icebrewer-schedule.yaml`에 적는다. 편집기의 **예약** 버튼으로 정해도 같은 파일에 저장된다.

```yaml
timezone: Asia/Seoul
jobs:
  orders: { every: 15m }
maintain: { daily: "04:00" }
```

```sh
icebrewer apply orders.yaml   # 작업 등록
icebrewer schedule on         # 이 컴퓨터에서 예약 켜기
```

간격(`every`), 매일, 평일, cron 중에서 고른다. `maintain`은 오래된 스냅샷과 작은 파일을 치우는 테이블 정리다. 켜면 macOS는 launchd, Linux는 crontab에 항목이 생긴다.

![예약 탭. 작업마다 상태, 적재 테이블, 예약, 다음 실행과 켜기 스위치가 한 줄씩 있다](/blog/images/icebrewer/v050-schedule-tab.png)

- 컴퓨터가 꺼져 있거나 잠들면 실행하지 않는다. 다시 켜지면 놓친 시각 중 가장 최근 것만 실행한다.
- 실패가 세 번 연달아 나면 그 작업의 예약은 멈춘다. 연결이 잠깐 끊기는 것처럼 저절로 풀리는 오류는 세지 않는다.
- 전체를 읽어 계속 추가하는 작업처럼 다시 돌면 행이 겹칠 수 있는 작업은 예약에서 빠지고 이유를 알려 준다.

실패는 웹훅으로 받을 수 있다([실행 알림](https://github.com/DE-Dobby/Icebrewer/blob/main/docs/notify.ko.md), 실험 단계).

## 적재 전에 멈추기

사람이 보지 않는 동안 원본이 잘못 와서 테이블을 덮어쓰면 곤란하다. 0.5.0은 테이블을 통째로 바꾸는 작업에서 **들어갈 행이 0행이거나 평소의 10분의 1보다 적으면** 적재하지 않고 보류한다. 성공한 실행이 5번 쌓인 뒤부터 적용된다.

메뉴 파일을 다섯 번 적재한 뒤 3줄짜리 파일을 넣어 봤다. 테이블은 124행 그대로이고, 실행 화면이 어느 단계에서 줄었는지 보여 준다.

![보류한 실행. menu 단계가 124행에서 3행으로 줄었고 dobby.menu 테이블은 124행 그대로다](/blog/images/icebrewer/v050-held.png)

데이터가 맞으면 **이번만 적재**를 누르거나 `icebrewer run menu --accept`를 실행한다. 행을 추가하는 작업은 `hold: true`를 적어야 보류하고, `hold: false`로 끌 수 있다. 직접 정한 검사(`check`)에 걸린 테이블은 전처럼 바뀌지 않으며, 알리기만 하려면 `warn_only: true`를 적는다.

## 로그인과 역할

내 컴퓨터에서 `icebrewer ui`를 실행하면 예전처럼 로그인 없이 열린다. 다른 사람이 접속할 주소를 `--url`로 지정하면 로그인이 켜진다. 첫 관리자 비밀번호는 파일이나 환경 변수로 준다.

```sh
ICEBREWER_ADMIN_PASSWORD_FILE=/etc/icebrewer/first-password \
  icebrewer ui --url https://ice.example.com
```

앞에는 HTTPS 프록시를 둬야 한다. 역할은 뷰어, 편집자, 관리자로 시작하고 직접 만들 수도 있으며, 누가 실행하고 바꿨는지는 기록에 남는다. 회사 계정(OpenID Connect)도 붙일 수 있는데 직접 시험한 건 Keycloak 26뿐이다.

![역할 화면. 뷰어, 편집자, 관리자와 직접 만든 역할이 있고 작업, 테이블, 연결, 기록 권한을 체크한다](/blog/images/icebrewer/v050-sign-in-roles.png)

권한은 작업이나 테이블별로 나뉘지 않는다. 작업을 고칠 수 있으면 서버 계정이 닿는 데이터를 모두 읽고, Python을 쓸 수 있으면 서버에서 무엇이든 할 수 있으니 맡길 수 있는 사람에게만 줘야 한다. 자세한 건 [로그인과 권한](https://de-dobby.github.io/Icebrewer/ko/docs/sign-in/)에 있다.

## Airflow에서 돌리기

예약을 Airflow에 맡길 수도 있다. 등록한 작업으로 Airflow 3의 DAG 파일을 만들어 준다.

```sh
icebrewer schedule runs-on airflow
icebrewer airflow --worker-root /srv/project \
  --executable /srv/venv/bin/icebrewer > icebrewer_dag.py
```

첫 명령은 이 컴퓨터의 예약을 꺼서 작업이 두 번 돌지 않게 한다. 워커에 필요한 것은 [Airflow 문서](https://de-dobby.github.io/Icebrewer/ko/docs/airflow/)에 있다.

## 직접 해 보기

1편처럼 macOS나 Linux에 Python 3.11~3.14와 [uv](https://docs.astral.sh/uv/)가 있으면 된다. 0.1을 설치했다면 `uv tool upgrade icebrewer`로 올린다.

```sh
uv tool install icebrewer
icebrewer init my-pipeline --lang ko
cd my-pipeline
icebrewer run shop_sales.yaml
icebrewer ui --lang ko
```

예제 작업이 테이블 두 개를 만들고, 마지막 명령이 편집기를 연다. 예약은 편집기의 **작업** 메뉴에 있는 **예약** 탭에서 시작하면 된다.

## 아직 안 되는 것

아직 **Alpha**다. 0.x 버전 사이에는 명령, 화면, 동작이 바뀔 수 있다.

- 컴퓨터 한 대에서 돌고, 데이터가 메모리에 들어가야 한다.
- 결과는 Iceberg에만 적재한다.
- 여러 테이블을 한 번에 반영하지 않는다. 수집 단계 하나가 만든 테이블들만 함께 저장한다.
- 예약은 컴퓨터가 켜져 있을 때만 돈다.
- 모두가 한 프로젝트에서 일한다. 작업 공간이나 테이블별 권한은 나눌 수 없다.
- Windows는 지원하지 않는다.

## 링크

- 코드: [GitHub](https://github.com/DE-Dobby/Icebrewer)
- 소개와 문서: [de-dobby.github.io/Icebrewer](https://de-dobby.github.io/Icebrewer/ko/)
- [변경 내역](https://de-dobby.github.io/Icebrewer/ko/changelog/)
