---
title: "Apache Airflow 개요와 설치"
pubDatetime: 2022-09-18T13:42:22+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "Airflow가 무엇이고 어떤 구조로 동작하는지, 그리고 venv에 직접 설치해 첫 DAG를 돌려보기까지 정리했다. (2022년, Airflow 2.3 기준)"
tags: [airflow, workflow]
topic: "오케스트레이션·운영"
---

> 2022년에 Airflow 2.3 기준으로 정리한 글입니다. 설치 명령과 DAG 문법은 최신 버전과 다를 수 있습니다.

## Apache Airflow란?

현 회사에서는 데이터 ETL을 자사 솔루션을 통해 하기에 다른 곳에서는 어떤 방식으로 하는지 궁금해서 조사를 해봤다.
그 와중에 Apache Airflow / Apache NiFi를 많이 듣게 됐고, Airflow에 대해서 조사를 해봤다.

Airflow는 프로그래밍 방식으로 워크플로우를 작성, 스케줄링 및 모니터링하는 오픈 소스 플랫폼이고 에어비앤비에서 만들어졌다.

Airflow 특징으로는

- **Dynamic**: 에어플로우 파이프라인(동작순서, 방식)을 파이썬 코드를 이용하여 구성하기 때문에 동적인 구성이 가능
- **Extensible**: python을 이용하여 Operator, executor를 사용자의 환경에 맞게 확장하여 구성하는 것이 가능함
- **Elegant**: 에어플로우 파이프라인은 간결하고 명시적이며, 진자 템플릿(jinja template)을 이용하여 파라미터화된 데이터를 전달하고 자동으로 파이프라인을 생성하는 것이 가능
- **Scalable**: 분산구조와 메시지큐를 이용하여 많은 수의 워커 간의 협업을 지원하고, 스케일 아웃이 가능함

## Airflow 아키텍처

![Airflow 아키텍처](./images/airflow/airflow-architecture.png)

- **Scheduler**: 실행 주기가 되면 작업 생성. 의존 작업이 모두 성공되면 Broker에게 넘김
- **Worker**: Broker에 들어온 작업을 가져와 실제로 실행
- **Broker**: 실행 가능한 작업들이 들어가는 공간
- **Meta DB**: DAG, Task 등이 정의되어 있음. DAG run, Task Instance 관리

## 설치

### 1. venv 생성 및 가상환경 활성화

```bash
python3 -m venv ~/airflow_workspace/airflow_env
source ~/airflow_workspace/airflow_env/bin/activate
```

### 2. Airflow 홈 디렉토리 설정

```bash
export AIRFLOW_HOME=~/airflow_workspace/airflow
```

### 3. Airflow 설치

```bash
pip install "apache-airflow[celery]==2.3.0" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.3.0/constraints-3.7.txt"
```

### 4. DB 초기화 및 계정 생성

```bash
airflow db init
airflow users create --username admin --firstname <이름> --lastname <성> --role Admin --email <이메일> --password <비밀번호>
```

### 5. Airflow Web/Scheduler 기동

```bash
airflow webserver -p 8083
airflow scheduler
```

### 6. DAG 폴더 생성 및 테스트 DAG 작성

```bash
mkdir ~/airflow_workspace/airflow/dags
cd ~/airflow_workspace/airflow/dags
vi test_dag.py
```

```python
from airflow import DAG
from airflow.operators.bash_operator import BashOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'airflow',
    'depends_on_past': False,
    'start_date': datetime(2023, 2, 7),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'test_dag',
    default_args=default_args,
    description='My first Apache Airflow DAG',
    schedule_interval=timedelta(hours=1),
)

task_1 = BashOperator(
    task_id='print_hello',
    bash_command='echo "Hello, World!"',
    dag=dag,
)

task_2 = BashOperator(
    task_id='sleep',
    bash_command='sleep 5',
    dag=dag,
)

task_1 >> task_2
```

---

> 이 글은 velog에 따로 올렸던 「Apache Airflow 설치」, 「Apache Airflow」(2022-09-18)를 합쳐 다듬은 글입니다.
