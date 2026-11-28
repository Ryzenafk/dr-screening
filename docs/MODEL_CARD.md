# Model card: DrishtiScreen DR screening models (v0.2, November 2026)

## Summary
Two image classifiers that read a colour retina (fundus) photo and estimate the stage of diabetic retinopathy (DR). The service turns their output into a severity grade, a "referral recommended" flag and a heatmap. It is a **screening aid for a student prototype**, not a medical device.

## Intended use
- Help a health worker decide which people with diabetes should be sent to an eye specialist, in places where specialists are scarce.
- Demonstration and research. A qualified doctor must confirm every result.

## Out of scope
- Diagnosis, treatment decisions, or any use without doctor review.
- Photos from phone cameras without a fundus adapter, fluorescein or black-and-white images, children, other eye diseases, or any population or camera not represented in the training data.

## Models
| | Model A | Model B |
|---|---|---|
| Architecture | EfficientNet-B0 (ImageNet start) | EfficientNet-B0 (ImageNet start) |
| Input | photo resized to 224 px | black border cropped, 320 px, contrast enhanced (Ben Graham method) |
| Training | class-weighted loss, 8 epochs | class-weighted loss, 8 epochs |

The two models' class probabilities are averaged. **Referable DR** means grade Moderate or higher. The service flags referral when P(Moderate) + P(Severe) + P(Proliferative) is **0.10 or higher**. The low threshold is deliberate: it favours finding disease over avoiding false alarms.

## Data
- **APTOS 2019 Blindness Detection** (Kaggle): 3,662 labelled photos, grades 0 to 4 (No DR, Mild, Moderate, Severe, Proliferative).
- Stratified random split (seed 42): 80% training, 10% validation (used to pick the best epoch), 10% test.
- The data is not included in this repository and remains subject to the competition rules.
- No demographic information (age, sex, region) is available, so performance across groups has not been checked.

## Performance on held-out photos from the same dataset
Validation and test photos pooled: 733 photos, 298 referable and 435 not referable. Two-model ensemble, threshold 0.10.

| Measure | Result | 95% interval (Wilson) |
|---|---|---|
| Sensitivity for referable DR | 297 of 298 (99.7%) | 98.1% to 99.9% |
| Specificity | 378 of 435 (86.9%) | 83.4% to 89.7% |
| Five-class accuracy | 83.2% | not computed |
| Quadratic weighted kappa | 0.893 | not computed |

**Read these numbers with care.** The best epoch and the referral threshold were chosen using the same held-out photos, so the figures are likely to be optimistic. All photos come from one dataset, so this says little about other cameras or hospitals. Mild and Proliferative grades are the weakest classes.

## External validation
**Not done yet.** The plan is to run `tools/evaluate_external.py` on IDRiD (Indian Diabetic Retinopathy Image Dataset, 516 graded photos from an Indian population, published under a Creative Commons Attribution licence; check the current terms on the dataset page). Steps are in `docs/EXTERNAL_VALIDATION.md`. Results will be added here. Until then, treat the figures above as upper bounds.

## Heatmap
Grad-CAM from model B. It shows where the network paid attention, not where a lesion is. In a small visual check the heatmap sometimes concentrated on the edge of the image instead of lesions, which is a known weakness of this preprocessing. Do not present it as a lesion detector.

## Photo check and uncertainty rules (added in v0.2)
- **Not a retina photo:** simple colour and shape rules reject images that are clearly not colour retina photos (documents, faces, landscapes, black images). The server then returns an error instead of a grade. The rules were tested only on synthetic images, so their false-reject rate on real retina photos is unmeasured. `tools/evaluate_external.py` reports it.
- **Uncertain result:** the result is marked uncertain when the two models disagree strongly (total variation distance above 0.5) or the top class has less than 45% probability. In that case the tool does not say "no referable retinopathy"; it asks for a doctor review. These thresholds are starting values and need calibration.

## Risks and mitigations
| Risk | Mitigation in the prototype |
|---|---|
| Missed disease (false negative) | Low referral threshold; uncertainty flag; disclaimer on every result |
| Unnecessary referral (false positive) | Accepted cost of the low threshold; doctor confirms |
| People trusting the tool too much | Prominent "screening aid" wording; doctor sign-off box on the report |
| Photos from other cameras or poor photos | Photo check and uncertainty rules; not yet validated |
| Patient privacy | Photos are not stored; saved records are limited to the account that created them; see `frontend/privacy.html` |

## Maintainers
Student project team for Smart India Hackathon 2026 (SIH26038). Contact: _add team contact here_.
