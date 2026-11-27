"""Deterministic evidence scoring. Scores are INDICATIVE, not verified probabilities.
Parameters are isolated in PARAMS so they can be calibrated against labelled test data later."""
PARAMS = {"w_support": 0.75, "w_explained": 0.25, "contra_penalty": 0.25,
          "crop_mismatch_factor": 0.45, "sparse_evidence_cap": 0.60, "min_tags": 2}

def score(disease, crop, tags, p=PARAMS):
    obs, sym = set(tags), disease["symptoms"]
    matched = sorted(obs & set(sym))
    missing = sorted(set(sym) - obs, key=lambda t: -sym[t])
    contra = sorted(obs & set(disease.get("excludes", [])))
    total_w = sum(sym.values()) or 1
    support = sum(sym[t] for t in matched) / total_w        # documented symptoms present
    explained = len(matched) / max(1, len(obs))              # observed symptoms this disease explains
    crop_l = (crop or "").lower()
    crop_ok = any(c in crop_l or crop_l in c for c in disease["crops"]) if crop_l else False
    raw = p["w_support"] * support + p["w_explained"] * explained - p["contra_penalty"] * len(contra)
    if not crop_ok: raw *= p["crop_mismatch_factor"]
    sparse = len(obs) < p["min_tags"]
    if sparse: raw = min(raw, p["sparse_evidence_cap"])
    return {"disease": disease["name"], "id": disease["id"], "score": round(max(0, min(1, raw)) * 100),
            "matched": matched, "missing": [m for m in missing if sym[m] >= 2][:4], "contradicting": contra,
            "crop_match": crop_ok, "sparse_evidence": sparse,
            "components": {"support": round(support, 2), "explained": round(explained, 2)},
            "sources": disease["sources"]}

def top3(candidates, crop, tags):
    return sorted((score(d, crop, tags) for d in candidates), key=lambda r: -r["score"])[:3]
