# DrishtiScreen

A prototype screening aid for **diabetic retinopathy (DR)**. A health worker uploads a retina (fundus) photo. The tool estimates a severity grade, says whether the person should be **referred to an eye specialist**, and shows a **Grad-CAM heatmap** of the areas the model paid most attention to.

Built for **Smart India Hackathon 2026**, problem statement **SIH26038**: *Explainable AI for Diabetic Retinopathy Screening in Rural India*.

> **This is a prototype, not a medical device.** It has not been clinically validated or tested on other cameras or hospitals. A qualified doctor must confirm every result.

Team: _add your team name here_

## What it does

- Reads one retina photo and returns a grade: **No DR, Mild, Moderate, Severe, Proliferative**.
- Flags **referral recommended** when the combined chance of Moderate, Severe or Proliferative disease is **10% or higher**.
- Shows a **Grad-CAM heatmap** (indicative only).
- Health workers can **log in, save results and see their own history** (accounts and records use Supabase).
- The web app is available in **English, Hindi and Marathi** and follows a plain, institutional design (information pages are English only for now).
- Rejects photos that are clearly not colour retina photos, and marks a result **uncertain** (asking for a doctor review) when the two models disagree or are not confident.
- Photos are analysed in memory and **are not stored**.

## How it works

```
Browser (static HTML/CSS/JS, frontend/)
   |-- POST /predict (retina photo) --> FastAPI backend (backend/)
   |                                      two EfficientNet-B0 models, probabilities averaged
   |                                      Grad-CAM heatmap from the 320 px model
   |<-- grade, probabilities, referable flag, heatmap
   |
   |-- login, save, history ----------> Supabase (Auth + Postgres with row-level security)
```

## Results (honest summary)

Measured on photos held out from training (validation and test splits of **APTOS 2019**, 733 photos, 298 of them referable):

| Measure | Result |
|---|---|
| Referable-DR sensitivity (ensemble, threshold 0.10) | about 99.7% (297 of 298 found) |
| Referable-DR specificity | about 87% (about 13 in 100 other photos flagged unnecessarily) |
| Five-class grading, quadratic weighted kappa | about 0.89 |

See `docs/MODEL_CARD.md` for intervals, risks and the validation plan.

**Limits.** One public dataset only, with a single data split. The referral threshold and the best training epoch were chosen on the same held-out photos, so real-world performance is likely to be lower. Mild and Proliferative grades are the weakest. Not tested on other cameras, hospitals or patient groups. The heatmap sometimes highlights the edge of the image rather than a lesion.

## Project structure

```
backend/            FastAPI server and model code
  main.py           /health and /predict endpoints
  inference.py      preprocessing, two-model ensemble, Grad-CAM
  quality.py        "not a retina photo" check and uncertainty rules
  security.py       Supabase login check and rate limiter
  models/           model_weighted.pt and model_320.pt
frontend/           static site (no build step)
  site.js, site.css, i18n.js, config.js
  home*.html, results*.html, history*.html, login*.html, about/how/privacy/disclaimer.html
  make_demo.py      builds the demo/ photo folder from held-out test images
notebooks/          Colab notebook used to train and evaluate the models
tools/              evaluate_external.py: metrics with confidence intervals on another dataset
tests/              automated tests for the backend and the metric helpers
docs/               MODEL_CARD.md and EXTERNAL_VALIDATION.md
supabase_setup.sql  creates the screenings table and row-level security rules
```

## Run it locally (Windows PowerShell)

Requirements: Python 3.10 to 3.12, and a Supabase project (free).

1. **Supabase.** Create a project, run `supabase_setup.sql` in the SQL editor, turn off "Confirm email" for demos, and put the project URL and the publishable (anon) key in `frontend/config.js`. Never put a `service_role` or secret key in that file.
2. **Backend.**
   ```
   cd backend
   python -m venv ..\.venv
   ..\.venv\Scripts\activate
   pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
   pip install -r requirements.txt
   python -m uvicorn main:app --reload
   ```
   Open http://127.0.0.1:8000/docs to test `/predict`.
3. **Frontend** (a second terminal).
   ```
   cd frontend
   python -m http.server 5173
   ```
   Open http://127.0.0.1:5173/login.html, create an account (or log in), and run a screening.
4. **Demo photos (optional).** `frontend/make_demo.py` picks one held-out photo per grade from `test_ids.csv` and writes `frontend/demo/`. Demo photos are not committed to this repository.

## Security and settings

`/predict` can require a Supabase login and is rate limited. All settings are environment variables:

| Variable | Meaning | Default |
|---|---|---|
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Turn on login checking (the publishable key is enough) | off for local development |
| `REQUIRE_AUTH=1` | Refuse to start if login checking cannot be enabled | off |
| `ALLOWED_ORIGINS` | Comma-separated website addresses allowed to call the API | localhost only |
| `RATE_LIMIT`, `RATE_WINDOW` | Requests per user per window (seconds) | 20 per 60 |
| `TRUST_PROXY=1` | Read the client address from `X-Forwarded-For` (only behind a trusted proxy) | off |
| `PHOTO_CHECK=off` | Switch off the "not a retina photo" rejection | on |
| `REFERABLE_THRESHOLD`, `MODEL_DISAGREEMENT_MAX`, `MIN_TOP_PROBABILITY` | Decision thresholds | 0.10, 0.5, 0.45 |

When deploying, set `REQUIRE_AUTH=1`, `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `ALLOWED_ORIGINS`.

## Tests

```
pip install -r backend/requirements-dev.txt
python -m pytest
```

The API tests use a fake model, so they run without PyTorch. The photo-check rules were only tested on synthetic images; calibrate them on real photos with `tools/evaluate_external.py` (see `docs/EXTERNAL_VALIDATION.md`).

## Training

The models were trained in Google Colab (see `notebooks/`). Two EfficientNet-B0 networks start from ImageNet weights:

1. 224 px images with class weights.
2. 320 px images, black border cropped and contrast enhanced (Ben Graham method).

Their probabilities are averaged. The dataset is not included in this repository.

## Privacy

Saved screenings contain only the details typed in the form (optional patient ID, name and age), the eye, the result and a consent tick, linked to the account that saved them. Retina photos and heatmaps are not stored. Row-level security limits each account to its own rows. Use dummy patient data for demonstrations. See `frontend/privacy.html`.

## Credits and data

- Training data: **APTOS 2019 Blindness Detection** (Kaggle competition). The data is not redistributed here and remains subject to the competition rules.
- EfficientNet-B0 via torchvision, Grad-CAM via the `grad-cam` package, backend with FastAPI, accounts and storage with Supabase.

## Disclaimer

DrishtiScreen is a screening aid. It does not diagnose disease or give medical advice. If a person has sudden loss of vision, eye pain, a curtain or shadow over their sight, or sudden new floaters or flashes of light, they need to see a doctor urgently.
