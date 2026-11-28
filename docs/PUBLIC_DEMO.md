# Public demo from your own laptop (free, no usage limit)

The website and the screening server run on your laptop. A free Cloudflare "quick tunnel" gives them one public https address. No account, no card, no compute quota.

**Limits you must accept**
- It works only while the laptop is on, awake and online, and both terminals stay open.
- The address (`https://something.trycloudflare.com`) changes every time you restart the tunnel.
- Cloudflare describes quick tunnels as a demo tool with no uptime guarantee.

## One-time setup
```
winget install --id Cloudflare.cloudflared
```
Close the terminal and open a new one. Check with `cloudflared --version`.
Keep the laptop awake: Settings, System, Power, set Screen and Sleep to Never (when plugged in), and "When I close the lid" to Do nothing.

## Every time
**Terminal A: the site and the screening server** (inside the `backend` folder, virtual environment active)
```
$env:SERVE_FRONTEND="1"
$env:REQUIRE_AUTH="1"
$env:TRUST_PROXY="1"
$env:SUPABASE_URL="https://YOUR-PROJECT.supabase.co"
$env:SUPABASE_ANON_KEY="YOUR-PUBLISHABLE-KEY"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Wait for `Application startup complete.` Check http://127.0.0.1:8000 (the home page) and http://127.0.0.1:8000/health.

**Terminal B: the public address**
```
cloudflared tunnel --url http://127.0.0.1:8000
```
It prints a line like `https://random-words.trycloudflare.com`. That is your public website. Open it on your phone (use mobile data, not your Wi-Fi) to check.

## Good to know
- Only logged-in users can use the screening (login is checked by the server). Rate limits apply.
- The demo photos are hidden on the public address (the APTOS photos must not be redistributed). To use them in a private room, run the local site on port 5173 as before.
- To allow only chosen people, add `--allowed-mail you@example.com` to the cloudflared command (they get an email code).
- For an address that stays the same, you need a server that is always on (a cloud VM) or a paid plan. This setup is for the demo period.
