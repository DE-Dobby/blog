---
title: "Prometheus·Grafana·Loki로 메트릭과 로그 모니터링 구성하기"
pubDatetime: 2022-09-18T13:59:51+09:00
modDatetime: 2026-12-08T00:00:00+09:00
description: "DB·Kafka·서버 메트릭은 Prometheus와 Exporter로 모으고, 로그는 Promtail·Loki로 모아 Grafana 한 곳에서 보는 구성을 직접 설치하며 정리했다."
tags: [prometheus, grafana, loki, monitoring]
topic: "오케스트레이션·운영"
series: "모니터링 스택"
seriesOrder: 1
---

> 2022년에 정리한 글입니다. 글에 나오는 버전(Prometheus 2.24, Grafana 7.3, Loki 2.1)은 지금 기준으로 오래됐습니다.

자사 실시간 솔루션 개발 전에 데이터베이스와 카프카 메트릭을 수집하고, 서버 현황과 솔루션 로그를 웹에서 실시간으로 볼 수 있어야 하는 요건이 생겼다. 그래서 메트릭은 Prometheus, 로그는 Promtail·Loki로 모으고 Grafana에서 함께 시각화하는 구성을 직접 설치하며 공부한 내용을 옮겨본다.

## 1. Prometheus

프로메테우스는 메트릭 기반의 오픈소스 모니터링 시스템이다.

**기능 및 구성**

- 메트릭 이름과 키/값 쌍(label)으로 식별되는 시계열 데이터를 가진 다차원 데이터 모델
- 이러한 차원을 활용하는 유연한 쿼리 언어인 PromQL. 이를 통해 성능 분석이 가능
- 다양한 그래프 및 대시보드 지원(예. 그라파나)
- Alertmanager를 통한 알림 발생

**특징**

- HTTP Pull 기반으로 모든 데이터를 가져옴
- 다차원 데이터 모델 가능
- 분산 스토리지에 대해서 어떠한 의존성도 없음

### 아키텍처

- **Service Discovery**: 모니터링 대상을 발견. 프로메테우스는 기본적으로 모니터링 대상 목록을 유지한다.
- **Pushgateway**: 쉽게 말해 Proxy Forwarding을 해서, 접근할 수 없는 곳에 데이터가 존재하는 경우에 사용할 수 있는 대안. Application이 pushgateway에 메트릭을 push한 후, prometheus server가 pushgateway에 접근해 metric을 pull 해 오는 방식으로 동작
- **Jobs/Exporter**: 프로메테우스가 메트릭을 가져갈 수 있도록 특정 서비스의 metric을 노출하는 Agent. 서버 상태를 나타내는 Node exporter, SQL Exporter 등 다양한 커스텀 exporter가 개발되어 사용되고 있음
- **Dashboard**: 내장되어 있는 프로메테우스 Web UI보다는 Grafana를 사용
- **Alertmanager**: PromQL로 정의한 규칙에 맞는 알림을 이메일, 페이저듀티, 기타 애플리케이션으로 전송

### 장단점

**장점**

- Pull 구조를 채택함으로써, 모든 메트릭 정보를 중앙 서버로 보내지 않아도 됨. 서버 부하에 대해 컨트롤 가능
- Kubernetes 환경에서 많이 쓰이고, Grafana와 연동이 쉬움
- 시계열 데이터 저장소로 구성되어 있어, 많은 양의 정보를 빠르게 검색 가능

**단점**

- 싱글 호스트 아키텍처이기 때문에 저장용량이 부족하면 디스크를 늘리는 것밖에 방법이 없음
- 프로메테우스 서버가 다운되거나 설정 변경 등을 위해 재시작을 할 경우 그간의 metric이 유실됨. 장기간 데이터 보관 및 고가용성 문제
- 이 단점을 보완하기 위해서 타노스(Thanos)라는 시스템이 등장

참조: https://bcho.tistory.com/1375

## 2. Exporter로 메트릭 수집

프로메테우스 익스포터를 통해 메트릭 수집을 진행했다.

### MySQL Exporter

```bash
# 다운로드 및 압축 해제
wget https://github.com/prometheus/mysqld_exporter/releases/download/v0.12.1/mysqld_exporter-0.12.1.linux-amd64.tar.gz
tar zxf mysqld_exporter-0.12.1.linux-amd64.tar.gz
```

환경설정(mysqld_exporter.cnf)

