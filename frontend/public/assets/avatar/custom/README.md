# Custom `.iki` 2.5D Avatar Models

Place your custom or personal `.iki` 2.5D character model files directly inside this directory (e.g., `custom/megumin_final.iki`), or inside a subfolder (`custom/<slug>/model.iki`).

- Detected automatically by W.A.S.A.T. (`GET /assets/avatar/catalog.json`) — refresh the browser to switch characters in **Settings**.
- Ignored by `.gitignore` so personal or fan-made models are never committed to GitHub.
- Still included in local Docker builds (`.dockerignore` does not exclude this folder).

## Optional `.meta.json` for Custom Expressions (Zero-Code Gate 4 Expansion)

When adding new custom expression IDs to your `.iki` model, optionally place a matching `<name>.meta.json` (or `avatar.meta.json` inside a subfolder) so Decision Gate 4 immediately knows when to use them:

```json
{
  "displayName": "惠惠",
  "expressions": {
    "starry_eyes": { "label": "星星眼", "prompt": "極度興奮期待、看到爆裂魔法或最愛的事物" }
  }
}
```
