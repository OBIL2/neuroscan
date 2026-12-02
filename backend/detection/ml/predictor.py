"""Runs neuro_model.h5 on an uploaded MRI and builds the Grad-CAM heatmap.

Settings copied from the old Streamlit app (app.py) and training notebook:
224x224 RGB input, pixels / 255, class order from flow_from_directory.
"""
from pathlib import Path

import cv2
import numpy as np
import tensorflow as tf

MODEL_PATH = Path(__file__).parent / "neuro_model.h5"
IMG_SIZE = (224, 224)
CLASSES = ["Glioma", "Meningioma", "No Tumor", "Pituitary Tumor"]
CONFIDENCE_THRESHOLD = 0.60

CLASS_INFO = {
    "Glioma": "A tumor originating from glial cells. Requires immediate specialist review.",
    "Meningioma": "A tumor arising from the meninges. Usually slow-growing but needs evaluation.",
    "No Tumor": "No abnormal mass detected in this scan. Results appear normal.",
    "Pituitary Tumor": "A tumor in the pituitary gland region. Specialist consultation recommended.",
}

_model = None
_gradcam_model = None


def get_model():
    """Load the model once and keep it in memory."""
    global _model
    if _model is None:
        _model = tf.keras.models.load_model(MODEL_PATH, compile=False)
    return _model


def _get_gradcam_model():
    # Our model is Sequential([vgg16, GAP, Dense, BatchNorm, Dropout, Dense]).
    # The last conv layer lives inside the nested vgg16 layer.
    global _gradcam_model
    if _gradcam_model is None:
        vgg = get_model().get_layer("vgg16")
        _gradcam_model = tf.keras.Model(
            vgg.inputs, [vgg.get_layer("block5_conv3").output, vgg.output]
        )
    return _gradcam_model


def looks_like_mri(rgb: np.ndarray) -> bool:
    """Same check as the old app: mostly grayscale, with a dark background."""
    small = cv2.resize(rgb, (100, 100)).astype(np.float32)
    color_diff = np.mean(small.max(axis=2) - small.min(axis=2))
    if color_diff > 15.0:
        return False
    dark_ratio = np.sum(small < 20) / small.size
    return dark_ratio >= 0.10


def gradcam(x: np.ndarray, class_idx: int) -> np.ndarray:
    """Return a 14x14 heatmap in [0, 1] showing where the model looked."""
    model = get_model()
    conv_model = _get_gradcam_model()
    x = tf.convert_to_tensor(x)
    with tf.GradientTape() as tape:
        conv_out, y = conv_model(x, training=False)
        for layer in model.layers[1:]:  # run the classifier head by hand
            y = layer(y, training=False)
        loss = y[:, class_idx]
    grads = tape.gradient(loss, conv_out)
    weights = tf.reduce_mean(grads, axis=(0, 1, 2))
    cam = tf.maximum(tf.reduce_sum(conv_out[0] * weights, axis=-1), 0)
    cam = cam / (tf.reduce_max(cam) + 1e-8)
    return cam.numpy()


def brain_mask(original_bgr: np.ndarray) -> np.ndarray:
    """Float mask (0-1) of the inside of the head, skull ring removed.

    The model sometimes "looks" at the black background; masking keeps the
    heatmap on the brain so the result makes sense to a viewer.
    """
    h, w = original_bgr.shape[:2]
    gray = cv2.cvtColor(original_bgr, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 20, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    mask = np.zeros((h, w), np.uint8)
    if not contours:
        return np.ones((h, w), np.float32)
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


def analyze(image_bytes: bytes) -> dict:
    """Main entry point. Returns a dict; images are returned as PNG bytes."""
    original = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if original is None:
        return {"status": "invalid_image", "message": "Could not read this file as an image."}

    rgb = cv2.cvtColor(original, cv2.COLOR_BGR2RGB)
    if not looks_like_mri(rgb):
        return {
            "status": "invalid_image",
            "message": "This does not look like a brain MRI. Please upload a grayscale MRI scan.",
        }

    x = np.expand_dims(cv2.resize(rgb, IMG_SIZE).astype(np.float32) / 255.0, 0)
    probs = get_model().predict(x, verbose=0)[0]
    idx = int(np.argmax(probs))
    label = CLASSES[idx]
    confidence = float(probs[idx])

    overlay = original if label == "No Tumor" else make_overlay(original, gradcam(x, idx))

    return {
        "status": "ok" if confidence >= CONFIDENCE_THRESHOLD else "low_confidence",
        "prediction": label,
        "confidence": confidence,
        "description": CLASS_INFO[label],
        "probabilities": {c: float(p) for c, p in zip(CLASSES, probs)},
        "original_png": cv2.imencode(".png", original)[1].tobytes(),
        "heatmap_png": cv2.imencode(".png", overlay)[1].tobytes(),
    }
