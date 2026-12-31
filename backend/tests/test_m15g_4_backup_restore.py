"""Tests for Milestone 15G-4: hot backup, secret scrubbing, rolling 7-day snapshots, safe restore, and AST boundaries."""

from __future__ import annotations

import ast
import hashlib
import io
import json
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import pytest
from app.backup.service import (
    get_attachments_dir,
    get_backups_dir,
    get_stickers_collected_dir,
    run_daily_auto_snapshot,
)
from app.core.database import get_active_db_path, get_db_connection, init_db
from app.core.security import decrypt_secret, encrypt_secret
from app.main import app
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient


async def _seed_rich_database() -> None:
    """Populate isolated tmp SQLite DB + sticker + attachment fixtures."""
    await init_db()
    enc_setting = encrypt_secret("ff-pat-super-secret-9999")
    enc_provider = encrypt_secret("sk-live-secret-12345678")

    async with get_db_connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, is_secret) VALUES (?, ?, 1)",
            ("firefly_api_token", enc_setting),
        )
        await db.execute(
            """
            INSERT INTO llm_providers (name, provider_mode, base_url, api_key_encrypted, default_model, is_active)
            VALUES ('TestOpenAI', 'openai_compatible', 'https://api.openai.com/v1', ?, 'gpt-4o-mini', 1)
            """,
            (enc_provider,),
        )
        await db.execute(
            "INSERT INTO personas (name, content_md, is_active) VALUES ('CastorTest', '# Castor', 1)"
        )
        await db.execute(
            "INSERT INTO habits (name, icon, color, target_per_day) VALUES ('晨跑測試', '🏃', '#4F8A6E', 1)"
        )
        await db.execute(
            "INSERT INTO schedule_items (kind, title, category) VALUES ('schedule', '備份還原會議', 'work')"
        )
        await db.execute(
            """
            INSERT INTO diary_entries (entry_date, title, content, mood)
            VALUES ('2026-12-31', '跨年測試日記', '今年完成了熱備份與聚光燈引導！', 'happy')
            """
        )
        await db.commit()

    sticker_file = get_stickers_collected_dir() / "2026-12" / "cat_laugh.webp"
    sticker_file.parent.mkdir(parents=True, exist_ok=True)
    sticker_file.write_bytes(b"RIFF\x00\x00\x00\x00WEBPfake-sticker")

    att_file = get_attachments_dir() / "2026-12" / "invoice.pdf"
    att_file.parent.mkdir(parents=True, exist_ok=True)
    att_file.write_bytes(b"%PDF-1.4 fake-attachment")


@pytest.mark.asyncio
async def test_hot_backup_export_with_and_without_secrets() -> None:
    """Verify full zip export SHA-256, sticker/attachment toggles, no key leaks, and secret scrubbing."""
    await _seed_rich_database()
    assert (get_active_db_path().parent / ".wasat_secret.key").exists()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        status_res = await client.get("/api/v1/backup/status")
        assert status_res.status_code == 200
        status_data = status_res.json()
        assert status_data["db_size_bytes"] > 0
        assert status_data["stickers_count"] == 1
        assert status_data["attachments_count"] == 1
        assert status_data["retention_count"] == 7

        # 1) include_secrets=True, include_attachments=False
        res_full = await client.post("/api/v1/backup/export?include_secrets=true&include_attachments=false")
        assert res_full.status_code == 200
        assert res_full.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(res_full.content), "r") as zf:
            names = set(zf.namelist())
            assert "wasat.db" in names
            assert "manifest.json" in names
            assert "stickers/collected/2026-12/cat_laugh.webp" in names
            assert not any(n.startswith("attachments/") for n in names)
            assert not any(n.endswith((".key", ".pem", ".env")) or ".wasat_secret.key" in n for n in names)

            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            assert manifest["format_version"] == 1
            assert manifest["include_secrets"] is True
            assert manifest["include_attachments"] is False
            assert manifest["stickers_count"] == 1
            assert manifest["attachments_count"] == 0
            assert manifest["db_sha256"] == hashlib.sha256(zf.read("wasat.db")).hexdigest()

            db_copy = get_active_db_path().parent / "verify_with_secrets.db"
            db_copy.write_bytes(zf.read("wasat.db"))
            with closing(sqlite3.connect(str(db_copy))) as conn:
                sec_row = conn.execute("SELECT value FROM app_settings WHERE key='firefly_api_token'").fetchone()
                prov_row = conn.execute("SELECT api_key_encrypted FROM llm_providers WHERE name='TestOpenAI'").fetchone()
                assert sec_row and decrypt_secret(str(sec_row[0])) == "ff-pat-super-secret-9999"
                assert prov_row and decrypt_secret(str(prov_row[0])) == "sk-live-secret-12345678"

        # 2) include_secrets=False, include_attachments=True (live DB must remain intact!)
        res_clean = await client.post("/api/v1/backup/export?include_secrets=false&include_attachments=true")
        assert res_clean.status_code == 200
        with zipfile.ZipFile(io.BytesIO(res_clean.content), "r") as zf:
            names = set(zf.namelist())
            assert "attachments/2026-12/invoice.pdf" in names
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            assert manifest["include_secrets"] is False
            assert manifest["include_attachments"] is True
            assert manifest["attachments_count"] == 1

            db_scrubbed = get_active_db_path().parent / "verify_scrubbed.db"
            db_scrubbed.write_bytes(zf.read("wasat.db"))
            with closing(sqlite3.connect(str(db_scrubbed))) as conn:
                sec_cnt = conn.execute("SELECT COUNT(*) FROM app_settings WHERE is_secret = 1").fetchone()[0]
                prov_row = conn.execute("SELECT api_key_encrypted FROM llm_providers WHERE name='TestOpenAI'").fetchone()
                assert sec_cnt == 0
                assert prov_row and prov_row[0] == ""

    # Confirm live DB was NOT scrubbed
    async with get_db_connection() as db:
        live_sec = await (await db.execute("SELECT value FROM app_settings WHERE key='firefly_api_token'")).fetchone()
        live_prov = await (await db.execute("SELECT api_key_encrypted FROM llm_providers WHERE name='TestOpenAI'")).fetchone()
        assert live_sec and decrypt_secret(str(live_sec["value"])) == "ff-pat-super-secret-9999"
        assert live_prov and decrypt_secret(str(live_prov["api_key_encrypted"])) == "sk-live-secret-12345678"


