"""Per-page background photos. Order of preference:
1) your own file  assets/photos/<page>.jpg  2) a photo downloaded once from data/backgrounds.json and cached  3) built-in artwork."""
import base64, io, json, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PHOTOS, ART = ROOT / "assets" / "photos", ROOT / "assets"
CFG = json.loads((ROOT / "data" / "backgrounds.json").read_text())
PHOTOS.mkdir(parents=True, exist_ok=True)

def _download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "CropDoctor/1.0 (educational app)"})
    with urllib.request.urlopen(req, timeout=25) as r: data = r.read(20_000_000)
    im = Image.open(io.BytesIO(data)).convert("RGB"); im.thumbnail((1600, 1000))
    im.save(dest, "JPEG", quality=72, optimize=True, progressive=True)

def _uri(path):
    mime = "image/png" if path.suffix == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()

def background(page):
    """Returns (data_uri or None, credit text, is_photo)."""
    c = CFG.get(page, {})
    for ext in ("jpg", "jpeg", "png"):
        p = PHOTOS / f"{page}.{ext}"
        if p.exists(): return _uri(p), c.get("credit", ""), True
    for url in c.get("urls", []):
        try:
            dest = PHOTOS / f"{page}.jpg"; _download(url, dest); return _uri(dest), c.get("credit", ""), True
        except Exception:
            continue
    art = ART / f"{c.get('art', 'bg_clean')}.jpg"
    return (_uri(art) if art.exists() else None), "", False
