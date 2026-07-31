import os

import cv2
import numpy as np

MODEL_DIR = os.environ.get("MODEL_DIR", "models")
DETECTOR_MODEL = os.path.join(MODEL_DIR, "face_detection_yunet.onnx")
RECOGNIZER_MODEL = os.path.join(MODEL_DIR, "face_recognition_sface.onnx")

# OpenCV's default recommendation is 0.363; raised after LFW-based validation
# showed a couple of different-person pairs scoring just above it (0.36-0.37)
# while the lowest genuine same-person match observed was 0.3768.
MATCH_THRESHOLD = float(os.environ.get("MATCH_THRESHOLD", "0.375"))


class FaceEngine:
    def __init__(self) -> None:
        if not os.path.exists(DETECTOR_MODEL) or not os.path.exists(RECOGNIZER_MODEL):
            raise FileNotFoundError(
                f"Face model files not found in {MODEL_DIR}. "
                "Expected face_detection_yunet.onnx and face_recognition_sface.onnx."
            )
        self.detector = cv2.FaceDetectorYN_create(
            DETECTOR_MODEL, "", (320, 320), score_threshold=0.8
        )
        self.recognizer = cv2.FaceRecognizerSF_create(RECOGNIZER_MODEL, "")

    def detect_largest_face(self, frame: np.ndarray) -> np.ndarray | None:
        h, w = frame.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(frame)
        if faces is None or len(faces) == 0:
            return None
        areas = faces[:, 2] * faces[:, 3]
        idx = int(np.argmax(areas))
        return faces[idx]

    def embed(self, frame: np.ndarray, face_box: np.ndarray) -> np.ndarray:
        aligned = self.recognizer.alignCrop(frame, face_box)
        feature = self.recognizer.feature(aligned)
        return feature.flatten().astype(np.float32)

    def embed_from_frame(self, frame: np.ndarray) -> np.ndarray | None:
        face = self.detect_largest_face(frame)
        if face is None:
            return None
        return self.embed(frame, face)

    def compare(self, emb1: np.ndarray, emb2: np.ndarray) -> float:
        a = np.asarray(emb1, dtype=np.float32).reshape(1, -1)
        b = np.asarray(emb2, dtype=np.float32).reshape(1, -1)
        return float(self.recognizer.match(a, b, cv2.FaceRecognizerSF_FR_COSINE))

    def best_match(self, embedding: np.ndarray, candidates: list[tuple[int, str, np.ndarray]]):
        """candidates: list of (person_id, name, embedding). Returns (person_id, name, score) or None."""
        best = None
        best_score = -1.0
        for person_id, name, cand_emb in candidates:
            score = self.compare(embedding, cand_emb)
            if score > best_score:
                best_score = score
                best = (person_id, name)
        if best is None:
            return None
        return best[0], best[1], best_score


_engine: FaceEngine | None = None


def get_engine() -> FaceEngine:
    global _engine
    if _engine is None:
        _engine = FaceEngine()
    return _engine
