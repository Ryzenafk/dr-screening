"""FastAPI backend for diabetic retinopathy screening.

Run:  uvicorn main:app --reload
Docs: http://127.0.0.1:8000/docs

Environment variables (all optional for local development):
  ALLOWED_ORIGINS    comma-separated website addresses allowed to call this API
  SUPABASE_URL, SUPABASE_ANON_KEY   turn on login checking (the publishable key is enough)
  REQUIRE_AUTH=1     refuse to start unless login checking can be enabled
  RATE_LIMIT, RATE_WINDOW           requests allowed per window per user (default 20 per 60 s)
  TRUST_PROXY=1      use X-Forwarded-For for the client address (only behind a trusted proxy)
  PHOTO_CHECK=off    switch off the "not a retina photo" rejection
  SERVE_FRONTEND=1   also serve the website from ../frontend (or a folder path), so one address serves site and API
  ALLOW_DEMO_PHOTOS=1  let the served website expose its demo/ photos (off by default)
  REFERABLE_THRESHOLD, MODEL_DISAGREEMENT_MAX, MIN_TOP_PROBABILITY   decision thresholds
"""
import io
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel

import security
from inference import REFERABLE_THRESHOLD, Screener

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_TYPES = {"image/jpeg", "image/png"}

DISCLAIMER = (
    "This is a screening aid, not a diagnosis. A qualified doctor must confirm any result. "
    "The heatmap is indicative only and may highlight regions that are not lesions."
)

DEFAULT_ORIGINS = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173"
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]

state = {}
predict_lock = threading.Lock()  # Grad-CAM registers hooks, so run one prediction at a time
limiter = security.RateLimiter(int(os.getenv("RATE_LIMIT", "20")), int(os.getenv("RATE_WINDOW", "60")))


@asynccontextmanager
async def lifespan(app: FastAPI):
    security.check_config()
    state["screener"] = Screener()  # load both models once at startup
    yield
    state.clear()


app = FastAPI(title="DR Screening API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


class PredictionResponse(BaseModel):
    grade: int
    grade_name: str
    probabilities: dict[str, float]
    referable_probability: float
    referable: bool
    threshold: float
    uncertain: bool = False
    reasons: list[str] = []
    agreement: float = 1.0
    heatmap: str  # base64 PNG data URL
    disclaimer: str


def client_key(request: Request) -> str:
    if os.getenv("TRUST_PROXY", "").lower() in ("1", "true", "yes"):
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.get("/health")
def health():
    return {"status": "ok", "models_loaded": "screener" in state, "threshold": REFERABLE_THRESHOLD, "login_required": security.auth_enabled()}


@app.post("/predict", response_model=PredictionResponse)
def predict(request: Request, file: UploadFile = File(...)):
    try:
        user_id = security.authenticate(request.headers.get("authorization"))
    except security.AuthError:
        raise HTTPException(status_code=401, detail="unauthorized")
    except security.AuthUnavailable:
        raise HTTPException(status_code=503, detail="login_service_unavailable")

    wait = limiter.hit(user_id or client_key(request))
    if wait:
        raise HTTPException(status_code=429, detail="rate_limited", headers={"Retry-After": str(wait)})

    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Only JPEG and PNG images are supported.")

    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image is larger than 10 MB.")

    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="The file is not a valid image.")

    try:
        with predict_lock:
            result = state["screener"].predict(image)
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err))

    result["disclaimer"] = DISCLAIMER
    return result


# ---- optional: serve the website from the same address (one tunnel or one server for everything) ----
_site = os.getenv("SERVE_FRONTEND", "").strip()
if _site:
    site_dir = Path(__file__).resolve().parent.parent / "frontend" if _site.lower() in ("1", "true", "yes") else Path(_site)
    if site_dir.is_dir():
        if os.getenv("ALLOW_DEMO_PHOTOS", "").lower() not in ("1", "true", "yes"):
            @app.middleware("http")
            async def hide_demo_photos(request: Request, call_next):
                # The APTOS demo photos must not be redistributed from a public address.
                if request.url.path.startswith("/demo"):
                    return PlainTextResponse("Not found", status_code=404)
                return await call_next(request)

        app.mount("/", StaticFiles(directory=str(site_dir), html=True), name="site")  # keep last: API routes win
