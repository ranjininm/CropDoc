"""Shared diagnostic workflow for text and image input."""
from . import groq_client as g, database as db
from .knowledge import VOCAB, retrieve
from .scoring import top3
from .treatment import plan_for

def observe(crop, text, image=None, qa=None):
    return g.extract_observations(crop, text, VOCAB, image, qa)

def diagnose(crop, text, obs, image=None):
    """Investigate: retrieve KB candidates, score evidence, explain, plan, save."""
    crop = obs.get("crop") or crop
    tags = obs["symptoms"]
    preds = top3(retrieve(crop, tags), crop, tags)
    if not preds: raise g.LLMError("No matching diseases in the knowledge base for this crop and symptoms.")
    try: ex = g.explain(crop, obs["observations"], preds)
    except g.LLMError: ex = {"summary": "", "reasons": []}
    why = {r.get("disease"): r.get("why", "") for r in ex.get("reasons", [])}
    for p in preds: p["why"] = why.get(p["disease"], "")
    obs["summary"] = ex.get("summary", "")
    path = db.save_image(*image) if image else None
    return db.save_diagnosis(crop, text, path, obs, preds, plan_for(preds[0]["id"], preds))
