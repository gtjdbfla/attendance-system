# 라즈베리파이 설정 가이드

이 문서는 라즈베리파이 본체에서 직접 해야 하는 수동 절차만 정리합니다. 파일 작성/코드는 이미 준비되어 있고, 아래는 실제 하드웨어에 적용하는 단계입니다.

## 0. 전제 조건

- Raspberry Pi OS Bookworm (64-bit), Pi 카메라 모듈이 CSI 포트에 연결되어 있고 공식 터치스크린이 연결되어 있음
- Docker + Docker Compose plugin 설치 완료 (`docker --version`, `docker compose version`으로 확인)

## 1. 카메라 인식 확인 (컨테이너 없이, 호스트에서 먼저)

```bash
rpicam-hello --list-cameras
```

카메라가 목록에 나오지 않으면 `raspi-config` → Interface Options → Camera 활성화 여부, 리본 케이블 연결 상태를 먼저 확인하세요. 이 단계가 실패하면 Docker 안에서도 절대 동작하지 않습니다.

## 2. 프로젝트 업로드

로컬(Windows)에서 `attendance-system/` 폴더 전체를 Pi로 복사합니다 (scp, rsync, git 등 원하는 방식). 예:

```bash
scp -r attendance-system willtek@<PI_IP>:/home/willtek/attendance-system
```

## 3. 빌드 및 실행

```bash
cd /home/willtek/attendance-system
docker compose up -d --build
```

첫 빌드 시 Raspberry Pi 공식 apt 저장소에서 `python3-picamera2` 등을 설치합니다 (인터넷 필요). 얼굴인식 모델 파일(`models/*.onnx`)은 빌드 시 다운로드하지 않고 저장소에 포함된 파일을 그대로 이미지에 복사합니다 — 일부 네트워크에서 `github.com` 접속이 막혀 있어 빌드 중 다운로드가 실패하는 것을 피하기 위함입니다. 완료 후:

```bash
docker compose logs -f
```

로 정상 기동(`Uvicorn running on http://0.0.0.0:8000`)을 확인하세요.

## 4. 동작 확인

- 키오스크: Pi 자체 브라우저에서 `http://localhost:8000/kiosk`
- 대시보드: 같은 네트워크의 다른 기기에서 `http://<PI_IP>:8000/dashboard`

카메라 접근에 실패하면 (예: `picamera2` import 에러) `docker compose logs`로 에러 메시지를 확인해서 알려주시면 원인을 같이 찾아보겠습니다.

### 로그 파일

`docker compose logs`는 컨테이너를 재생성(재빌드)하면 이전 로그가 사라집니다. 그래서 앱 로그를 컨테이너 밖(호스트)에도 파일로 남기도록 해뒀습니다:

```
attendance-system/data/app.log
```

`data/`는 볼륨 마운트된 폴더라 재빌드해도 로그가 그대로 남습니다. 최대 2MB × 4개 파일(`app.log`, `app.log.1` ~ `app.log.3`)까지 순환 보관됩니다. 문제가 생기면 이 파일을 확인해달라고 요청하시면 됩니다.

## 5. 터치스크린 키오스크 자동 실행

Pi 데스크톱이 부팅 시 Chromium을 전체화면 키오스크 모드로 자동 실행하도록 설정합니다. Wayfire(Bookworm 기본 데스크톱) 기준:

`~/.config/wayfire.ini` 에 아래 섹션 추가 (없으면 새로 생성):

```ini
[autostart]
attendance_kiosk = chromium-browser --kiosk --noerrdialogs --disable-infobars --incognito http://localhost:8000/kiosk
```

LXDE(구 버전 Raspberry Pi OS)라면 대신 `~/.config/lxsession/LXDE-pi/autostart`에 다음을 추가합니다:

```
@chromium-browser --kiosk --noerrdialogs --disable-infobars --incognito http://localhost:8000/kiosk
```

적용 후 재부팅하면 터치스크린에 키오스크 화면이 바로 뜹니다.

## 6. 화면 끄기 버튼

키오스크 메인 화면 우측 상단의 🌙 버튼으로 화면만 끌 수 있습니다 (Pi와 앱은 계속 실행됨). 화면을 아무 곳이나 터치하면 다시 켜집니다.

디스플레이 종류에 따라 두 가지 방식 중 하나를 자동으로 씁니다:

- **DSI 터치스크린**(공식 7인치 등): `/sys/class/backlight/*/bl_power`를 자동으로 찾아서 씀
- **HDMI 모니터**: 백라이트 장치가 없으므로 `wlr-randr`로 HDMI 출력 자체를 껐다 켬 (`docker-compose.yml`에 `wlr-randr`가 host의 Wayland 소켓(`/run/user/1000`)에 접근할 수 있도록 볼륨/환경변수가 이미 설정되어 있음)

기본값은 `/run/user/1000`, `wayland-0`, `HDMI-A-1`로 되어있는데, 이건 현재 연결된 사용자 계정/디스플레이 기준입니다. 사용자 계정이나 디스플레이 구성이 다르면 `docker-compose.yml`의 `environment`에서 아래 값을 직접 지정해주세요:

```yaml
environment:
  - BACKLIGHT_PATH=/sys/class/backlight/실제경로/bl_power   # DSI 패널인 경우
  - SCREEN_OUTPUT=실제출력이름                                # wlr-randr 출력, `wlr-randr`로 확인 가능
  - WAYLAND_DISPLAY=wayland-0
  - XDG_RUNTIME_DIR=/run/user/1000
volumes:
  - /run/user/실제UID:/run/user/실제UID
```

버튼을 눌렀는데 화면이 안 꺼지면 `data/app.log`에 원인이 남으니 확인해서 알려주세요.

## 7. 인식 임계값 튜닝

`docker-compose.yml`의 `MATCH_THRESHOLD` (기본 0.375 — SFace 권장값 0.363에서, 대규모 검증 테스트 결과를 토대로 상향 조정됨)를 실제 조명/카메라 환경에서 오탐/미탐 빈도를 보며 추가로 조정하세요. 값을 높이면 더 엄격해지고(오탐↓, 미탐↑), 낮추면 반대입니다. 값 변경 후에는 `docker compose up -d`로 재시작해야 반영됩니다.
