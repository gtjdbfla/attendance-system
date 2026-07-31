# 얼굴인식 출석 체크 시스템

라즈베리파이 + 터치스크린 + Pi 카메라 모듈에서 동작하는 얼굴인식 출석 체크 시스템. FastAPI 백엔드 하나가 얼굴인식 API, 키오스크 UI, 실시간 대시보드를 모두 서빙한다.

## 구성

- `app/main.py` — FastAPI 라우트 (등록/출석체크/조회) + WebSocket 실시간 브로드캐스트
- `app/face_engine.py` — OpenCV YuNet(얼굴 검출) + SFace(얼굴 임베딩/비교)
- `app/camera.py` — 카메라 백엔드 추상화: `picamera2`(Pi 실기기) / `opencv`(USB 웹캠) / `mock`(로컬 개발)
- `app/db.py` — SQLite (SQLAlchemy): `people`, `attendance` 테이블
- `static/kiosk.*` — 터치스크린용 출석/등록 화면
- `static/dashboard.*` — 실시간 출석 현황 대시보드 (WebSocket)

## 사용 흐름

1. 키오스크의 "신규 등록"에서 이름 입력 + 얼굴 3장 촬영 → 임베딩 평균을 저장
2. "출석" 버튼 → 촬영 1장 → 등록된 얼굴들과 비교 → 임계값 이상이면 당일 출석 기록 (중복 방지)
3. `/dashboard`에서 실시간으로 출석자 목록 확인 (WebSocket, 같은 네트워크의 다른 기기에서도 접속 가능)

## 로컬 개발 (카메라 없이)

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
$env:CAMERA_BACKEND="mock"
$env:MOCK_IMAGE_PATH="path\to\face.jpg"
.venv\Scripts\python -m uvicorn app.main:app --reload
```

## 라즈베리파이 배포

```bash
docker compose up -d --build
```

Pi 전용 설정(카메라 확인, 키오스크 자동실행, 인식 임계값 튜닝)은 [docs/PI_SETUP.md](docs/PI_SETUP.md) 참고.

## 알려진 제약

- 소규모(수십 명), Pi 1대 기준으로 설계됨 (SQLite, 단일 프로세스)
- 얼굴 인식 정확도는 실제 조명/카메라 환경에서 `MATCH_THRESHOLD` 튜닝이 필요할 수 있음
- 네트워크 접근 제어(인증)는 포함되어 있지 않음 — 같은 LAN 내 신뢰할 수 있는 환경을 전제로 함
