"""Treatment planning: content comes only from the knowledge base, never freely generated.
Built at view time so improvements to the knowledge base also apply to saved diagnoses."""
from .knowledge import DISEASES

def plan_for(disease_id, predictions=None):
    d = next((x for x in DISEASES if x["id"] == disease_id), None)
    if not d: return {}
    cautions = []
    if predictions:
        top = predictions[0]["score"]
        gap = top - predictions[1]["score"] if len(predictions) > 1 else 100
        if top < 60:
            cautions.append("Confidence in this diagnosis is limited. Confirm the symptoms in the 'Confirm first' list before spraying anything.")
        if gap < 15 and len(predictions) > 1:
            cautions.append(f"{predictions[1]['disease']} scored close to {predictions[0]['disease']}. Use the confirmation checks, and favour sanitation and cultural steps until the cause is clear.")
        if predictions[0].get("sparse_evidence"):
            cautions.append("Few symptoms were available. A clearer photo or more detail would make this plan more reliable.")
    return {"id": d["id"], "disease": d["name"], "cautions": cautions,
            **{k: d[k] for k in ("about", "favoured", "confirm", "immediate", "cultural", "options", "avoid", "monitor", "escalate", "prevention", "sources")},
            "note": "Product registration, rates and harvest intervals differ by country and label. Always follow the product label and local extension advice. This plan does not give application rates."}
