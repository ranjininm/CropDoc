# Crop Doctor
1. `pip install -r requirements.txt`
2. `cp .env.example .env` and add your Groq API key
3. `streamlit run app.py`

Backgrounds: photos download once on first run into assets/photos (see data/backgrounds.json); drop your own assets/photos/<page>.jpg to override. Pages: home, new, results, plan, recovery, history.
Knowledge base: `data/diseases.json` (starter set of 8 diseases). Have an agronomist verify entries and sources before real-world use.
Scoring parameters: `modules/scoring.py` (`PARAMS`), isolated for calibration against labelled data.
