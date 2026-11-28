# External validation (second dataset) and calibration

Goal: find out how the models behave on photos they have never seen, from a different camera and population, and measure two things that need real photos: the false-reject rate of the "not a retina photo" check and a sensible setting for the "uncertain" rule.

## 1. Get the data
1. IDRiD (Indian Diabetic Retinopathy Image Dataset) is on IEEE DataPort. Create a free account and download **"B. Disease Grading"** (photos plus label CSV files). Check the licence and citation request on the dataset page.
2. Unzip it. You need the folder with the photos (names like `IDRiD_001.jpg`) and the label CSV(s). The training and test label files can be run separately; the models never saw any IDRiD photo, so all 516 can be used.
3. Do not copy the photos into the repository.

## 2. Set up (Google Colab, GPU not needed)
```
!git clone https://github.com/YOUR-USERNAME/dr-screening.git
%cd dr-screening
!pip install -q torch torchvision grad-cam opencv-python-headless pillow numpy
```
Upload or copy the two model files to `backend/models/` if they are not in the clone.

## 3. Run
IDRiD (adjust the paths and the column names if the CSV header differs):
```
!python tools/evaluate_external.py --images "/content/IDRiD/images" --labels "/content/IDRiD/labels.csv" \
    --id-col "Image name" --label-col "Retinopathy grade" --out idrid_report.json
```
APTOS photos (all genuine retina photos, so the photo check should reject about 0%). Use the Kaggle download from your training notebook:
```
!python tools/evaluate_external.py --images "<APTOS>/train_images" --labels "<APTOS>/train.csv" --limit 500 --out aptos_check.json
```
Add `--limit 20` first to test quickly.

## 4. Read the report
- **Sensitivity and specificity with 95% intervals** at several thresholds. Compare with the APTOS figures in `docs/MODEL_CARD.md`. A big drop is an honest finding, not a failure.
- **"Photo check wrongly rejected ..."** should be about 0%. If it is above 1%, loosen the rules in `backend/quality.py` or set `PHOTO_CHECK=off` until fixed.
- **"Uncertain rule flagged ..."** and the suggested `MODEL_DISAGREEMENT_MAX` and `MIN_TOP_PROBABILITY` for about 10% flagged. Set them as environment variables on the server.

## 5. Record the results
Paste the table and the dates into the "External validation" section of `docs/MODEL_CARD.md` and the README, with the dataset name, licence and citation. Report the numbers even if they are worse than on APTOS.
