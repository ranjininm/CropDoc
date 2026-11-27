"""Crop Doctor - interface. All diagnosis logic lives in /modules; this file only presents it."""
import html
from datetime import datetime
from pathlib import Path
import plotly.graph_objects as pgo
import streamlit as st
from modules import backgrounds, database as db, pipeline, recovery
from modules.groq_client import LLMError
from modules.knowledge import VOCAB
from modules.treatment import plan_for

st.set_page_config(page_title="Crop Doctor", page_icon="🌿", layout="wide", initial_sidebar_state="collapsed")
db.init_db()

STATUS = {"IMPROVING": ("#2A7D52", "▲"), "NO SIGNIFICANT CHANGE": ("#A9812A", "●"), "WORSENING": ("#B5483A", "▼")}
STATUS_Y = {"WORSENING": -1, "NO SIGNIFICANT CHANGE": 0, "IMPROVING": 1}
NAV = [("home", "Home"), ("new", "New diagnosis"), ("results", "Results"), ("plan", "Treatment plan"), ("recovery", "Recovery tracker"), ("history", "History")]
ICONS = {
    "leaf": '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>',
    "alert": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "eye": '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
    "help": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    "ban": '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
}
def icon(name, size=20, color="currentColor"):
    return f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" style="flex:none">{ICONS[name]}</svg>'

@st.cache_data(show_spinner="Loading background photo…")
def bg(page): return backgrounds.background(page)

# ------------------------------------------------------------------ styling
def css(page):
    uri, credit, _ = bg(page)
    st.session_state.credit = credit
    if page == "home":
        over = "linear-gradient(90deg,rgba(8,32,22,.80) 0%,rgba(8,32,22,.45) 55%,rgba(8,32,22,.15) 100%),linear-gradient(180deg,rgba(8,32,22,.25),rgba(8,32,22,.70))"
    elif page in ("results", "plan"):
        over = "linear-gradient(180deg,rgba(8,32,22,.88),rgba(8,32,22,.80))"   # quiet, distraction-free
    else:
        over = "linear-gradient(180deg,rgba(8,32,22,.74),rgba(8,32,22,.50) 50%,rgba(8,32,22,.68))"
    layer = f"{over},url('{uri}') center/cover no-repeat fixed" if uri else "#16382a"
    st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Public+Sans:wght@400;500;600&display=swap');
