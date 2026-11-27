"""All LLM calls (Groq). The LLM extracts observations, asks questions, and explains evidence;
it never assigns confidence percentages or invents treatments."""
import base64, json, os, re
from dotenv import load_dotenv
load_dotenv()

class LLMError(Exception): pass

_CLIENT = None

def _client():
    global _CLIENT
    if _CLIENT is not None: return _CLIENT
    key = (os.getenv("GROQ_API_KEY") or "").strip().strip('"').strip("'")
    if not key or "your_groq" in key:
        raise LLMError("GROQ_API_KEY is missing. Copy .env.example to .env and add your key.")
    from groq import Groq
    _CLIENT = Groq(api_key=key)
    return _CLIENT

def _parse(text):
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    text = re.sub(r"^```(?:json)?|```$", "", (text or "").strip()).strip()
    try: return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m: return json.loads(m.group(0))
        raise

def _call(prompt, images=()):
    text_model = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
    vision_model = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
    content = [{"type": "text", "text": prompt + "\nRespond with a single valid JSON object only, no other text."}]
    for b, m in images:
        content.append({"type": "image_url", "image_url": {"url": f"data:{m};base64,{base64.b64encode(b).decode()}"}})
    msgs = [{"role": "user", "content": content if images else content[0]["text"]}]
    model = vision_model if images else text_model
    attempts = [dict(response_format={"type": "json_object"}, reasoning_format="hidden"), dict(), dict()]
    last = None
    for extra in attempts:
        try:
            r = _client().chat.completions.create(model=model, messages=msgs, temperature=0.2, max_tokens=4096, **extra)
            return _parse(r.choices[0].message.content)
        except LLMError: raise
        except json.JSONDecodeError as e: last = e                      # retry once more
        except Exception as e:
            if "model_not_found" in str(e):
                raise LLMError("That Groq model is not available to your account. Open console.groq.com/docs/models, pick a current model "
                               "(vision-capable for photos) and set GROQ_MODEL / GROQ_VISION_MODEL in your .env, then restart the app.")
            if any(k in str(e) for k in ("401", "invalid_api_key", "Invalid API Key")):
                raise LLMError("Groq rejected the API key. Check GROQ_API_KEY in your .env.")
            last = e
    if isinstance(last, json.JSONDecodeError): raise LLMError("The AI returned an unreadable response. Please try again.")
    raise LLMError(f"Groq request failed: {str(last)[:250]}")

def extract_observations(crop, text, vocab, image=None, qa=None):
    """Returns {crop, symptoms:[vocab keys], observations:[plain text], questions:[<=3]}."""
    prompt = f"""You are an agronomy assistant. Extract only what is stated or clearly visible.
Crop given by farmer: {crop or 'unknown'}
Farmer description: {text or 'none'}
Follow-up answers so far: {json.dumps(qa or [])}
{'An image of the affected plant is attached; analyse spots, discolouration, lesions and damage patterns.' if image else ''}
Allowed symptom keys (use ONLY these): {json.dumps(list(vocab))}
Return JSON: {{"crop": str (identified crop, lower case), "symptoms": [keys present], "observations": [short plain-language findings],
"questions": [up to 3 questions ONLY if the answer would meaningfully change the diagnosis; ask about weather only if relevant to a suspected disease; [] if the information is sufficient or an image already shows it]}}"""
    r = _call(prompt, [image] if image else [])
    r["symptoms"] = [s for s in r.get("symptoms", []) if s in vocab]
    r["questions"] = [q for q in r.get("questions", []) if isinstance(q, str)][:3]
    return r

def explain(crop, observations, scored):
    """Write reasoning for already-scored predictions. Must not change ranking or numbers."""
    prompt = f"""Explain these crop disease predictions to a farmer in plain language. Do NOT change ranks or scores and do not add diseases.
Crop: {crop}. Observations: {json.dumps(observations)}.
Scored predictions: {json.dumps([{k: p[k] for k in ('disease','score','matched','missing','contradicting','crop_match','sparse_evidence')} for p in scored])}
Return JSON: {{"summary": one-sentence overview (mention uncertainty if evidence is sparse), "reasons": [{{"disease": name, "why": 1-2 sentences using matched/missing/contradicting evidence}}]}}"""
    return _call(prompt)

def compare_recovery(crop, disease, initial_obs, note, vocab, before=None, after=None):
    prompt = f"""Compare plant condition over time for crop {crop}, diagnosed as {disease}.
Initial observations: {json.dumps(initial_obs)}. {'First image = original photo, second = new photo.' if before and after else ''}
Farmer's update: {note or 'none'}
Judge visible symptom changes and the farmer's report. Do NOT claim the disease is eliminated.
Allowed symptom keys for current state: {json.dumps(list(vocab))}
Return JSON: {{"status": one of "IMPROVING","NO SIGNIFICANT CHANGE","WORSENING", "reasoning": 2-3 sentences, "current_symptoms": [keys],
"next_steps": [2-4 practical steps; if WORSENING include recommending expert consultation]}}"""
    imgs = [i for i in (before, after) if i]
    r = _call(prompt, imgs)
    if r.get("status") not in ("IMPROVING", "NO SIGNIFICANT CHANGE", "WORSENING"): r["status"] = "NO SIGNIFICANT CHANGE"
    r["current_symptoms"] = [s for s in r.get("current_symptoms", []) if s in vocab]
    return r
