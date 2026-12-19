# Deploying the game (Render or any Docker host)

One container: the game server on localhost UDP, and the repo's WebSocket bridge on `$PORT` serving the browser client.

- **Render:** New → Blueprint (uses `render.yaml`), or New → Web Service → this repo, branch `render`, runtime Docker. Render sets `$PORT` and builds the image itself (x86).
- **Local:** `docker build -t agi . && docker run --rm -p 8080:10000 agi`, then open http://localhost:8080.
- **Optional env:** `HOTSPOT_SEED` (random by default).

Game state is in memory: a restart or redeploy resets everyone. Free plans sleep when idle.