:root{{--forest:#12382A;--botanic:#1D4D38;--emerald:#2A7D52;--leaf:#6FB35A;--sage:#CFDCC9;--ivory:#F7F4EE;--mist:#EEF4EC;--grey:#66726a;--amber:#A9812A;--red:#B5483A}}
html,body,[class*="css"]{{font-family:'Public Sans',sans-serif}}
.stApp,[data-testid="stAppViewContainer"]{{background:{layer}!important;background-color:#16382a}}
[data-testid="stMain"],header,[data-testid="stHeader"]{{background:transparent!important}}
[data-testid="stSidebar"],footer,[data-testid="stToolbar"]{{display:none}}
.block-container{{max-width:1100px;padding:1rem 1.4rem 4rem}}
h1,h2,h3,.serif{{font-family:'Fraunces',serif!important;letter-spacing:-.01em}}
a{{color:var(--emerald)}} :focus-visible{{outline:3px solid var(--leaf)!important;outline-offset:2px}}
/* navigation bar */
.st-key-navbar{{background:rgba(247,244,238,.95);border-radius:16px;padding:.5rem .7rem;box-shadow:0 6px 24px rgba(0,0,0,.18);margin-bottom:1.2rem}}
.brand{{display:flex;align-items:center;gap:.5rem;font-family:'Fraunces',serif;font-size:1.25rem;font-weight:700;color:var(--forest);height:100%;padding:.25rem .3rem}}
.brand svg{{color:var(--emerald)}}
.st-key-navbar .stButton>button{{background:transparent;border:1px solid transparent;color:var(--botanic);font-size:.84rem;font-weight:500;padding:.4rem .3rem;min-height:2.2rem;width:100%}}
.st-key-navbar .stButton>button:hover{{background:var(--mist);border-color:var(--sage)}}
.st-key-navbar .stButton>button[kind="primary"]{{background:var(--forest);color:#fff;border-bottom:3px solid var(--leaf);font-weight:600}}
/* typography on photo */
.hero{{padding:3.5rem 0 1rem;max-width:40rem}}
.hero .chip{{display:inline-flex;align-items:center;gap:.4rem;background:rgba(247,244,238,.14);color:#e6f0e1;border:1px solid rgba(255,255,255,.25);padding:.25rem .8rem;border-radius:99px;font-size:.82rem}}
.hero h1{{font-size:clamp(2.8rem,7vw,4.6rem);line-height:1.02;color:#fff;margin:1rem 0 .5rem;font-weight:700}}
.hero .tag{{font-family:'Fraunces',serif;font-size:clamp(1.15rem,2.6vw,1.6rem);color:#dcebd5;margin-bottom:1rem}}
.hero p{{color:#e7f0e3;font-size:1.05rem;line-height:1.6;max-width:34rem}}
.pg-title{{font-family:'Fraunces',serif;font-size:clamp(1.8rem,4vw,2.5rem);margin:.8rem 0 .2rem;color:#fff}}
.pg-sub{{color:#dcebd5;margin-bottom:1.1rem;max-width:46rem}}
.sec-h{{font-family:'Fraunces',serif;font-size:1.3rem;color:#fff;margin:1.4rem 0 .6rem}}
/* cards */
.card,[data-testid="stVerticalBlockBorderWrapper"]{{background:rgba(255,255,255,.97);border:1px solid #e3e8df!important;border-radius:16px;box-shadow:0 2px 12px rgba(18,56,42,.08);color:#1b2a22;transition:box-shadow .2s,transform .2s}}
.card{{padding:1.2rem 1.4rem;margin-bottom:1rem}}
.card:hover{{box-shadow:0 8px 24px rgba(18,56,42,.14)}}
[data-testid="stVerticalBlockBorderWrapper"]{{padding:.4rem .5rem}}
[data-testid="stVerticalBlockBorderWrapper"] .stMarkdown,[data-testid="stVerticalBlockBorderWrapper"] p,[data-testid="stWidgetLabel"] p,[data-testid="stForm"] label{{color:#1b2a22}}
[data-testid="stForm"]{{background:rgba(255,255,255,.97);border:1px solid #e3e8df;border-radius:16px;padding:1.3rem 1.4rem;box-shadow:0 2px 12px rgba(18,56,42,.08)}}
.card h3{{margin:.1rem 0 .5rem;color:var(--forest);font-size:1.2rem;display:flex;align-items:center;gap:.5rem}}
.card h3 svg{{color:var(--emerald)}} .card ul{{margin:.2rem 0 0;padding-left:1.15rem}} .card li{{margin:.35rem 0;line-height:1.5}}
.card.lead{{border-left:6px solid var(--emerald)!important}} .card.warn{{border-left:6px solid var(--amber)!important;background:#fffaf0}} .card.alert{{border-left:6px solid var(--red)!important;background:#fff6f4}}
.card.sage{{background:var(--mist)}} .sub{{font-weight:600;color:var(--botanic);margin:.9rem 0 .1rem;font-size:.92rem}}
.muted{{color:var(--grey);font-size:.85rem}}
.grid3{{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem}} .grid3 .card{{margin:0}}
.ev{{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;margin-top:.8rem}} .ev h4{{font-size:.82rem;margin:0 0 .35rem;color:var(--botanic)}}
.pill{{display:inline-block;padding:.18rem .65rem;border-radius:99px;background:var(--mist);color:var(--botanic);font-size:.8rem;margin:0 .3rem .3rem 0}}
.pill.ok:before{{content:"✓ "}} .pill.miss{{background:#f6efd9;color:#7a6320}} .pill.miss:before{{content:"? "}} .pill.bad{{background:#f8e4e0;color:#8c3326}} .pill.bad:before{{content:"✕ "}}
.bar{{height:10px;border-radius:6px;background:var(--mist);overflow:hidden}} .bar>div{{height:100%;background:linear-gradient(90deg,var(--emerald),var(--leaf));border-radius:6px}}
.dx{{padding:0;overflow:hidden}} .dx .band{{background:var(--forest);color:#dcebd5;padding:.45rem 1.4rem;font-size:.85rem;display:flex;justify-content:space-between}} .dx .body{{padding:1.1rem 1.4rem 1.2rem}}
.dx .top{{display:flex;justify-content:space-between;align-items:center;gap:1rem}} .dx h3{{font-size:1.5rem}} .dx.primary h3{{font-size:1.9rem}}
.dx .score{{font-family:'Fraunces',serif;font-size:1.8rem;color:var(--emerald)}} .ring{{width:96px;height:96px;flex:none}}
.status{{display:inline-flex;align-items:center;gap:.35rem;padding:.25rem .75rem;border-radius:99px;color:#fff;font-weight:600;font-size:.78rem}}
.empty{{text-align:center;padding:2rem 1rem;color:#41524a}} .empty svg{{color:var(--emerald);margin-bottom:.4rem}}
/* timeline */
.tl{{position:relative;margin:.4rem 0 .4rem .6rem;padding-left:1.4rem;border-left:3px solid var(--sage)}}
.tl .dot{{position:absolute;left:-.55rem;width:14px;height:14px;border-radius:50%;border:3px solid #fff;box-shadow:0 0 0 2px var(--sage)}}
.tl .item{{position:relative;margin-bottom:1rem}}
/* buttons */
.stButton>button{{border-radius:10px;border:1px solid var(--sage);font-weight:600;padding:.5rem 1.1rem;transition:background .15s,transform .15s,box-shadow .15s;background:#fff;color:var(--forest)}}
.stButton>button:hover{{transform:translateY(-1px);box-shadow:0 4px 12px rgba(18,56,42,.18);border-color:var(--emerald);color:var(--forest)}}
.stButton>button[kind="primary"],[data-testid="stFormSubmitButton"]>button{{background:var(--emerald);border-color:var(--emerald);color:#fff}}
.stButton>button[kind="primary"]:hover,[data-testid="stFormSubmitButton"]>button:hover{{background:var(--botanic);color:#fff}}
.st-key-cta .stButton>button{{padding:.85rem 2.2rem;font-size:1.05rem;border-radius:12px}}
.stTabs [data-baseweb="tab-list"]{{gap:.5rem}} .stTabs [data-baseweb="tab"]{{background:rgba(255,255,255,.92);border-radius:12px;padding:.55rem 1.2rem;color:var(--forest);font-weight:600}}
.stTabs [aria-selected="true"]{{background:var(--forest);color:#fff}} .stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{{display:none}}
.credit{{text-align:right;color:rgba(255,255,255,.6);font-size:.72rem;margin-top:2rem}}
@media(max-width:900px){{
 .st-key-navbar [data-testid="stHorizontalBlock"]{{flex-wrap:wrap;gap:.3rem}}
 .st-key-navbar [data-testid="stColumn"],.st-key-navbar [data-testid="column"]{{flex:1 1 30%!important;min-width:30%!important}}
 .st-key-navbar [data-testid="stColumn"]:first-child,.st-key-navbar [data-testid="column"]:first-child{{flex:1 1 100%!important;min-width:100%!important}}
 .grid3,.ev{{grid-template-columns:1fr}} .hero{{padding-top:1.5rem}} .block-container{{padding:.8rem .8rem 3rem}} .dx .top{{flex-wrap:wrap}}}}
@media(prefers-reduced-motion:reduce){{*{{transition:none!important}}}}
</style>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ helpers
def go_to(p): st.session_state.page = p
def open_record(did, page): st.session_state.current_id = did; st.session_state.page = page
def esc(x): return html.escape(str(x or ""))
def fmt_date(s): return datetime.fromisoformat(s).strftime("%d %b %Y")
def tag(t): return VOCAB.get(t, t)
def pills(items, cls=""): return "".join(f'<span class="pill {cls}">{esc(tag(i))}</span>' for i in items) or '<span class="muted">None noted</span>'
def status_badge(s):
    if not s: return '<span class="muted">No follow-up yet</span>'
    c, g = STATUS[s]; return f'<span class="status" style="background:{c}">{g} {s}</span>'
def alt_pills(alts): return "".join('<span class="pill">%s · %s%%</span>' % (esc(x["disease"]), x["score"]) for x in alts)
def ul(items): return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"
def card(inner, cls=""): st.markdown(f'<div class="card {cls}">{inner}</div>', unsafe_allow_html=True)
def title(t, sub=""): st.markdown(f'<div class="pg-title">{esc(t)}</div><div class="pg-sub">{sub}</div>', unsafe_allow_html=True)
def ring(score):
    return (f'<svg class="ring" viewBox="0 0 100 100"><circle cx="50" cy="50" r="42" fill="none" stroke="#EEF4EC" stroke-width="9"/>'
            f'<circle cx="50" cy="50" r="42" fill="none" stroke="#2A7D52" stroke-width="9" stroke-linecap="round" stroke-dasharray="{score/100*263.9:.1f} 263.9" transform="rotate(-90 50 50)"/>'
            f'<text x="50" y="50" text-anchor="middle" dominant-baseline="central" font-family="Fraunces,serif" font-size="24" fill="#12382A">{score}%</text></svg>')
def empty(msg, cta_label, target, ico="leaf"):
    card(f'<div class="empty">{icon(ico, 34)}<p>{msg}</p></div>')
    st.button(cta_label, key=f"empty_{target}", type="primary", on_click=go_to, args=(target,))
def current():
    did = st.session_state.get("current_id")
    d = db.get_diagnosis(did) if did else None
    if not d:
        empty("No diagnosis selected yet. Start a new one, or open a saved record from History.", "Start a diagnosis", "new")
        st.button("Open history", on_click=go_to, args=("history",))
    return d

def nav(page):
    with st.container(key="navbar"):
        cols = st.columns([1.5, 0.8, 1.2, 1, 1.3, 1.5, 0.9])
        cols[0].markdown(f'<div class="brand">{icon("leaf", 24)} Crop Doctor</div>', unsafe_allow_html=True)
        for col, (k, label) in zip(cols[1:], NAV):
            col.button(label, key=f"nav_{k}", type="primary" if k == page else "secondary", on_click=go_to, args=(k,), use_container_width=True)

# ------------------------------------------------------------------ HOME
def record_card(r, target, key):
    p = db.chosen(r)
    with st.container(border=True):
        st.markdown(f'<div class="serif" style="font-size:1.15rem;color:#12382A">{esc(r["crop"]).title()} · {esc(p["disease"])}</div>'
                    f'<div class="muted" style="margin:.2rem 0 .5rem">{fmt_date(r["created"])} · indicative confidence {p["score"]}%</div>{status_badge(r["status"])}', unsafe_allow_html=True)
        st.button("Open record", key=key, on_click=open_record, args=(r["id"], target))

def home():
    st.markdown('<div class="hero"><span class="chip">AI-assisted crop disease diagnosis</span><h1>Crop Doctor</h1><div class="tag">Diagnose Smarter. Treat Better. Track Recovery.</div>'
                '<p>Describe what you see or upload a photo of the affected leaf. Crop Doctor compares the symptoms with a disease knowledge base, shows the three most likely causes with the evidence behind each, '
                'suggests what to do next, and follows your crop as it recovers.</p></div>', unsafe_allow_html=True)
    with st.container(key="cta"): st.button("Start diagnosis", type="primary", on_click=go_to, args=("new",), icon=":material/biotech:")
    rows = db.list_diagnoses()
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="sec-h">Recent diagnoses</div>', unsafe_allow_html=True)
        if rows:
            for r in rows[:3]: record_card(r, "results", f"h_d{r['id']}")
        else: card(f'<div class="empty">{icon("search", 30)}<p>No diagnoses yet. Your first one will appear here.</p></div>')
    with c2:
        st.markdown('<div class="sec-h">Active recovery records</div>', unsafe_allow_html=True)
        active = [r for r in rows if r["status"]]
        if active:
            for r in active[:3]: record_card(r, "recovery", f"h_r{r['id']}")
        else: card(f'<div class="empty">{icon("leaf", 30)}<p>No recovery records yet. Add a follow-up to a diagnosis to start one.</p></div>')

# ------------------------------------------------------------------ NEW DIAGNOSIS
def run(crop, text, image, qa=None):
    with st.spinner("Investigating symptoms and checking the knowledge base…"):
        try:
            obs = pipeline.observe(crop, text, image, qa)
            if obs["questions"] and qa is None:
                st.session_state.pending = {"crop": crop, "text": text, "image": image, "questions": obs["questions"]}; return
            if not obs["symptoms"]:
                st.error("We couldn't identify enough symptoms. Add more detail or a clearer, close-up photo of the affected leaf."); return
            st.session_state.pending = None
            did = pipeline.diagnose(crop, text, obs, image)
            open_record(did, "results"); st.rerun()
        except LLMError as e: st.error(str(e))
        except Exception as e: st.error(f"Something went wrong while saving or analysing: {str(e)[:200]}")

def new_diagnosis():
    title("New diagnosis", "Choose how you want to describe the problem. A clear description or a close-up photo of the affected leaf works best.")
    pend = st.session_state.get("pending")
    if pend:
        card(f'<h3>{icon("help")} A few questions to sharpen the diagnosis</h3><p class="muted">Only questions that could change the result are asked. Skip any you cannot answer.</p>')
        with st.form("fu"):
            ans = [st.text_input(q, key=f"q{i}") for i, q in enumerate(pend["questions"])]
            ok = st.form_submit_button("Continue diagnosis", type="primary")
        if ok: run(pend["crop"], pend["text"], pend["image"], [{"q": q, "a": a} for q, a in zip(pend["questions"], ans) if a.strip()])
        st.button("Start over", on_click=lambda: st.session_state.update(pending=None))
        return
    tab_t, tab_i = st.tabs([":material/edit_note: Describe in words", ":material/photo_camera: Upload a plant photo"])
    with tab_t:
        with st.form("text"):
            crop = st.text_input("Crop name", placeholder="e.g. Tomato")
            sym = st.text_area("Symptoms", placeholder="What do you see on the leaves, stems or fruit? Where did it start?", height=120)
            extra = st.text_area("Additional information (optional)", placeholder="Recent weather, how fast it is spreading, anything you have already tried…", height=80)
            submitted = st.form_submit_button("Diagnose", type="primary", icon=":material/biotech:")
        if submitted:
            if not crop.strip() or not sym.strip(): st.warning("Enter the crop name and the symptoms you can see.")
            else: run(crop.strip(), f"{sym}\n{extra}".strip(), None)
    with tab_i:
        with st.container(border=True):
            crop = st.text_input("Crop name (optional, helps accuracy)", key="icrop", placeholder="e.g. Rice")
            f = st.file_uploader("Photograph of the affected plant or leaf", type=["jpg", "jpeg", "png", "webp"])
            note = st.text_input("Anything else we should know? (optional)", key="inote")
            if f: st.image(f, width=320)
            clicked = st.button("Diagnose from photo", type="primary", icon=":material/biotech:")
        if clicked:
            if not f: st.warning("Upload a photo first.")
            else: run(crop.strip(), note, (f.getvalue(), f.type or "image/jpeg"))

# ------------------------------------------------------------------ RESULTS
def confirm(did, disease_id): db.confirm_diagnosis(did, disease_id); st.session_state.page = "plan"

def results():
    d = current()
    if not d: return
    title(f"{d['crop'].title()} diagnosis", f"{fmt_date(d['created'])} · scores are indicative confidence scores, not verified probabilities.")
    obs = d["observations"]
    if obs.get("summary"): card(esc(obs["summary"]), "sage")
    if d["predictions"][0]["sparse_evidence"]: st.warning("Evidence is limited, so confidence is capped. A clearer photo or more detail would help.")
    if d["image_path"] and Path(d["image_path"]).exists(): st.image(d["image_path"], width=240, caption="Submitted photo")
    st.markdown('<div class="pg-sub">Compare the evidence, then confirm the diagnosis that best matches your crop. The treatment plan and recovery tracking follow the one you confirm.</div>', unsafe_allow_html=True)
    for i, p in enumerate(d["predictions"]):
        is_conf = d.get("confirmed_id") == p["id"]
        label = "Most likely diagnosis" if i == 0 else f"Alternative {i}"
        right = ring(p["score"]) if i == 0 else f'<div class="score">{p["score"]}%</div>'
        bar = "" if i == 0 else f'<div class="bar" style="margin-top:.5rem"><div style="width:{p["score"]}%"></div></div>'
        st.markdown(
            f'<div class="card dx {"primary lead" if i == 0 else ""}"><div class="band"><span>{label}</span><span>{"Confirmed by you" if is_conf else "Indicative confidence"}</span></div><div class="body">'
            f'<div class="top"><h3>{esc(p["disease"])}</h3>{right}</div>{bar}'
            f'<p style="margin:.8rem 0 0">{esc(p.get("why", ""))}</p>'
            f'<div class="ev"><div><h4>Matching symptoms</h4>{pills(p["matched"], "ok")}</div><div><h4>Missing evidence</h4>{pills(p["missing"], "miss")}</div><div><h4>Conflicting evidence</h4>{pills(p["contradicting"], "bad")}</div></div>'
            f'<div class="muted" style="margin-top:.6rem">Sources: {" · ".join(esc(s["name"]) for s in p["sources"])}</div></div></div>', unsafe_allow_html=True)
        st.button(f"Confirm: {p['disease']}", key=f"conf{i}", type="primary" if i == 0 else "secondary", on_click=confirm, args=(d["id"], p["id"]), icon=":material/check_circle:")
    st.caption("None of these fit? Add more detail or a clearer photo in a new diagnosis.")

# ------------------------------------------------------------------ TREATMENT PLAN
def plan():
    d = current()
    if not d: return
    ch = db.chosen(d); confirmed = d.get("confirmed_id") == ch["id"]
    t = plan_for(ch["id"], None if confirmed else d["predictions"])
    title("Treatment plan", f"{'Confirmed' if confirmed else 'Most likely'} diagnosis: <b>{esc(t['disease'])}</b> · {esc(d['crop']).title()}")
    if not confirmed:
        st.info("You haven't confirmed a diagnosis yet. This plan is for the most likely one.")
        st.button("Review and confirm diagnosis", on_click=go_to, args=("results",))
    elif ch["score"] < 40: st.warning("This diagnosis had a low indicative score. If the crop does not improve, reassess it with a follow-up.")
    for c in t["cautions"]: card(f'<b>Check before acting.</b> {esc(c)}', "warn")
    card(f'<h3>{icon("leaf")} About {esc(t["disease"])}</h3><p>{esc(t["about"])}</p><p><b>What favours it:</b> {esc(t["favoured"])}</p>', "lead")
    card(f'<h3>{icon("search")} Confirm first</h3><p class="muted">Check these before you act, especially before spraying.</p>{ul(t["confirm"])}', "warn")
    card(f'<h3>{icon("alert")} Immediate actions</h3>{ul(t["immediate"])}', "lead")
    card(f'<h3>{icon("list")} Treatment recommendations</h3><div class="sub">Manage in the field</div>{ul(t["cultural"])}'
         f'<div class="sub">Treatment options</div><p class="muted">Active ingredients only. No rates are given because they depend on the product label and local rules.</p>{ul(t["options"])}', "lead")
    card(f'<h3>{icon("shield")} Prevention</h3>{ul(t["prevention"])}', "lead")
    st.markdown(f'<div class="grid3"><div class="card"><h3>{icon("ban")} Avoid</h3>{ul(t["avoid"])}</div><div class="card"><h3>{icon("eye")} Monitor for 2 weeks</h3>{ul(t["monitor"])}</div>'
                f'<div class="card alert"><h3>{icon("help")} Get expert help if</h3>{ul(t["escalate"])}</div></div><div style="height:1rem"></div>', unsafe_allow_html=True)
    st.info(t["note"])
    card('<h3>Sources</h3><p class="muted">Reference institutions this knowledge base entry draws on.</p>' + "".join(f'<div><a href="{esc(s["url"])}" target="_blank">{esc(s["name"])}</a></div>' for s in t["sources"]))
    c1, c2, _ = st.columns([1.2, 1, 2])
    c1.button("Start recovery tracking", type="primary", on_click=go_to, args=("recovery",), icon=":material/trending_up:")
    c2.button("Back to diagnosis", on_click=go_to, args=("results",))

# ------------------------------------------------------------------ RECOVERY
def timeline_chart(fu):
    fig = pgo.Figure()
    for y0, y1, c in ((0.5, 1.5, "rgba(42,125,82,.12)"), (-0.5, 0.5, "rgba(169,129,42,.12)"), (-1.5, -0.5, "rgba(181,72,58,.12)")):
        fig.add_hrect(y0=y0, y1=y1, fillcolor=c, line_width=0)
    fig.add_trace(pgo.Scatter(x=[f["created"] for f in fu], y=[STATUS_Y[f["status"]] for f in fu], mode="lines+markers", line=dict(color="#1D4D38", width=3, shape="spline", smoothing=.4),
        marker=dict(size=14, color=[STATUS[f["status"]][0] for f in fu], line=dict(color="#fff", width=2)), text=[f["status"] for f in fu], hovertemplate="%{x|%d %b %Y}<br>%{text}<extra></extra>"))
    fig.update_layout(height=250, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(255,255,255,.97)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False, font=dict(family="Public Sans", color="#1b2a22"),
        yaxis=dict(tickvals=[-1, 0, 1], ticktext=["Worsening", "No change", "Improving"], range=[-1.5, 1.5], gridcolor="rgba(0,0,0,0)"), xaxis=dict(gridcolor="rgba(0,0,0,.06)"))
    st.plotly_chart(fig, use_container_width=True)

def recovery_page():
    d = current()
    if not d: return
    fu = db.get_followups(d["id"]); ch = db.chosen(d); t = plan_for(ch["id"])
    title(f"{d['crop'].title()} recovery", f"{'Confirmed' if d.get('confirmed_id') else 'Initial'} diagnosis: <b>{esc(ch['disease'])}</b> · {fmt_date(d['created'])}")
    card(f'<h3>{icon("shield")} Treatment you are following</h3>{ul(t["immediate"][:3])}', "lead")
    st.button("Open full treatment plan", on_click=go_to, args=("plan",))
    st.markdown('<div class="sec-h">Initial vs latest observation</div>', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        with st.container(border=True):
            st.markdown(f'<div class="serif" style="font-size:1.1rem;color:#12382A">Initial · {fmt_date(d["created"])}</div><div style="margin:.5rem 0">{pills(d["observations"]["symptoms"])}</div>', unsafe_allow_html=True)
            if d["image_path"] and Path(d["image_path"]).exists(): st.image(d["image_path"], use_container_width=True)
    with b:
        with st.container(border=True):
            if fu:
                l = fu[-1]
                st.markdown(f'<div class="serif" style="font-size:1.1rem;color:#12382A">Latest · {fmt_date(l["created"])}</div><div style="margin:.5rem 0">{status_badge(l["status"])}</div><p>{esc(l["reasoning"])}</p>', unsafe_allow_html=True)
                if l["image_path"] and Path(l["image_path"]).exists(): st.image(l["image_path"], use_container_width=True)
            else:
                st.markdown(f'<div class="empty">{icon("leaf", 30)}<p>No follow-ups yet. After a few days of treatment, add a new photo or description below and Crop Doctor will compare it with the first observation.</p></div>', unsafe_allow_html=True)
    if fu:
        st.markdown('<div class="sec-h">Recovery progress</div>', unsafe_allow_html=True)
        timeline_chart(fu)
        st.markdown('<div class="sec-h">Assessment history</div>', unsafe_allow_html=True)
        for f in reversed(fu):
            with st.container(border=True):
                c1, c2 = st.columns([1, 3])
                with c1:
                    if f["image_path"] and Path(f["image_path"]).exists(): st.image(f["image_path"], use_container_width=True)
                with c2:
                    st.markdown(f'<div class="serif" style="font-size:1.05rem;color:#12382A">{fmt_date(f["created"])}</div>{status_badge(f["status"])}<p style="margin-top:.6rem">{esc(f["reasoning"])}</p>{ul(f["next_steps"])}'
                        + (f'<div class="sub">Reassessed possibilities</div>{alt_pills(f["alternatives"])}' if f["alternatives"] else "")
                        + (f'<p class="muted">Your note: {esc(f["note"])}</p>' if f["note"] else ""), unsafe_allow_html=True)
    st.markdown('<div class="sec-h">Add a follow-up</div>', unsafe_allow_html=True)
    with st.form("follow", clear_on_submit=True):
        img = st.file_uploader("New photo", type=["jpg", "jpeg", "png", "webp"])
        note = st.text_area("How does the crop look now?", placeholder="Describe changes since the last observation.")
        submitted = st.form_submit_button("Assess recovery", type="primary", icon=":material/trending_up:")
    if submitted:
        if not img and not note.strip(): st.warning("Add a photo or a description.")
        else:
            with st.spinner("Comparing with earlier observations…"):
                try:
                    data = (img.getvalue(), img.type or "image/jpeg") if img else None
                    r, alts = recovery.assess(d, data, note)
                    db.save_followup(d["id"], db.save_image(*data) if data else None, note, r["status"], r["reasoning"], r["next_steps"], alts)
                    st.rerun()
                except LLMError as e: st.error(str(e))
                except Exception as e: st.error(f"Could not save the follow-up: {str(e)[:200]}")
    st.caption("Improvement in appearance does not confirm the disease is gone. Keep monitoring.")

# ------------------------------------------------------------------ HISTORY
def history():
    title("Diagnosis history", "Open a record to see its full diagnosis and recovery timeline.")
    rows = db.list_diagnoses()
    if not rows:
        empty("No diagnoses saved yet. Your records will appear here after your first diagnosis.", "New diagnosis", "new", "search"); return
    for r in rows:
        p = db.chosen(r)
        with st.container(border=True):
            c0, c1, c2 = st.columns([1, 3, 2])
            with c0:
                if r["image_path"] and Path(r["image_path"]).exists(): st.image(r["image_path"], use_container_width=True)
            with c1:
                st.markdown(f'<div class="serif" style="font-size:1.25rem;color:#12382A">{esc(r["crop"]).title()} · {esc(p["disease"])}</div>'
                            f'<div class="muted" style="margin:.2rem 0 .5rem">{fmt_date(r["created"])} · indicative confidence {p["score"]}%</div>{status_badge(r["status"])}', unsafe_allow_html=True)
            with c2:
                st.button("Open diagnosis", key=f"d{r['id']}", on_click=open_record, args=(r["id"], "results"), use_container_width=True)
                st.button("Open recovery", key=f"r{r['id']}", on_click=open_record, args=(r["id"], "recovery"), use_container_width=True)

# ------------------------------------------------------------------ router
st.session_state.setdefault("page", "home")
page = st.session_state.page
css(page); nav(page)
{"home": home, "new": new_diagnosis, "results": results, "plan": plan, "recovery": recovery_page, "history": history}[page]()
if st.session_state.get("credit"): st.markdown(f'<div class="credit">{esc(st.session_state.credit)}</div>', unsafe_allow_html=True)
