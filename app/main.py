import asyncio
import datetime as dt
import glob
import json
import logging
import os
import subprocess
import time
from contextlib import asynccontextmanager

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func

from app.camera import camera_lock, get_camera
from app.db import Attendance, Person, embedding_to_bytes, get_session, init_db
from app.face_engine import MATCH_THRESHOLD, get_engine
from app.logging_config import setup_logging
from app.schemas import AttendanceCheckResult, AttendanceOut, EnrollRequest, PersonOut

setup_logging()
logger = logging.getLogger("attendance")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("startup complete")
    yield


app = FastAPI(title="출석 체크 시스템", lifespan=lifespan)


class ConnectionManager:
    def __init__(self) -> None:
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, payload: dict) -> None:
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(json.dumps(payload, default=str))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


def _format_duration(start: dt.datetime, end: dt.datetime) -> str:
    total_minutes = int((end - start).total_seconds() // 60)
    hours, minutes = divmod(max(total_minutes, 0), 60)
    return f"{hours}시간 {minutes}분"


def _capture_frame_and_embedding() -> tuple[np.ndarray, np.ndarray]:
    engine = get_engine()
    camera = get_camera()
    with camera_lock:
        frame = camera.capture()
    embedding = engine.embed_from_frame(frame)
    if embedding is None:
        raise HTTPException(status_code=422, detail="얼굴을 찾을 수 없습니다. 카메라를 정면으로 봐주세요.")
    return frame, embedding


def _capture_embedding() -> np.ndarray:
    _, embedding = _capture_frame_and_embedding()
    return embedding


async def _mjpeg_frames(request: Request):
    camera = await asyncio.to_thread(get_camera)
    try:
        while True:
            if await request.is_disconnected():
                break

            def _grab():
                with camera_lock:
                    return camera.capture()

            frame = await asyncio.to_thread(_grab)
            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
            if ok:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n"
            await asyncio.sleep(0.1)
    except asyncio.CancelledError:
        pass


@app.get("/api/camera/stream")
async def camera_stream(request: Request) -> StreamingResponse:
    return StreamingResponse(_mjpeg_frames(request), media_type="multipart/x-mixed-replace; boundary=frame")


def _backlight_power_path() -> str | None:
    """DSI touchscreens (e.g. the official Pi 7" panel) expose a backlight
    sysfs entry. Preferred when present since it needs no other setup."""
    configured = os.environ.get("BACKLIGHT_PATH")
    if configured:
        return configured
    matches = glob.glob("/sys/class/backlight/*/bl_power")
    return matches[0] if matches else None


def _detect_wlr_output() -> str | None:
    """HDMI-connected displays have no backlight sysfs entry; fall back to
    toggling the Wayland output itself via wlr-randr."""
    configured = os.environ.get("SCREEN_OUTPUT")
    if configured:
        return configured
    try:
        result = subprocess.run(["wlr-randr"], capture_output=True, text=True, timeout=5)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    for line in result.stdout.splitlines():
        if line and not line[0].isspace():
            return line.split()[0]
    return None


def _set_screen_power(power_off: bool) -> None:
    backlight_path = _backlight_power_path()
    if backlight_path is not None:
        try:
            with open(backlight_path, "w") as f:
                f.write("1" if power_off else "0")
        except OSError:
            logger.exception("failed to write backlight power (path=%s, off=%s)", backlight_path, power_off)
            raise HTTPException(status_code=500, detail="화면 전원 제어에 실패했습니다.")
        logger.info("screen backlight %s (path=%s)", "off" if power_off else "on", backlight_path)
        return

    output_name = _detect_wlr_output()
    if output_name is None:
        raise HTTPException(status_code=500, detail="화면 제어 방법을 찾을 수 없습니다 (백라이트/wlr-randr 모두 사용 불가).")

    try:
        result = subprocess.run(
            ["wlr-randr", "--output", output_name, "--off" if power_off else "--on"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        logger.exception("wlr-randr execution failed (output=%s, off=%s)", output_name, power_off)
        raise HTTPException(status_code=500, detail="화면 전원 제어 명령 실행에 실패했습니다.")
    if result.returncode != 0:
        logger.error("wlr-randr failed (output=%s, off=%s): %s", output_name, power_off, result.stderr.strip())
        raise HTTPException(status_code=500, detail="화면 전원 제어에 실패했습니다 (wlr-randr).")
    logger.info("HDMI output %s via wlr-randr (output=%s)", "off" if power_off else "on", output_name)


@app.post("/api/system/screen-off")
def screen_off() -> dict:
    _set_screen_power(power_off=True)
    return {"status": "off"}


@app.post("/api/system/screen-on")
def screen_on() -> dict:
    _set_screen_power(power_off=False)
    return {"status": "on"}


@app.post("/api/people", response_model=PersonOut)
def enroll_person(req: EnrollRequest) -> Person:
    if not req.name.strip():
        raise HTTPException(status_code=400, detail="이름을 입력해주세요.")

    shots = max(1, min(req.shots, 5))
    embeddings: list[np.ndarray] = []
    photo_bytes: bytes | None = None
    for i in range(shots):
        frame, embedding = _capture_frame_and_embedding()
        embeddings.append(embedding)
        if photo_bytes is None:
            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if ok:
                photo_bytes = buf.tobytes()
        if i < shots - 1:
            time.sleep(0.4)

    avg_embedding = np.mean(embeddings, axis=0).astype(np.float32)

    session = get_session()
    try:
        engine = get_engine()
        existing_people = session.query(Person).all()
        if existing_people:
            candidates = [(p.id, p.name, p.embedding_array()) for p in existing_people]
            match = engine.best_match(avg_embedding, candidates)
            if match is not None and match[2] >= MATCH_THRESHOLD:
                logger.warning(
                    "enroll rejected: face already matches person id=%s name=%s score=%.4f",
                    match[0], match[1], match[2],
                )
                raise HTTPException(
                    status_code=409,
                    detail=f"이미 등록된 얼굴입니다 ('{match[1]}' 님으로 등록되어 있습니다).",
                )

        person = Person(name=req.name.strip(), embedding=embedding_to_bytes(avg_embedding), photo=photo_bytes)
        session.add(person)
        session.commit()
        session.refresh(person)
        logger.info("enrolled person id=%s name=%s", person.id, person.name)
        return person
    finally:
        session.close()


@app.get("/api/people", response_model=list[PersonOut])
def list_people() -> list[Person]:
    session = get_session()
    try:
        return session.query(Person).order_by(Person.name).all()
    finally:
        session.close()


@app.get("/api/people/{person_id}/photo")
def person_photo(person_id: int) -> Response:
    session = get_session()
    try:
        person = session.get(Person, person_id)
        if person is None or person.photo is None:
            raise HTTPException(status_code=404, detail="등록된 사진이 없습니다.")
        return Response(content=person.photo, media_type="image/jpeg")
    finally:
        session.close()


@app.delete("/api/people/{person_id}")
def delete_person(person_id: int) -> dict:
    session = get_session()
    try:
        person = session.get(Person, person_id)
        if person is None:
            raise HTTPException(status_code=404, detail="등록된 인원이 아닙니다.")
        session.delete(person)
        session.commit()
        logger.info("deleted person id=%s name=%s", person_id, person.name)
        return {"deleted": person_id}
    finally:
        session.close()


@app.post("/api/attendance/check", response_model=AttendanceCheckResult)
async def check_attendance() -> AttendanceCheckResult:
    engine = get_engine()
    embedding = _capture_embedding()

    session = get_session()
    try:
        people = session.query(Person).all()
        if not people:
            return AttendanceCheckResult(success=False, message="등록된 인원이 없습니다. 먼저 등록해주세요.")

        candidates = [(p.id, p.name, p.embedding_array()) for p in people]
        match = engine.best_match(embedding, candidates)

        if match is None or match[2] < MATCH_THRESHOLD:
            logger.info("check-in: no matching face (best score below threshold)")
            return AttendanceCheckResult(success=False, message="일치하는 얼굴을 찾을 수 없습니다. 다시 시도해주세요.")

        person_id, name, score = match
        today = dt.date.today()
        existing = (
            session.query(Attendance)
            .filter(Attendance.person_id == person_id)
            .filter(func.date(Attendance.checked_at) == today.isoformat())
            .first()
        )
        if existing is not None:
            logger.info("check-in: already checked in today person_id=%s name=%s", person_id, name)
            return AttendanceCheckResult(
                success=True,
                message=f"{name}님은 이미 오늘 출근하셨습니다.",
                name=name,
                score=score,
                already_checked_in=True,
            )

        record = Attendance(person_id=person_id, name=name, score=score)
        session.add(record)
        session.commit()
        session.refresh(record)
        logger.info("check-in: person_id=%s name=%s score=%.4f", person_id, name, score)

        await manager.broadcast(
            {
                "type": "attendance",
                "id": record.id,
                "person_id": person_id,
                "name": name,
                "score": score,
                "checked_at": record.checked_at.isoformat(),
            }
        )

        return AttendanceCheckResult(success=True, message=f"{name}님 출근 처리되었습니다.", name=name, score=score)
    finally:
        session.close()


@app.post("/api/attendance/checkout", response_model=AttendanceCheckResult)
async def checkout_attendance() -> AttendanceCheckResult:
    engine = get_engine()
    embedding = _capture_embedding()

    session = get_session()
    try:
        people = session.query(Person).all()
        if not people:
            return AttendanceCheckResult(success=False, message="등록된 인원이 없습니다. 먼저 등록해주세요.")

        candidates = [(p.id, p.name, p.embedding_array()) for p in people]
        match = engine.best_match(embedding, candidates)

        if match is None or match[2] < MATCH_THRESHOLD:
            logger.info("check-out: no matching face (best score below threshold)")
            return AttendanceCheckResult(success=False, message="일치하는 얼굴을 찾을 수 없습니다. 다시 시도해주세요.")

        person_id, name, score = match
        today = dt.date.today()
        record = (
            session.query(Attendance)
            .filter(Attendance.person_id == person_id)
            .filter(func.date(Attendance.checked_at) == today.isoformat())
            .first()
        )

        if record is None:
            logger.info("check-out: no check-in record today person_id=%s name=%s", person_id, name)
            return AttendanceCheckResult(
                success=False, message=f"{name}님은 오늘 출근 기록이 없습니다. 먼저 출근해주세요.", name=name, score=score
            )

        if record.checked_out_at is not None:
            duration = _format_duration(record.checked_at, record.checked_out_at)
            logger.info("check-out: already checked out today person_id=%s name=%s", person_id, name)
            return AttendanceCheckResult(
                success=True,
                message=f"{name}님은 이미 퇴근 처리되었습니다. (근무시간: {duration})",
                name=name,
                score=score,
                already_checked_in=True,
                work_duration=duration,
            )

        record.checked_out_at = dt.datetime.now()
        session.commit()
        session.refresh(record)
        duration = _format_duration(record.checked_at, record.checked_out_at)
        logger.info("check-out: person_id=%s name=%s duration=%s", person_id, name, duration)

        await manager.broadcast(
            {
                "type": "checkout",
                "id": record.id,
                "person_id": person_id,
                "name": name,
                "checked_out_at": record.checked_out_at.isoformat(),
            }
        )

        return AttendanceCheckResult(
            success=True, message=f"{name}님 퇴근 처리되었습니다. (근무시간: {duration})", name=name, score=score, work_duration=duration
        )
    finally:
        session.close()


@app.get("/api/attendance", response_model=list[AttendanceOut])
def attendance_by_date(date: str | None = None) -> list[Attendance]:
    try:
        target_date = dt.date.fromisoformat(date) if date else dt.date.today()
    except ValueError:
        raise HTTPException(status_code=400, detail="날짜 형식이 올바르지 않습니다. (YYYY-MM-DD)")

    session = get_session()
    try:
        return (
            session.query(Attendance)
            .filter(func.date(Attendance.checked_at) == target_date.isoformat())
            .order_by(Attendance.checked_at.desc())
            .all()
        )
    finally:
        session.close()


@app.websocket("/ws/attendance")
async def ws_attendance(ws: WebSocket) -> None:
    await manager.connect(ws)
    logger.info("dashboard websocket connected (client=%s)", ws.client)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)
        logger.info("dashboard websocket disconnected (client=%s)", ws.client)


_NO_CACHE_HEADERS = {"Cache-Control": "no-cache"}


@app.get("/kiosk")
def kiosk_page() -> FileResponse:
    return FileResponse("static/kiosk.html", headers=_NO_CACHE_HEADERS)


@app.get("/dashboard")
def dashboard_page() -> FileResponse:
    return FileResponse("static/dashboard.html", headers=_NO_CACHE_HEADERS)


@app.get("/")
def root() -> FileResponse:
    return FileResponse("static/kiosk.html", headers=_NO_CACHE_HEADERS)


class NoCacheStaticFiles(StaticFiles):
    """Forces the browser to revalidate static assets on every load instead of
    silently serving a stale cached copy after each deploy."""

    def file_response(self, *args, **kwargs) -> Response:
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app.mount("/static", NoCacheStaticFiles(directory="static"), name="static")
