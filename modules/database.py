"""SQLite persistence for diagnoses and recovery follow-ups."""
import json, sqlite3, uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "crop_doctor.db"
UPLOADS = ROOT / "uploads"
UPLOADS.mkdir(exist_ok=True)

def _conn():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c

def init_db():
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS diagnoses(
          id INTEGER PRIMARY KEY AUTOINCREMENT, crop TEXT, created TEXT, input_text TEXT,
          image_path TEXT, observations TEXT, predictions TEXT, treatment TEXT);
        CREATE TABLE IF NOT EXISTS followups(
          id INTEGER PRIMARY KEY AUTOINCREMENT, diagnosis_id INTEGER, created TEXT,
          image_path TEXT, note TEXT, status TEXT, reasoning TEXT, next_steps TEXT, alternatives TEXT);
        """)
        cols = [r[1] for r in c.execute("PRAGMA table_info(diagnoses)")]
        if "confirmed_id" not in cols: c.execute("ALTER TABLE diagnoses ADD COLUMN confirmed_id TEXT")

def save_image(data, mime="image/jpeg"):
    if not data: return None
    ext = {"image/png": "png", "image/webp": "webp"}.get(mime, "jpg")
    p = UPLOADS / f"{uuid.uuid4().hex}.{ext}"; p.write_bytes(data); return str(p)

def save_diagnosis(crop, text, image_path, observations, predictions, treatment):
    with _conn() as c:
        cur = c.execute("INSERT INTO diagnoses(crop,created,input_text,image_path,observations,predictions,treatment) VALUES(?,?,?,?,?,?,?)",
            (crop, datetime.now().isoformat(timespec="seconds"), text, image_path,
             json.dumps(observations), json.dumps(predictions), json.dumps(treatment)))
        return cur.lastrowid

def save_followup(did, image_path, note, status, reasoning, next_steps, alternatives):
    with _conn() as c:
        c.execute("INSERT INTO followups(diagnosis_id,created,image_path,note,status,reasoning,next_steps,alternatives) VALUES(?,?,?,?,?,?,?,?)",
            (did, datetime.now().isoformat(timespec="seconds"), image_path, note, status, reasoning,
             json.dumps(next_steps), json.dumps(alternatives)))

def _d(row):
    d = dict(row)
    for k in ("observations", "predictions", "treatment"):
        d[k] = json.loads(d[k]) if d.get(k) else None
    return d

def confirm_diagnosis(did, disease_id):
    with _conn() as c:
        c.execute("UPDATE diagnoses SET confirmed_id=? WHERE id=?", (disease_id, did))

def chosen(d):
    """The prediction the farmer confirmed, otherwise the top-ranked one."""
    return next((p for p in d["predictions"] if p["id"] == d.get("confirmed_id")), d["predictions"][0])

def get_diagnosis(did):
    with _conn() as c:
        r = c.execute("SELECT * FROM diagnoses WHERE id=?", (did,)).fetchone()
    return _d(r) if r else None

def get_followups(did):
    with _conn() as c:
        rows = c.execute("SELECT * FROM followups WHERE diagnosis_id=? ORDER BY created", (did,)).fetchall()
    out = []
    for r in rows:
        d = dict(r); d["next_steps"] = json.loads(d["next_steps"] or "[]"); d["alternatives"] = json.loads(d["alternatives"] or "[]"); out.append(d)
    return out

def list_diagnoses():
    with _conn() as c:
        rows = c.execute("SELECT * FROM diagnoses ORDER BY created DESC").fetchall()
    out = []
    for r in rows:
        d = _d(r); f = get_followups(d["id"]); d["status"] = f[-1]["status"] if f else None; out.append(d)
    return out
