import logging
import os
import threading

import cv2
import numpy as np

logger = logging.getLogger("attendance.camera")

CAMERA_BACKEND = os.environ.get("CAMERA_BACKEND", "mock")
MOCK_IMAGE_PATH = os.environ.get("MOCK_IMAGE_PATH", "app/mock_face.jpg")
CAMERA_INDEX = int(os.environ.get("CAMERA_INDEX", "0"))

# Serializes all access to the physical camera: both single-shot captures
# (enroll/attendance-check) and the MJPEG live-preview loop call capture()
# repeatedly, and the underlying hardware handle is not safe for concurrent use.
camera_lock = threading.Lock()


class Camera:
    def capture(self) -> np.ndarray:
        raise NotImplementedError


class MockCamera(Camera):
    """Returns a fixed test image. Used for local development without real hardware."""

    def __init__(self, image_path: str) -> None:
        self.image_path = image_path

    def capture(self) -> np.ndarray:
        img = cv2.imread(self.image_path)
        if img is None:
            raise RuntimeError(f"mock image not found or unreadable: {self.image_path}")
        return img


class OpenCVCamera(Camera):
    """USB webcam via OpenCV VideoCapture. Also usable on the Pi as a fallback.

    Kept open across calls (rather than reopened per capture) so the MJPEG
    live-preview loop can pull frames at a reasonable rate.
    """

    def __init__(self, index: int) -> None:
        self.index = index
        self.cap = cv2.VideoCapture(self.index)
        if not self.cap.isOpened():
            raise RuntimeError(f"could not open camera index {self.index}")

    def capture(self) -> np.ndarray:
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(self.index)
        ok, frame = self.cap.read()
        if not ok or frame is None:
            raise RuntimeError("failed to capture frame from camera")
        return frame


class PiCamera2Camera(Camera):
    """Raspberry Pi CSI camera via picamera2/libcamera."""

    def __init__(self) -> None:
        from picamera2 import Picamera2  # imported lazily: only present on the Pi

        self.picam2 = Picamera2()
        config = self.picam2.create_still_configuration(main={"size": (1280, 720), "format": "RGB888"})
        self.picam2.configure(config)
        self.picam2.start()

    def capture(self) -> np.ndarray:
        frame = self.picam2.capture_array()
        logger.debug("captured frame shape=%s dtype=%s", frame.shape, frame.dtype)

        if frame.ndim == 2:
            return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
        channels = frame.shape[2]
        if channels == 3:
            # picamera2's "RGB888" format is actually laid out as BGR in memory,
            # which already matches what OpenCV expects - no conversion needed.
            return frame
        if channels == 4:
            return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        if channels == 2:
            # Packed 4:2:2 YUV (YUYV/YUY2), 2 bytes per pixel.
            return cv2.cvtColor(frame, cv2.COLOR_YUV2BGR_YUYV)
        raise RuntimeError(f"unexpected camera frame shape: {frame.shape}")


_camera: Camera | None = None
_camera_init_lock = threading.Lock()


def get_camera() -> Camera:
    global _camera
    if _camera is not None:
        return _camera
    # Concurrent first-time callers (e.g. the MJPEG preview and a capture
    # request landing at nearly the same moment) must not both try to open
    # the hardware camera device - picamera2 crashes if a second instance
    # tries to initialize while the first is mid-init.
    with _camera_init_lock:
        if _camera is not None:
            return _camera
        logger.info("initializing camera backend=%s", CAMERA_BACKEND)
        try:
            if CAMERA_BACKEND == "picamera2":
                _camera = PiCamera2Camera()
            elif CAMERA_BACKEND == "opencv":
                _camera = OpenCVCamera(CAMERA_INDEX)
            else:
                _camera = MockCamera(MOCK_IMAGE_PATH)
        except Exception:
            logger.exception("camera initialization failed (backend=%s)", CAMERA_BACKEND)
            raise
        logger.info("camera initialized successfully")
        return _camera