@pytest.mark.asyncio
async def test_daily_rolling_seven_snapshots_retention() -> None:
    """Keep only newest 7 `wasat-auto-*.db` snapshots while preserving `pre-restore-*.db`."""
    await _seed_rich_database()
    backups_dir = get_backups_dir()
    backups_dir.mkdir(parents=True, exist_ok=True)

    for day in range(1, 11):
        (backups_dir / f"wasat-auto-202611{day:02d}.db").write_bytes(b"SQLite format 3\x00dummy")
    (backups_dir / "pre-restore-20261110-080000.db").write_bytes(b"SQLite format 3\x00pre")

    snap = await run_daily_auto_snapshot(retention=7)
    assert snap is not None
    assert snap.kind == "auto"

    remaining_auto = sorted(p.name for p in backups_dir.glob("wasat-auto-*.db"))
    remaining_pre = sorted(p.name for p in backups_dir.glob("pre-restore-*.db"))
    assert len(remaining_auto) == 7
    assert "wasat-auto-20261101.db" not in remaining_auto
    assert "wasat-auto-20261102.db" not in remaining_auto
    assert "wasat-auto-20261103.db" not in remaining_auto
    assert "wasat-auto-20261104.db" not in remaining_auto
    assert snap.filename in remaining_auto
    assert remaining_pre == ["pre-restore-20261110-080000.db"]

    # Idempotent second run on same day returns None
    second = await run_daily_auto_snapshot(retention=7)
    assert second is None


