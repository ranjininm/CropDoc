"""Recovery comparison: the AI judges change; scoring re-runs when the crop worsens."""
from pathlib import Path
from . import groq_client as g, database as db
from .knowledge import VOCAB, retrieve
from .scoring import top3

def _img(path):
    if not path or not Path(path).exists(): return None
    ext = Path(path).suffix.lower().strip(".")
    return Path(path).read_bytes(), {"png": "image/png", "webp": "image/webp"}.get(ext, "image/jpeg")

def assess(diag, new_image, note):
    """Returns (result, alternatives). Alternatives only populated when WORSENING."""
    top = db.chosen(diag)["disease"]
    r = g.compare_recovery(diag["crop"], top, diag["observations"], note, VOCAB, _img(diag["image_path"]), new_image)
    alts = []
    if r["status"] == "WORSENING":
        tags = list(set(r["current_symptoms"]) | set(diag["observations"].get("symptoms", [])))
        alts = [{"disease": p["disease"], "score": p["score"]} for p in top3(retrieve(diag["crop"], tags), diag["crop"], tags)]
        if "expert" not in " ".join(r["next_steps"]).lower():
            r["next_steps"].append("Consult a local agricultural extension officer or plant pathologist for confirmation.")
    return r, alts
