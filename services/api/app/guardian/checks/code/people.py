"""People presence (feature 007, research R7): OpenCV YuNet faces and the MediaPipe palm detector
(ONNX, onnxruntime) on a 640 px downscale. Presence and crops only: no identities, no embeddings.
A missing or broken model logs once and yields no detections; nothing here raises."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.guardian.checks.base import Box, CheckContext, clamp_box
from app.guardian.checks.code._img import as_rgb, box_px, downscale

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parents[4] / "models"
FACE_MODEL = MODELS_DIR / "yunet_face.onnx"
PALM_MODEL = MODELS_DIR / "palm_detector.onnx"

_SIDE = 640
_FACE_SCORE = 0.7
_PALM_SIZE = 192
_PALM_SCORE = 0.8
_NMS = 0.3
_PALM_EXPAND = 2.2

_lock = threading.Lock()
_face: Any = None
_palm: Any = None
_face_failed = False
_palm_failed = False
_anchors: np.ndarray | None = None


def _load_face() -> Any:
    global _face, _face_failed
    if _face is None and not _face_failed:
        try:
            if not FACE_MODEL.is_file():
                raise FileNotFoundError(str(FACE_MODEL))
            _face = cv2.FaceDetectorYN.create(
                str(FACE_MODEL), "", (320, 320), _FACE_SCORE, _NMS, 50
            )
        except Exception as exc:  # noqa: BLE001 - model problems must never fail a run
            _face_failed = True
            logger.warning("guardian.people: face model unavailable: %s", exc)
    return _face


def _load_palm() -> Any:
    global _palm, _palm_failed
    if _palm is None and not _palm_failed:
        try:
            if not PALM_MODEL.is_file():
                raise FileNotFoundError(str(PALM_MODEL))
            import onnxruntime as ort

            options = ort.SessionOptions()
            options.intra_op_num_threads = 1
            options.log_severity_level = 3
            _palm = ort.InferenceSession(
                str(PALM_MODEL), options, providers=["CPUExecutionProvider"]
            )
        except Exception as exc:  # noqa: BLE001 - model problems must never fail a run
            _palm_failed = True
            logger.warning("guardian.people: palm model unavailable: %s", exc)
    return _palm


def _palm_anchors() -> np.ndarray:
    """MediaPipe palm SSD anchors for 192 px input: stride 8 (24x24x2), stride 16 (12x12x6)."""
    global _anchors
    if _anchors is None:
        rows: list[tuple[float, float]] = []
        for grid, per_cell in ((_PALM_SIZE // 8, 2), (_PALM_SIZE // 16, 6)):
            for y in range(grid):
                for x in range(grid):
                    rows.extend([((x + 0.5) / grid, (y + 0.5) / grid)] * per_cell)
        _anchors = np.asarray(rows, dtype=np.float32)
    return _anchors


def _detect_faces(rgb: np.ndarray) -> list[Box]:
    detector = _load_face()
    if detector is None:
        return []
    h, w = rgb.shape[:2]
    try:
        detector.setInputSize((w, h))
        _, faces = detector.detect(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    except Exception as exc:  # noqa: BLE001
        logger.warning("guardian.people: face detection failed: %s", exc)
        return []
    boxes: list[Box] = []
    for row in faces if faces is not None else []:
        box = clamp_box((row[0] / w, row[1] / h, row[2] / w, row[3] / h))
        if box is not None:
            boxes.append(box)
    return boxes


def _detect_palms(rgb: np.ndarray) -> list[Box]:
    session = _load_palm()
    if session is None:
        return []
    h, w = rgb.shape[:2]
    side = max(h, w)
    pad_x, pad_y = (side - w) // 2, (side - h) // 2
    square = cv2.copyMakeBorder(
        rgb, pad_y, side - h - pad_y, pad_x, side - w - pad_x, cv2.BORDER_CONSTANT, value=0
    )
    blob = cv2.resize(square, (_PALM_SIZE, _PALM_SIZE), interpolation=cv2.INTER_AREA)
    blob = (blob.astype(np.float32) / 255.0)[None]
    try:
        inputs = {session.get_inputs()[0].name: blob}
        regs, scores = session.run(None, inputs)
    except Exception as exc:  # noqa: BLE001
        logger.warning("guardian.people: palm detection failed: %s", exc)
        return []
    regs = np.asarray(regs, dtype=np.float32).reshape(-1, regs.shape[-1])
    logits = np.clip(np.asarray(scores, dtype=np.float32).reshape(-1), -80.0, 80.0)
    probs = 1.0 / (1.0 + np.exp(-logits))
    anchors = _palm_anchors()
    if regs.shape[0] != anchors.shape[0]:
        return []
    keep = np.nonzero(probs >= _PALM_SCORE)[0]
    if keep.size == 0:
        return []
    cxs = regs[keep, 0] / _PALM_SIZE + anchors[keep, 0]
    cys = regs[keep, 1] / _PALM_SIZE + anchors[keep, 1]
    sizes = np.maximum(regs[keep, 2], regs[keep, 3]) / _PALM_SIZE * _PALM_EXPAND
    rects = [
        [float((cx - s / 2) * side), float((cy - s / 2) * side), float(s * side), float(s * side)]
        for cx, cy, s in zip(cxs, cys, sizes, strict=True)
    ]
    picked = cv2.dnn.NMSBoxes(rects, probs[keep].tolist(), _PALM_SCORE, _NMS)
    boxes: list[Box] = []
    for i in np.asarray(picked).reshape(-1):
        x, y, bw, bh = rects[int(i)]
        box = clamp_box(((x - pad_x) / w, (y - pad_y) / h, bw / w, bh / h))
        if box is not None:
            boxes.append(box)
    return boxes


def detect_people(cx: CheckContext) -> tuple[list[Box], list[Box]]:
    """`(faces, hands)` as normalized boxes; empty lists when the models are unavailable."""
    try:
        rgb = np.ascontiguousarray(downscale(as_rgb(cx.image), _SIDE))
    except Exception as exc:  # noqa: BLE001
        logger.warning("guardian.people: bad image: %s", exc)
        return [], []
    with _lock:
        faces = _detect_faces(rgb)
        hands = _detect_palms(rgb)
    return faces, hands


def people_crops(cx: CheckContext, max_crops: int = 4) -> list[np.ndarray]:
    """RGB crops around detected faces then hands (largest first), padded by 25 percent."""
    faces, hands = (cx.faces, cx.hands) if cx.people_present else detect_people(cx)
    image = as_rgb(cx.image)
    h, w = image.shape[:2]
    ordered = sorted(faces, key=lambda b: -b[2] * b[3]) + sorted(hands, key=lambda b: -b[2] * b[3])
    out: list[np.ndarray] = []
    for box in ordered[: max(0, max_crops)]:
        px, py = box[2] * 0.25, box[3] * 0.25
        padded = clamp_box((box[0] - px, box[1] - py, box[2] + 2 * px, box[3] + 2 * py))
        if padded is None:
            continue
        x0, y0, x1, y1 = box_px(padded, w, h)
        out.append(np.ascontiguousarray(image[y0:y1, x0:x1]))
    return out
