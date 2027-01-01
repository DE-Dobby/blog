---
title: "iSCSI 정리: 다른 서버의 디스크를 로컬 디스크처럼 쓰기"
pubDatetime: 2027-01-01T09:00:00+09:00
description: "iSCSI가 무엇인지, NFS와 뭐가 다른지, 디스크를 연결하는 순서와 쓸 때 신경 쓸 점을 입문자 눈높이로 짧게 정리했다."
tags: [iscsi, storage, linux]
topic: "오케스트레이션·운영"
---

저장소 서버를 따로 두고 그 디스크를 애플리케이션 서버(AP 서버)에 연결하는 방법으로 iSCSI가 있다. 한번 써볼까 하고 기본만 간단히 정리해본다.

## 1. iSCSI가 뭘까

iSCSI는 다른 서버에 있는 디스크를 네트워크로 연결해서 로컬 디스크처럼 쓰는 방법이다.
디스크에 보내는 명령(SCSI)을 TCP/IP 네트워크로 주고받는다.

![iSCSI 연결 구조 다이어그램: 왼쪽의 AP 서버(initiator)가 네트워크를 거쳐 오른쪽 저장소 서버(target)에 iSCSI로 연결된다. 저장소 서버의 LUN이 AP 서버에서는 /dev/sdb 디스크로 보인다](./images/iscsi-basics/overview.svg)

연결하면 AP 서버에 `/dev/sdb` 같은 디스크가 하나 더 생긴다. 그다음은 로컬 디스크와 똑같이 파일시스템을 만들고 마운트한다.
AP 서버 입장에서는 로컬 디스크를 쓰는 것과 같아서, 한 번 구성해두면 편하게 쓸 수 있을 것 같다.
이 디스크 위에 데이터베이스나 오브젝트 스토리지를 올려 쓸 수도 있다.

## 2. 용어 네 개

| 용어      | 뜻                                                                         |
| --------- | -------------------------------------------------------------------------- |
| target    | 디스크를 내주는 쪽. 저장소 서버                                            |
| initiator | 디스크를 가져다 쓰는 쪽. AP 서버                                           |
| LUN       | target이 내주는 디스크에 붙는 번호. 보통 그 디스크를 가리키는 말로도 쓴다  |
| IQN       | target과 initiator를 구분하는 이름. 예: `iqn.2006-04.com.example:storage1` |

## 3. NFS와 뭐가 다를까

NFS도 다른 서버의 저장 공간을 네트워크로 쓰는 방법이다. 차이는 **무엇을 내주느냐**다.

| 구분            | iSCSI                           | NFS                     |
| --------------- | ------------------------------- | ----------------------- |
| 내주는 것       | 디스크                          | 디렉터리                |
| 파일시스템 관리 | 디스크를 붙인 서버              | 저장소 서버             |
| 어울리는 곳     | 서버 한 대가 전용으로 쓸 디스크 | 여러 서버가 공유할 파일 |

## 4. 연결되는 순서

아직 직접 돌려본 것은 아니고, 공식 문서를 보고 흐름만 정리했다. 명령은 단계마다 대표적인 것만 적었다.

**1) 디스크 내주기 (저장소 서버)**

`targetcli`에서 내줄 디스크를 등록하고 target을 만든다. 그다음 디스크를 target에 LUN으로 붙이고, 접속을 허용할 서버의 IQN을 등록한다.

```text
/backstores/block create name=disk1 dev=/dev/vdb
/iscsi create iqn.2006-04.com.example:storage1
```

**2) 찾기 (AP 서버)**

저장소 서버가 어떤 target을 내주는지 물어본다. 이 과정을 discovery라고 한다.

```bash
sudo iscsiadm -m discovery -t st -p 192.0.2.10
```

**3) 로그인 (AP 서버)**

찾은 target에 로그인하면 디스크가 생긴다. `lsblk`로 확인한다.

```bash
sudo iscsiadm -m node -T iqn.2006-04.com.example:storage1 -p 192.0.2.10 --login
lsblk
```

**4) 마운트 (AP 서버)**

새 디스크가 `/dev/sdb`라면 파일시스템을 만들고 마운트한다. `mkfs`는 디스크 내용을 지우니 처음 한 번만, 디스크 이름을 확인하고 실행한다.

```bash
sudo mkfs.xfs /dev/sdb
sudo mkdir -p /data
sudo mount /dev/sdb /data
```

## 5. 쓸 때 신경 쓸 점

로컬 디스크처럼 보여도 실제로는 네트워크 너머에 있는 디스크다. 그래서 로컬 디스크를 쓸 때는 없던 신경 쓸 점이 생긴다.

- **LUN 하나는 서버 한 대만 쓴다.** ext4나 XFS 같은 일반 파일시스템은 서버 한 대만 쓴다고 생각하고 동작한다. 두 대가 동시에 마운트하면 데이터가 깨질 수 있다.
- **저장소 서버가 멈추면 같이 멈춘다.** iSCSI는 디스크를 전달할 뿐 복제해주지 않는다. 백업도 따로 준비해야 한다.
- **재부팅 후에도 붙는지 확인한다.** 자동 로그인을 켜고, `/etc/fstab`에는 네트워크가 준비된 다음에 마운트하라는 뜻의 `_netdev` 옵션을 넣는다.
- **속도는 네트워크에 좌우된다.** 저장소 서버의 디스크가 빨라도 네트워크 속도보다 빠르게 읽고 쓸 수는 없다.
- **전용 네트워크를 쓴다.** iSCSI는 기본적으로 데이터를 암호화하지 않으니 다른 통신과 나눈다. 그러면 대역폭을 나눠 쓰지 않아도 된다.

## 참조

- [RHEL 9 - Configuring an iSCSI target](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_storage_devices/configuring-an-iscsi-target_managing-storage-devices)
- [RHEL 9 - Configuring an iSCSI initiator](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_storage_devices/configuring-an-iscsi-initiator_managing-storage-devices)
- [RHEL 9 - Managing file systems](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html-single/managing_file_systems/index)
- [systemd.mount(5)](https://man7.org/linux/man-pages/man5/systemd.mount.5.html)
- [RFC 7143 - iSCSI Protocol](https://www.rfc-editor.org/rfc/rfc7143.html)
