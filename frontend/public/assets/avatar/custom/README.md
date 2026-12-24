# Custom Avatar Packs

Place your custom or personal character avatar pack folders directly inside this directory (e.g., `custom/<character-slug>/manifest.json`).

- Detected automatically by W.A.S.A.T. (`GET /assets/avatar/catalog.json`) — refresh the browser to switch characters in **Settings**.
- Ignored by `.gitignore` so personal or fan-made artwork is never committed to GitHub.
- Still included in local Docker builds (`.dockerignore` does not exclude this folder).
