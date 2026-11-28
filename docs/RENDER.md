# Deploying on Render (free web service, one address for the site and the API)

Render builds the `Dockerfile` in the repository root and serves the website and the screening server from one address, for example `https://drishtiscreen.onrender.com`.

**Be aware.** The free Render web service has 512 MB of memory and sleeps when idle (check the current limits on Render's pricing page). PyTorch with two models may not fit in 512 MB; this has not been measured. The code was made lighter for this (heatmap without a backward pass, one CPU thread, no matplotlib or scikit-learn). If the service restarts or shows "Out of memory" in its logs, use the tunnel in `docs/PUBLIC_DEMO.md` instead.

## Before you start
1. Check the light heatmap matches Grad-CAM (laptop, virtual environment active, once):
   ```
   python tools\check_cam.py --images "PATH\TO\APTOS\train_images" --limit 5
   ```
   The average difference should be below about 0.02.
2. Make sure the repository on GitHub contains the model files:
   ```
   git ls-files backend/models
   ```
   It must list `model_320.pt` and `model_weighted.pt`.
3. Commit and push everything: `git add .`, `git commit -m "Render deploy"`, `git push`.

## On Render
1. render.com, **New, Web Service**, connect the GitHub repository.
2. **Language / Runtime: Docker.** Branch `main`. Instance type **Free**. Leave "Dockerfile path" as `./Dockerfile` and the root directory empty.
3. **Environment variables:**

| Name | Value |
|---|---|
| `SUPABASE_URL` | your project URL |
| `SUPABASE_ANON_KEY` | your publishable key (never the secret or service_role key) |
| `REQUIRE_AUTH` | `1` |
| `TRUST_PROXY` | `1` |
| `PHOTO_CHECK` | `on` (use `off` if genuine retina photos are rejected) |

4. **Create Web Service.** The first build takes about 10 to 20 minutes.
5. Open `https://YOUR-NAME.onrender.com/health`. You should see `"models_loaded": true`. Then open the main address, log in and run a screening.

## Before a demo or judging
- After 15 minutes without visits a free service goes to sleep. Open the `/health` address a few minutes before and wait for `models_loaded: true`.
- Demo photos are not published on this address (the APTOS photos must not be redistributed).
- Anyone can create an account on the login page. Rate limits apply; consider switching off sign-ups in Supabase after judging.

## If it fails
- **Build error:** read the last red lines of the build log.
- **Restarts or "Out of memory":** the instance is too small. Use the tunnel (`docs/PUBLIC_DEMO.md`).
- **Heatmap looks different or wrong:** set `CAM_METHOD=gradcam` locally to compare (needs the grad-cam package).