```ini
[client]
user=<exporter 계정>
password=<비밀번호>
```

구동

```bash
./mysqld_exporter --config.my-cnf ./mysqld_exporter.cnf \
  --collect.global_status --collect.info_schema.innodb_metrics \
  --collect.auto_increment.columns --collect.info_schema.processlist \
  --collect.binlog_size --collect.info_schema.tablestats \
  --collect.global_variables --collect.info_schema.query_response_time \
  --collect.info_schema.userstats --collect.info_schema.tables \
  --collect.perf_schema.tablelocks --collect.perf_schema.file_events \
  --collect.perf_schema.eventswaits --collect.perf_schema.indexiowaits \
  --collect.perf_schema.tableiowaits --collect.slave_status \
  --web.listen-address=<db-host>:9104
```

수집 메트릭 정리 참조: https://github.com/prometheus/mysqld_exporter

### Kafka Exporter

```bash
wget https://github.com/danielqsj/kafka_exporter/releases/download/v1.2.0/kafka_exporter-1.2.0.linux-amd64.tar.gz
tar zxf kafka_exporter-1.2.0.linux-amd64.tar.gz

./kafka_exporter --kafka.server=kafka-01:9092 --kafka.server=kafka-02:9092 --kafka.server=kafka-03:9092 --web.listen-address=:9309
```

## 3. Prometheus 설치와 설정

```bash
wget https://github.com/prometheus/prometheus/releases/download/v2.24.1/prometheus-2.24.1.linux-amd64.tar.gz
tar zxf prometheus-2.24.1.linux-amd64.tar.gz
```

환경설정(prometheus.yml)

```yaml
global:
  scrape_interval: 15s # 메트릭 수집 주기. 기본 1분
  evaluation_interval: 15s # 규칙 평가 주기. 기본 1분

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          # - alertmanager:9093

rule_files:
  # - "first_rules.yml"

# 수집할 메트릭 설정
scrape_configs:
  - job_name: "servermetrics"
    static_configs:
      - targets: ["<server-1>:9100", "<server-2>:9100"]
  - job_name: "mariadb"
    static_configs:
      - targets: ["<db-host>:9104"]
  - job_name: "kafka"
    static_configs:
      - targets: ["<exporter-host>:9309"]
```

구동

```bash
./prometheus --web.listen-address=:19090 --config.file=./prometheus.yml
```

## 4. Grafana 설치

설치는 간단했다.

```bash
wget https://dl.grafana.com/oss/release/grafana-7.3.7.linux-amd64.tar.gz
tar zxf grafana-7.3.7.linux-amd64.tar.gz

# Grafana bin 디렉토리에서 실행
./grafana-server start
```

## 5. Promtail·Loki로 로그 수집

Grafana 설치 후 자사 솔루션 로그를 웹에서 실시간으로 테일링하는 기능을 만들어 보려고 Promtail과 Loki를 설치해 보았다.

### Logging 아키텍처

![Promtail·Loki 로깅 아키텍처](./images/monitoring/loki-architecture-1.png)

![Promtail·Loki 로깅 흐름](./images/monitoring/loki-architecture-2.png)

아키텍처에서 보다시피 로그를 Promtail이 수집하고 Loki로 라벨링하여 데이터를 전달하면 Grafana가 해당 데이터를 시각화한다고 보면 된다.

### Promtail 설치

```bash
wget https://github.com/grafana/loki/releases/download/v2.1.0/promtail-linux-amd64.zip
unzip promtail-linux-amd64.zip
```

### Promtail 설정(config.yaml)

```yaml
server:
  http_listen_port: 9080
  grpc_listen_port: 0

positions:
  filename: /tmp/positions.yaml

# Loki URL
clients:
  - url: http://localhost:3100/loki/api/v1/push

# 실시간 로깅할 로그 경로 설정
scrape_configs:
  - job_name: manager
    static_configs:
      - targets:
          - localhost
        labels:
          job: managerLogs
          __path__: /work/logs/modules/manager/manager.log
  - job_name: web
    static_configs:
      - targets:
          - localhost
        labels:
          job: webLogs
          __path__: /work/logs/modules/web/web.log
```

### Promtail 구동

```bash
./promtail-linux-amd64 -config.file=config.yaml
```

---

> 이 글은 velog에 따로 올렸던 「Apache Grafana」, 「Promtail, Loki」, 「Apache Prometheus」(2022-09-18)를 합쳐 다듬은 글입니다.
