# W.A.S.A.T. Official 2.5D Companion Avatars (Castor & Pollux)

This directory stores the official twin companion `.iki` models and their Git-tracked semantic metadata:

- `castor.meta.json` / `pollux.meta.json` — Tracked in Git (26 / 28 expressions, safe motions, curated FX, persona style, poke reactions).
- `castor.iki` / `pollux.iki` — **Excluded from Git** (`.gitignore`) to keep the repository lightweight (~22 MB total), while **included in local Docker builds** (`.dockerignore` never ignores `official/`).

## One-Click Download (`assets-twins-v1`)

Official `.iki` binaries are published once under the independent GitHub Release tag **`assets-twins-v1`** (never re-uploaded for code releases).

### Cross-Platform (Python 3 standard library, zero dependencies)
```bash
python tools/download_official_avatars.py
```

### Windows One-Click Batch
```bat
scripts\download-official-avatars.bat
```

Options:
- `--repo <owner/repo>` — Override GitHub repository slug (or set `WASAT_ASSETS_REPO`).
- `--base-url <url>` — Override direct download base URL (e.g., mirror or local server).
- `--force` — Re-download even if valid SHA-256 verified files already exist.

See [LICENSE-ASSETS.md](./LICENSE-ASSETS.md) for the CC BY-NC-SA 4.0 non-commercial asset license.
