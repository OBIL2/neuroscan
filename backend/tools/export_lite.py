"""One-time conversion: neuro_model.h5 -> lightweight files for deployment.

Produces, in detection/ml/:
  vgg16_features.tflite  VGG16 up to block5_conv3 (float16 weights, ~29 MB)
  head.npz               weights of the classifier head (GAP -> Dense -> BN -> Dense)

The server then runs with `ai-edge-litert` + numpy only (no TensorFlow), which
keeps memory low enough for free hosting. Needs TensorFlow installed to run:

    pip install tensorflow==2.20.0
    python tools/export_lite.py
"""
from pathlib import Path

import numpy as np
import tensorflow as tf

ML_DIR = Path(__file__).resolve().parent.parent / "detection" / "ml"

model = tf.keras.models.load_model(ML_DIR / "neuro_model.h5", compile=False)
vgg = model.get_layer("vgg16")
features = tf.keras.Model(vgg.inputs, vgg.get_layer("block5_conv3").output)

converter = tf.lite.TFLiteConverter.from_keras_model(features)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.target_spec.supported_types = [tf.float16]
(ML_DIR / "vgg16_features.tflite").write_bytes(converter.convert())

dense, bn, dense_out = model.get_layer("dense"), model.get_layer("batch_normalization"), model.get_layer("dense_1")
gamma, beta, mean, var = bn.get_weights()
np.savez(
    ML_DIR / "head.npz",
    w1=dense.get_weights()[0], b1=dense.get_weights()[1],
    bn_gamma=gamma, bn_beta=beta, bn_mean=mean, bn_var=var, bn_eps=np.float32(bn.epsilon),
    w2=dense_out.get_weights()[0], b2=dense_out.get_weights()[1],
)
print("Exported to", ML_DIR)
