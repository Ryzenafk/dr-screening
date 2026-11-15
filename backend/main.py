"""FastAPI backend for diabetic retinopathy screening.

Run:  uvicorn main:app --reload
Docs: http://127.0.0.1:8000/docs
"""
import io
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel

from inference import REFERABLE_THRESHOLD, Screener

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_TYPES = {"image/jpeg", "image/png"}

DISCLAIMER = (
    "This is a screening aid, not a diagnosis. A qualified doctor must confirm any result. "
    "The heatmap is indicative only and may highlight regions that are not lesions."
)

state = {}
predict_lock = threading.Lock()  # Grad-CAM registers hooks, so run one prediction at a time


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["screener"] = Screener()  # load both models once at startup
    yield
    state.clear()


app = FastAPI(title="DR Screening API", version="0.1.0", lifespan=lifespan)

# Allow the frontend (running on another port during development) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictionResponse(BaseModel):
    grade: int
    grade_name: str
    probabilities: dict[str, float]
    referable_probability: float
    referable: bool
    threshold: float
    heatmap: str  # base64 PNG data URL
    disclaimer: str


@app.get("/health")
def health():
    return {"status": "ok", "models_loaded": "screener" in state, "threshold": REFERABLE_THRESHOLD}


@app.post("/predict", response_model=PredictionResponse)
def predict(file: UploadFile = File(...)):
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
