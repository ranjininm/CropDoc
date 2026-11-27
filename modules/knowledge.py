"""Disease knowledge base loading and retrieval."""
import json
from pathlib import Path

_KB = json.loads((Path(__file__).resolve().parent.parent / "data" / "diseases.json").read_text())
DISEASES, VOCAB = _KB["diseases"], _KB["symptom_vocabulary"]

def retrieve(crop, tags, limit=8):
    """Rank KB entries by crop match and symptom-tag overlap; return top candidates."""
    crop_l, tags = (crop or "").lower().strip(), set(tags)
    ranked = []
    for d in DISEASES:
        crop_match = any(c in crop_l or crop_l in c for c in d["crops"]) if crop_l else False
        overlap = len(tags & set(d["symptoms"]))
        if overlap or crop_match:
            ranked.append((crop_match * 2 + overlap, d))
    ranked.sort(key=lambda x: -x[0])
    return [d for _, d in ranked[:limit]]
