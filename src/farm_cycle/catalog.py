"""Loaders for the curated JSON catalogs in src/farm_cycle/data/."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Jammu and Kashmir", "Delhi",
]


@cache
def _load(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def crops() -> dict:
    return _load("crops.json")["crops"]


def crops_meta() -> dict:
    return _load("crops.json")["meta"]


def schemes() -> list[dict]:
    return _load("schemes.json")["schemes"]


def schemes_meta() -> dict:
    return _load("schemes.json")["meta"]


def livestock_care() -> dict:
    return _load("livestock_care.json")


def season_for_month(month: int) -> str:
    """Indian cropping seasons: kharif Jun–Oct sowing, rabi Oct–Mar, zaid Mar–Jun (simplified)."""
    if month in (6, 7, 8, 9):
        return "kharif"
    if month in (10, 11, 12, 1, 2):
        return "rabi"
    return "zaid"
