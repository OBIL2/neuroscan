"""Runs our brain-tumor model on an uploaded MRI and builds the Grad-CAM heatmap.

Lightweight version for deployment: no TensorFlow needed.
  - vgg16_features.tflite: VGG16 up to block5_conv3 (run with ai-edge-litert)
  - head.npz:              classifier head weights (run with numpy)
Both are exported from neuro_model.h5 by tools/export_lite.py.

Settings from the old Streamlit app and training notebook:
224x224 RGB input, pixels / 255, class order from flow_from_directory.
"""
import threading
from pathlib import Path

import cv2
import numpy as np
from ai_edge_litert.interpreter import Interpreter

ML_DIR = Path(__file__).parent
IMG_SIZE = (224, 224)
CLASSES = ["Glioma", "Meningioma", "No Tumor", "Pituitary Tumor"]
CONFIDENCE_THRESHOLD = 0.60
MAX_SAVED_SIDE = 512  # stored images are resized to keep the database small

CLASS_INFO = {
    "Glioma": "A tumor originating from glial cells. Requires immediate specialist review.",
    "Meningioma": "A tumor arising from the meninges. Usually slow-growing but needs evaluation.",
    "No Tumor": "No abnormal mass detected in this scan. Results appear normal.",
    "Pituitary Tumor": "A tumor in the pituitary gland region. Specialist consultation recommended.",
}

_interpreter = None
_head = None
_lock = threading.Lock()


def _load():
    """Load the model files once and keep them in memory."""
    global _interpreter, _head
    if _interpreter is None:
        interp = Interpreter(model_path=str(ML_DIR / "vgg16_features.tflite"), num_threads=2)
        interp.allocate_tensors()
        _head = dict(np.load(ML_DIR / "head.npz"))
        _interpreter = interp
    return _interpreter, _head


def _features(x: np.ndarray) -> np.ndarray:
    """VGG16 block5_conv3 activations, shape (14, 14, 512)."""
    interp, _ = _load()
    with _lock:  # the interpreter is not thread-safe
        interp.set_tensor(interp.get_input_details()[0]["index"], x)
        interp.invoke()
        return interp.get_tensor(interp.get_output_details()[0]["index"])[0].copy()