@pytest.mark.asyncio
async def test_safe_restore_roundtrip_and_key_mismatch_warning() -> None:
    """Restore wipes -> restores 100% of data + stickers, creates pre-restore snapshot, and handles key mismatch."""
    await _seed_rich_database()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        export_res = await client.post("/api/v1/backup/export?include_secrets=true&include_attachments=true")
        assert export_res.status_code == 200
        backup_zip_bytes = export_res.content

        # Wipe data & delete sticker on disk
        async with get_db_connection() as db:
            await db.execute("DELETE FROM diary_entries")
            await db.execute("DELETE FROM habits")
            await db.execute("DELETE FROM personas")
            await db.commit()
        sticker_path = get_stickers_collected_dir() / "2026-12" / "cat_laugh.webp"
        sticker_path.unlink()
        assert not sticker_path.exists()

        # Restore from zip
        restore_res = await client.post(
            "/api/v1/backup/restore",
            files={"file": ("wasat-backup.zip", backup_zip_bytes, "application/zip")},
        )
        assert restore_res.status_code == 200
        body = restore_res.json()
        assert body["ok"] is True
        assert body["pre_restore_snapshot"].startswith("pre-restore-")
        assert (get_backups_dir() / body["pre_restore_snapshot"]).is_file()
        assert body["restored_stickers"] == 1
        assert body["restored_attachments"] == 1
        assert body["secrets_decryptable"] is True
        assert body["warning"] is None

        # Verify restored DB & sticker
        assert sticker_path.is_file()
        async with get_db_connection() as db:
            diary = await (await db.execute("SELECT title FROM diary_entries")).fetchone()
            habit = await (await db.execute("SELECT name FROM habits")).fetchone()
            persona = await (await db.execute("SELECT name FROM personas")).fetchone()
            assert diary and diary["title"] == "跨年測試日記"
            assert habit and habit["name"] == "晨跑測試"
            assert persona and persona["name"] == "CastorTest"

        # Simulate moving to a new machine with a different Fernet key
        key_file = get_active_db_path().parent / ".wasat_secret.key"
        key_file.write_text(Fernet.generate_key().decode("utf-8"), encoding="utf-8")
        mismatch_res = await client.post(
            "/api/v1/backup/restore",
            files={"file": ("wasat-backup.zip", backup_zip_bytes, "application/zip")},
        )
        assert mismatch_res.status_code == 200
        mismatch_body = mismatch_res.json()
        assert mismatch_body["ok"] is True
        assert mismatch_body["secrets_decryptable"] is False
        assert mismatch_body["warning"] and "API Key" in mismatch_body["warning"]

        # One-click local snapshot restore
        snap_res = await client.post("/api/v1/backup/snapshot")
        assert snap_res.status_code == 200
        snap_name = snap_res.json()["filename"]
        local_restore = await client.post(f"/api/v1/backup/snapshots/{snap_name}/restore")
        assert local_restore.status_code == 200
        assert local_restore.json()["ok"] is True


@pytest.mark.asyncio
async def test_restore_security_guards_reject_malicious_inputs() -> None:
    """Reject Zip-Slip, non-SQLite uploads, missing core tables, and snapshot path traversal with HTTP 400."""
    await _seed_rich_database()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1) Zip-Slip attack
        evil_buf = io.BytesIO()
        with zipfile.ZipFile(evil_buf, "w") as zf:
            zf.writestr("../../evil.txt", "pwned")
        res_slip = await client.post(
            "/api/v1/backup/restore",
            files={"file": ("evil.zip", evil_buf.getvalue(), "application/zip")},
        )
        assert res_slip.status_code == 400

        # 2) Fake non-SQLite file
        res_fake = await client.post(
            "/api/v1/backup/restore",
            files={"file": ("fake.db", b"not-a-sqlite-database", "application/octet-stream")},
        )
        assert res_fake.status_code == 400

        # 3) Valid SQLite DB missing required W.A.S.A.T. core tables
        empty_db_path = get_active_db_path().parent / "empty_unrelated.db"
        with closing(sqlite3.connect(str(empty_db_path))) as conn:
            conn.execute("CREATE TABLE random_stuff (id INTEGER PRIMARY KEY)")
            conn.commit()
        res_missing_tables = await client.post(
            "/api/v1/backup/restore",
            files={"file": ("empty_unrelated.db", empty_db_path.read_bytes(), "application/octet-stream")},
        )
        assert res_missing_tables.status_code == 400

        # 4) Local snapshot path traversal
        for bad_name in ("..%2Ftest_wasat.db", "sub/wasat-auto-20261231.db", "..\\evil.db"):
            res_trav = await client.post(f"/api/v1/backup/snapshots/{bad_name}/restore")
            assert res_trav.status_code == 400

    # Live DB remains completely untouched
    async with get_db_connection() as db:
        diary = await (await db.execute("SELECT title FROM diary_entries")).fetchone()
        assert diary and diary["title"] == "跨年測試日記"


def test_backup_module_ast_strict_core_only_boundary() -> None:
    """Every file in `backend/app/backup/` may ONLY import `app.core.*` and `app.backup.*`."""
    backup_dir = Path(__file__).resolve().parents[1] / "app" / "backup"
    py_files = sorted(backup_dir.glob("*.py"))
    assert len(py_files) >= 5

    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("app."):
                        assert alias.name.startswith(("app.core.", "app.backup.")), (
                            f"{py_file.name} imports forbidden module: {alias.name}"
                        )
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("app."):
                assert node.module.startswith(("app.core.", "app.backup.")), (
                    f"{py_file.name} imports forbidden module: {node.module}"
                )
