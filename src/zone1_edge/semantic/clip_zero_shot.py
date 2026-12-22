"""
clip_zero_shot.py — one shared, lazily loaded CLIP (ViT-B/32) for zero-shot questions about an image.

Used by the domain router ("crop, livestock or neither?") and the crop-coverage gate ("which plant is
this, and does our expert know it?"). Loaded ONCE per process (it was re-created per request before)
and text embeddings for each prompt list are cached, so a question costs one image forward pass.
Source: models_cache/livestock_model if present, else the Hugging Face cache (openai/clip-vit-base-patch32).
"""

from __future__ import annotations

import functools
import threading

from src.zone1_edge import config

CLIP_ID = "openai/clip-vit-base-patch32"
_lock = threading.Lock()


@functools.lru_cache(maxsize=1)
def _load():
    import torch
    from transformers import CLIPModel, CLIPProcessor

    src = config.LIVESTOCK_MODEL_LOCAL_DIR
    src = str(src) if (src / "config.json").exists() else CLIP_ID
    model = CLIPModel.from_pretrained(src).eval()
    proc = CLIPProcessor.from_pretrained(src)
    torch.set_grad_enabled(False)
    return model, proc


def available() -> bool:
    try:
        _load()
        return True
    except Exception:  # noqa: BLE001 - no transformers / no weights -> callers skip semantic checks
        return False


@functools.lru_cache(maxsize=32)
def _text_embeddings(prompts: tuple[str, ...]):
    model, proc = _load()
    inputs = proc(text=list(prompts), return_tensors="pt", padding=True)
    emb = model.get_text_features(**inputs)
    emb = emb if hasattr(emb, "norm") else emb.pooler_output
    return emb / emb.norm(dim=-1, keepdim=True)


def image_embedding(image):
    model, proc = _load()
    with _lock:  # CLIPProcessor is not documented as thread-safe
        inputs = proc(images=image.convert("RGB"), return_tensors="pt")
    emb = model.get_image_features(**inputs)
    emb = emb if hasattr(emb, "norm") else emb.pooler_output
    return emb / emb.norm(dim=-1, keepdim=True)


def classify(image_or_emb, prompts: tuple[str, ...]) -> list[tuple[str, float]]:
    """Softmax over prompts (CLIP logit scale). Accepts a PIL image or a precomputed image embedding."""
    import torch

    model, _ = _load()
    img = image_or_emb if isinstance(image_or_emb, torch.Tensor) else image_embedding(image_or_emb)
    logits = model.logit_scale.exp() * img @ _text_embeddings(tuple(prompts)).T
    probs = logits.softmax(dim=-1)[0].tolist()
    return sorted(zip(prompts, probs), key=lambda t: t[1], reverse=True)
