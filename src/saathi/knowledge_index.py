"""
knowledge_index.py — one BM25 index over everything Saathi may cite:

  [KB-*]  disease knowledge base (zone2 RAG, 50 docs)         -> disease questions
  [G-*]   general-farming guides (src/saathi/knowledge/*.md)  -> income, soil, water, selling, dairy...
  [C-*]   crop guides generated from data/crops.json           -> season, water, MSP, calendar
  [S-*]   scheme docs generated from data/schemes.json         -> benefits, eligibility, how to apply
  [L-*]   livestock care docs from data/livestock_care.json    -> vaccination/deworming schedules

Generating docs from the structured catalogs means the chatbot and the Plan/Schemes/Tracker pages
can never disagree: they read the same facts.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from src.farm_cycle import catalog
from src.zone2_cloud.rag.kb_metadata import load_kb
from src.zone2_cloud.rag.retriever import _STOP, KB_DIR

GUIDES_DIR = Path(__file__).resolve().parent / "knowledge"

# Extra title keywords per guide (farmers ask in many words; the title field is boosted).
GUIDE_KEYWORDS = {
    "increase_farm_income": "income profit earn earnings money kamai aamdani more profitable diversify",
    "soil_health_fertilizer": "soil fertilizer fertiliser manure urea dap compost nutrient khad mitti",
    "water_irrigation": "water irrigation drip sprinkler pani sinchai save water",
    "integrated_pest_management": "pest insect ipm pesticide spray keeda trap",
    "selling_produce": "sell selling price market mandi buyer bechna better price",
    "dairy_basics": "dairy cow buffalo milk fodder cattle feed doodh",
    "goat_poultry_basics": "goat poultry chicken hen bakri murgi sheep",
    "natural_organic_farming": "organic natural farming chemical free certification",
    "post_harvest_storage": "storage store harvest grain moisture warehouse",
    "crop_insurance_claims": "insurance claim loss damage pmfby bima compensation",
}

_SUFFIXES = ("ing", "ers", "er", "es", "ed", "ly", "s")


def stem(tok: str) -> str:
    for suf in _SUFFIXES:
        if len(tok) > len(suf) + 3 and tok.endswith(suf):
            return tok[: -len(suf)]
    return tok


def tokens(text: str) -> list[str]:
    return [stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


class BM25:
    """BM25 with a light stemmer and a 3x boosted title field."""

    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75, title_boost: int = 3):
        self.docs, self.k1, self.b = docs, k1, b
        self.tfs = [Counter(tokens(d["condition"]) * title_boost + tokens(d["text"])) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        df = Counter(t for tf in self.tfs for t in tf)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def scores(self, query: str) -> list[float]:
        q = set(tokens(query))
        out = []
        for tf, ln in zip(self.tfs, self.lens):
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            out.append(s)
        return out


def _guide_docs() -> list[dict]:
    docs = []
    for p in sorted(GUIDES_DIR.glob("*.md")):
        if p.name == "README.md":
            continue
        text = p.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        docs.append({"doc_id": f"G-{p.stem}", "condition": f"{title} {GUIDE_KEYWORDS.get(p.stem, '')}",
                     "domain": "general", "kind": "guide",
                     "title": title, "text": text})
    return docs


def _crop_docs() -> list[dict]:
    docs = []
    for key, c in catalog.crops().items():
        tasks = "\n".join(f"- Day {s['day']}: {s['title']}. {s['detail']}".rstrip() for s in c["stages"])
        text = (f"# {c['name']} ({c.get('name_hi', '')}) crop guide\n\n"
                f"Season: {', '.join(c['seasons'])}. Sowing months: {', '.join(map(str, c['sow_months']))}. "
                f"Duration about {c['duration_days']} days. Comfortable temperature {c['temp_c'][0]}–{c['temp_c'][1]} °C. "
                f"Water need: {c['water']}.\n\nGrown widely in: {', '.join(c['states'])}.\n\n"
                f"Indicative economics per acre: yield about {c['yield_qtl_acre']} quintal, cost about ₹{c['cost_acre']:,}, "
                f"price ₹{c['price_qtl']:,}/quintal ({c['price_basis']}).\n\n## Calendar\n{tasks}\n")
        docs.append({"doc_id": f"C-{key}", "condition": f"{c['name']} {key} crop cultivation",
                     "domain": "crop", "kind": "crop", "title": f"{c['name']} crop guide", "text": text})
    return docs


def _scheme_docs() -> list[dict]:
    docs = []
    for s in catalog.schemes():
        text = (f"# {s['name']} ({s.get('name_hi', '')}) government scheme\n\n{s['benefit']}\n\n"
                f"Who can apply: {s['eligibility_text']}\n\nDocuments: {', '.join(s['documents'])}.\n\n"
                f"How to apply: {s['how_to_apply']} ({s['url']})\n")
        docs.append({"doc_id": f"S-{s['id']}", "condition": f"{s['name']} scheme yojana {s.get('name_hi', '')}",
                     "domain": "scheme", "kind": "scheme", "title": s["name"], "url": s["url"], "text": text})
    return docs


def _livestock_docs() -> list[dict]:
    docs = []
    for sp, items in catalog.livestock_care()["schedules"].items():
        lines = "\n".join(f"- {i['title']}: every {i['every_days']} days. {i['note']}" for i in items)
        docs.append({"doc_id": f"L-{sp}", "condition": f"{sp} vaccination deworming schedule",
                     "domain": "livestock", "kind": "livestock_care", "title": f"{sp.title()} care schedule",
                     "text": f"# {sp.title()} vaccination and deworming schedule\n\n{lines}\n"})
    return docs


@lru_cache(maxsize=1)
def all_docs() -> tuple[dict, ...]:
    kb = [{**d, "kind": "disease", "condition": d.get("condition", "").replace("_", " "),
           "title": d.get("condition", d["doc_id"]).replace("_", " ").title()} for d in load_kb(KB_DIR)]
    return tuple(kb + _guide_docs() + _crop_docs() + _scheme_docs() + _livestock_docs())


@lru_cache(maxsize=1)
def _index() -> BM25:
    return BM25(list(all_docs()))


def search(query: str, k: int = 3, kinds: set[str] | None = None) -> list[dict]:
    bm = _index()
    hits = []
    for doc, s in sorted(zip(bm.docs, bm.scores(query)), key=lambda t: t[1], reverse=True):
        if s <= 0:
            break
        if kinds and doc.get("kind") not in kinds:
            continue
        hits.append({**doc, "score": round(s, 3)})
        if len(hits) >= k:
            break
    return hits
