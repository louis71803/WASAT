# Custom `.iki` 2.5D Avatar Models

Place your custom or personal `.iki` 2.5D character model files directly inside this directory (e.g., `custom/megumin_final.iki`), or inside a subfolder (`custom/<slug>/model.iki`).

- Optionally place a matching `<name>.meta.json` (or `avatar.meta.json` inside a subfolder) to add custom Chinese labels or Decision Gate prompt hints for newly added expressions.
- Detected automatically by W.A.S.A.T. (`GET /assets/avatar/catalog.json`) — refresh the browser to switch characters in **Settings**.
- Ignored by `.gitignore` so personal or fan-made models are never committed to GitHub.
- Still included in local Docker builds (`.dockerignore` does not exclude this folder).