def _classify_and_gradcam(conv: np.ndarray, want_cam: bool):
    """Run the head in numpy and, if asked, compute Grad-CAM by hand.

    Head (same as the Keras model): MaxPool(2) -> GlobalAvgPool -> Dense(512, relu)
    -> BatchNorm -> Dropout (off at inference) -> Dense(4, softmax).
    """
    _, h = _load()
    H, W, C = conv.shape
    blocks = conv.reshape(H // 2, 2, W // 2, 2, C)
    pooled = blocks.max(axis=(1, 3))                       # (7, 7, 512)
    g = pooled.mean(axis=(0, 1))                           # (512,)
    z1 = g @ h["w1"] + h["b1"]
    a1 = np.maximum(z1, 0)
    bn_scale = h["bn_gamma"] / np.sqrt(h["bn_var"] + h["bn_eps"])
    a2 = (a1 - h["bn_mean"]) * bn_scale + h["bn_beta"]
    logits = a2 @ h["w2"] + h["b2"]
    e = np.exp(logits - logits.max())
    probs = e / e.sum()
    idx = int(np.argmax(probs))
    if not want_cam:
        return probs, idx, None

    # Backprop the predicted class's probability down to the conv layer.
    d_logits = probs[idx] * (np.eye(len(probs))[idx] - probs)
    d_a2 = h["w2"] @ d_logits
    d_z1 = (d_a2 * bn_scale) * (z1 > 0)
    d_g = h["w1"] @ d_z1
    d_pooled = d_g / (pooled.shape[0] * pooled.shape[1])   # same for every pooled cell
    # Max-pool sends each gradient to the first max in its 2x2 window.
    windows = blocks.transpose(0, 2, 4, 1, 3).reshape(H // 2, W // 2, C, 4)
    winner = np.eye(4, dtype=np.float32)[windows.argmax(axis=-1)]       # (7, 7, C, 4)
    d_conv = (winner * d_pooled[None, None, :, None]).reshape(H // 2, W // 2, C, 2, 2)
    d_conv = d_conv.transpose(0, 3, 1, 4, 2).reshape(H, W, C)

    weights = d_conv.mean(axis=(0, 1))
    cam = np.maximum((conv * weights).sum(axis=-1), 0)
    cam = cam / (cam.max() + 1e-8)
    return probs, idx, cam.astype(np.float32)


NOT_MRI_MESSAGE = "This does not look like a brain MRI. Please upload a grayscale brain MRI scan."


def mri_check(rgb: np.ndarray):
    """Decide if an image looks like a brain MRI. Returns (ok, reason).

    A brain MRI is grayscale and shows one oval head, roughly centred, on a
    dark background, with brain texture inside. Photos, screenshots,
    documents, plain shapes and blank images fail at least one of these.
    """
    h, w = rgb.shape[:2]
    if min(h, w) < 64:
        return False, "image too small"
    scale = 256 / max(h, w)
    rgb = cv2.resize(rgb, (max(1, round(w * scale)), max(1, round(h * scale))), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    H, W = gray.shape

    # 1. Grayscale (MRIs have no colour).
    color = float(np.mean(rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2)))
    if color > 15:
        return False, "colour image"

    # 2. Split head from background. The cut-off adapts to the image's brightness.
    otsu, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    cut = float(np.clip(otsu * 0.4, 12, 60))
    if gray.std() < 5:
        return False, "blank image"
    if gray.max() < 40 or otsu < 20:
        return False, "image too dark"
    dark = float((gray < cut).mean())
    if not 0.12 <= dark <= 0.85:
        return False, "no dark background around the head"

    # 3. The edges of the picture should be mostly background.
    k = max(2, int(0.04 * min(H, W)))
    border = np.concatenate([gray[:k].ravel(), gray[-k:].ravel(), gray[:, :k].ravel(), gray[:, -k:].ravel()])
    if (border < max(cut, 40)).mean() < 0.45:
        return False, "picture edges are not dark"

    # 4. One big, solid, oval, centred object (the head).
    fg = np.uint8(gray >= cut) * 255
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return False, "no head shape found"
    head = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(head)
    if not 0.15 <= area / (H * W) <= 0.92:
        return False, "no head-sized shape"
    others = sum(cv2.contourArea(c) for c in contours) - area
    if others > 0.25 * area:
        return False, "several separate objects"
    if area / max(1.0, cv2.contourArea(cv2.convexHull(head))) < 0.85 or len(head) < 5:
        return False, "shape is not a head outline"
    (cx, cy), (ax1, ax2), _ = cv2.fitEllipse(head)
    oval_fit = area / max(1.0, np.pi * ax1 * ax2 / 4)
    aspect = min(ax1, ax2) / max(ax1, ax2, 1e-6)
    if not 0.85 <= oval_fit <= 1.15 or aspect < 0.55:
        return False, "shape is not oval like a head"
    if np.hypot((cx - W / 2) / W, (cy - H / 2) / H) > 0.25:
        return False, "head is not centred"

    # 5. Brain texture inside the head (not a flat or empty shape).
    mask = np.zeros_like(gray)
    cv2.drawContours(mask, [head], -1, 1, cv2.FILLED)
    inner = cv2.erode(mask, np.ones((9, 9), np.uint8)).astype(bool)
    if inner.sum() < 500:
        return False, "no head shape found"
    lo, hi = np.percentile(gray[inner], [1, 99])
    if hi - lo < 30:
        return False, "no detail inside the shape"
    norm = np.clip((gray.astype(np.float32) - lo) * 255.0 / (hi - lo), 0, 255).astype(np.uint8)
    texture = float(norm[inner].std())
    edges = float((cv2.Canny(norm, 60, 150) > 0)[inner].mean())
    if texture < 30 or edges < 0.05:
        return False, "no brain-like detail inside"
    return True, "ok"


def looks_like_mri(rgb: np.ndarray) -> bool:
    return mri_check(rgb)[0]


def brain_mask(original_bgr: np.ndarray) -> np.ndarray:
    """Float mask (0-1) of the inside of the head, skull ring removed.

    The model sometimes "looks" at the black background; masking keeps the
    heatmap on the brain so the result makes sense to a viewer.
    """
    h, w = original_bgr.shape[:2]
    gray = cv2.cvtColor(original_bgr, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 20, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return np.ones((h, w), np.float32)
    mask = np.zeros((h, w), np.uint8)
    cv2.drawContours(mask, [max(contours, key=cv2.contourArea)], -1, 255, cv2.FILLED)
    k = max(3, int(min(h, w) * 0.06))
    mask = cv2.erode(mask, np.ones((k, k), np.uint8))
    if mask.sum() == 0:
        return np.ones((h, w), np.float32)
    mask = cv2.GaussianBlur(mask, (0, 0), k / 3)
    return mask.astype(np.float32) / 255.0


def make_overlay(original_bgr: np.ndarray, cam: np.ndarray) -> np.ndarray:
    """Blend the heatmap onto the scan (inside the head only) and box the hottest region."""
    h, w = original_bgr.shape[:2]
    mask = brain_mask(original_bgr)
    cam = cv2.resize(cam, (w, h)) * mask
    cam = cam / (cam.max() + 1e-8)
    heat = cv2.applyColorMap(np.uint8(255 * cam), cv2.COLORMAP_JET)
    alpha = (0.45 * mask)[..., None]
    overlay = (original_bgr * (1 - alpha) + heat * alpha).astype(np.uint8)
    box_mask = np.uint8(cam > 0.75) * 255
    contours, _ = cv2.findContours(box_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        bx, by, bw, bh = cv2.boundingRect(max(contours, key=cv2.contourArea))
        thickness = max(2, w // 150)
        cv2.rectangle(overlay, (bx, by), (bx + bw, by + bh), (0, 255, 0), thickness)
    return overlay


def _shrink(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    scale = MAX_SAVED_SIDE / max(h, w)
    if scale >= 1:
        return img
    return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def _jpg(img: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()


def analyze(image_bytes: bytes) -> dict:
    """Main entry point. Images are returned as JPEG bytes."""
    original = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if original is None:
        return {"status": "invalid_image", "message": "Could not read this file as an image."}

    rgb = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)
    if not looks_like_mri(rgb):
        return {
            "status": "invalid_image",
            "message": NOT_MRI_MESSAGE,
        }

    x = np.expand_dims(cv2.resize(rgb, IMG_SIZE).astype(np.float32) / 255.0, 0)
    probs, idx, cam = _classify_and_gradcam(_features(x), want_cam=True)
    label = CLASSES[idx]
    confidence = float(probs[idx])

    original = _shrink(original)
    overlay = original if label == "No Tumor" else make_overlay(original, cam)

    return {
        "status": "ok" if confidence >= CONFIDENCE_THRESHOLD else "low_confidence",
        "prediction": label,
        "confidence": confidence,
        "description": CLASS_INFO[label],
        "probabilities": {c: float(p) for c, p in zip(CLASSES, probs)},
        "original_jpg": _jpg(original),
        "heatmap_jpg": _jpg(overlay),
    }
