"""Full-reference video utility. Inputs are aligned, decoded 8-bit luma frames."""

import json
from pathlib import Path

import numpy as np

FEATURES = (
    "mae",
    "rmse",
    "bad_pixels",
    "gradient_error",
    "edge_loss",
    "edge_gain",
    "detail_error",
    "coarse_error",
    "temporal_error",
    "tail_rmse",
)


def luma(frame):
    """Copy the visible part of a planar YUV frame, excluding codec row padding."""
    y = frame.planes[0]
    return np.frombuffer(y, np.uint8).reshape(frame.height, y.line_size)[:, : frame.width].copy()


def features(reference, candidate):
    if len(reference) != len(candidate) or len(reference) < 2:
        raise ValueError("Need matching frame sequences")
    prev = None
    temporal = []
    frames = []
    for ref, out in zip(reference, candidate, strict=True):
        if ref.shape != out.shape or ref.ndim != 2:
            raise ValueError("Expected registered luma")
        # Keep native edges. Thin the sampling grid on high-resolution material.
        step = max(1, int(np.sqrt(ref.size / 120000)))

        def edges(image, step=step):
            core = image[:-4:step, :-4:step].astype(np.float32)
            dx = image[:-4:step, 1:-3:step] - core
            dy = image[1:-3:step, :-4:step] - core
            return core, dx, dy, abs(dx) + abs(dy), image[4::step, 4::step] - core

        a, ax, ay, ag, ac = edges(ref)
        b, bx, by, bg, bc = edges(out)
        delta = a - b
        if prev is not None:
            temporal.append(abs(delta - prev).mean())
        prev = delta
        frames.append(
            [
                abs(delta).mean(),
                np.sqrt((delta**2).mean()),
                100 * (abs(delta) > 12).mean(),
                (abs(ax - bx) + abs(ay - by)).mean(),
                np.maximum(ag - bg, 0).mean() / (1 + ag.mean()),
                np.maximum(bg - ag, 0).mean() / (1 + ag.mean()),
                abs(ag - bg).mean(),
                abs(ac - bc).mean(),
            ]
        )
    rows = np.asarray(frames, dtype=np.float64)
    return np.r_[rows.mean(0), np.mean(temporal), rows[:, 1].max()]


def utility(vector, model):
    """Higher is better. Zero loss has utility zero."""
    if list(FEATURES) != model["features"]:
        raise ValueError("Incompatible feature set")
    return -(np.log1p(vector) / model["scale"]) @ model["weights"] / model["temperature"]


def model_card():
    return json.loads(Path(__file__).with_name("model.json").read_text())


def preference(reference, candidate, model):
    """Compare against the same shot delivered at half resolution and upscaled."""
    anchor = [x[::2, ::2].repeat(2, 0).repeat(2, 1)[: x.shape[0], : x.shape[1]] for x in reference]
    values = features(reference, candidate)
    margin = utility(values, model) - utility(features(reference, anchor), model)
    return float(1 / (1 + np.exp(-np.clip(margin, -40, 40)))), values.tolist()
