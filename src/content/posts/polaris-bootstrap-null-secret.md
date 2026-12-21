---
title: "오픈소스 기여기 4: Apache Polaris bootstrap이 루트 비밀값을 null로 출력하던 버그"
series: "오픈소스 기여기"
seriesOrder: 4
pubDatetime: 2026-12-21T00:00:00+09:00
description: "PostgreSQL을 붙인 Apache Polaris에서 bootstrap으로 자동 생성한 루트 비밀값이 null로 나왔다. 비밀값을 저장소에서 다시 읽던 코드를 고쳐 Polaris에 처음으로 PR이 병합되기까지의 기록."
tags: [polaris, iceberg, postgresql, java, opensource, contribution]
topic: "레이크하우스·테이블 포맷"
ogImage: "./images/polaris-bootstrap-null-secret/pr-merged.png"
---

> apache/polaris [#6362](https://github.com/apache/polaris/pull/6362) (이슈 [#6361](https://github.com/apache/polaris/issues/6361)), 2026-12-21 병합

![apache/polaris PR #6362가 main에 병합된 화면](./images/polaris-bootstrap-null-secret/pr-merged.png)

## 어떻게 발견했나

운영과 같은 구성을 로컬에 띄워 놓고 Apache Polaris의 기능을 하나씩 시험하고 있었다. Iceberg 카탈로그로 Polaris를 쓰고 메타데이터는 PostgreSQL에 저장하는 구성이다.

Polaris에서 카탈로그와 사용자 등을 관리하는 단위를 realm이라고 한다. 관리 도구의 `bootstrap` 명령으로 realm을 초기화하면 루트 계정도 같이 만들어진다. 여기에 `-p`(`--print-credentials`)를 붙이면 로그인할 때 쓸 클라이언트 ID와 비밀값을 출력해 준다.

초기화는 성공했는데 비밀값 자리에 `null`이 찍혔다.

## 문제: 자동 생성한 비밀값을 알 수 없다

realm을 두 개 만들어 봤다. `DobbyA`는 ID와 비밀값을 자동으로 만들게 두고, `DobbyB`는 `-c`로 직접 지정했다.

```bash
polaris-admin-tool bootstrap -r DobbyA -r DobbyB -c DobbyB,dobby,s3cr3t -p
```

```text
realm: DobbyA root principal credentials: fab7f49e3a30cd9d:null
realm: DobbyB root principal credentials: dobby:null
```

둘 다 `null`이다. 그래도 `DobbyB`는 내가 넣은 값을 아니까 로그인할 수 있다. 문제는 **자동으로 만든 비밀값을 이때 한 번밖에 볼 수 없다는 것**이다. `DobbyA`는 로그인을 할 수가 없다. 다시 `bootstrap`을 실행해도 이미 초기화한 realm이라고 나온다.

Polaris 1.8.0, 1.9.1, 당시 main에서 모두 재현됐다. NoSQL 저장소에서도 마찬가지였다.

## 원인: 저장소에는 해시만 남는다

루트 계정을 만드는 `AuthBootstrapUtil.createPolarisPrincipalForRealm`을 따라가 봤다. `createPrincipal`로 계정을 만들고 권한을 부여한 다음, 마지막에 비밀값을 다시 읽어서 돌려주고 있었다.

```java
return metaStoreManager.loadPrincipalSecrets(ctx, rootPrincipal.getClientId());
```

그런데 JDBC 저장소는 비밀값의 해시만 `main_secret_hash`에 저장한다. 로그인할 때는 입력받은 값이 맞는지 검증할 수 있지만, 저장소에서 다시 읽어 올 원문은 없다. 그래서 방금 만든 계정인데도 `mainSecret`이 `null`이었다.

## 수정: 계정을 만들 때 받은 값을 그대로 쓴다

`createPrincipal`이 돌려준 결과(`principalResult`)에는 비밀값 원문이 아직 들어 있었다. 위의 한 줄을 이렇게 바꿨다.

```java
return new PrincipalSecretsResult(principalResult.getPrincipalSecrets());
```

저장소에는 그대로 해시만 남는다. 이제 `-p`를 주면 `DobbyA`에는 자동 생성한 비밀값이, `DobbyB`에는 `dobby:s3cr3t`가 찍힌다.

## 테스트

기존에도 `-p`로 출력한 내용을 확인하는 테스트가 두 개 있었다. 그런데 직접 지정한 경우에는 `dobby:`에 해당하는 부분까지만 확인했다. `dobby:null`도 통과한다. 자동 생성한 경우에는 `root principal credentials: `까지만 확인해서 ID와 비밀값이 둘 다 없어도 통과했다.

`BootstrapCommandTestBase`에서 두 테스트가 비밀값까지 확인하도록 고쳤다.

- 직접 지정한 경우에는 `-c`로 넘긴 ID와 비밀값이 그대로 나오는지 확인한다.
- 자동 생성한 경우에는 콜론 양쪽에 16진수 문자열이 하나씩 나오는지 확인한다.

테스트를 먼저 바꿔 실패하는 걸 확인했다. 반환값을 고친 뒤에는 bootstrap 관련 테스트 30개가 모두 통과했다.

## 리뷰와 병합

12월 7일에 이슈를 올리고 곧바로 PR을 열었다. 수정에는 Claude Code의 도움을 받았고, 변경 내용을 직접 검토했다고 PR에 적었다.

12월 9일(UTC)에 메인테이너 adutra가 승인했다. 이후 열흘 넘게 지나 12월 21일에 병합하려면 더 필요한 게 있는지 댓글로 물어봤다. 그날 adutra가 병합했다. 이슈를 올린 지 딱 2주 만이다.

**Apache Polaris에 처음으로 내 PR이 병합됐다.**

---

- 이슈: [apache/polaris#6361](https://github.com/apache/polaris/issues/6361)
- PR: [apache/polaris#6362](https://github.com/apache/polaris/pull/6362)
