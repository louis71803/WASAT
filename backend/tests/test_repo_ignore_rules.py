"""Fast repository ignore-rule & anti-secret-leak guard tests (zero Docker startup)."""

import fnmatch
import subprocess
from pathlib import Path

WASAT_ROOT = Path(__file__).resolve().parents[2]


def _read_ignore_patterns(path: Path) -> list[str]:
    lines: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped and not stripped.startswith("#"):
            lines.append(stripped)
    return lines


def _matches_ignore_rule(rel_posix: str, patterns: list[str]) -> bool:
    """Evaluate .gitignore / .dockerignore glob patterns against a repo-relative POSIX path."""
    ignored = False
    parts = rel_posix.split("/")
    for raw in patterns:
        negated = raw.startswith("!")
        pat = raw[1:] if negated else raw
        if not pat:
            continue
        anchored = pat.startswith("/")
        if anchored:
            pat = pat[1:]
        dir_only = pat.endswith("/")
        if dir_only:
            pat = pat[:-1]

        matched = False
        if dir_only:
            if anchored or "/" in pat:
                matched = rel_posix == pat or rel_posix.startswith(pat + "/")
            else:
                matched = any(fnmatch.fnmatch(seg, pat) for seg in parts[:-1]) or fnmatch.fnmatch(rel_posix, pat)
        elif anchored:
            matched = fnmatch.fnmatch(rel_posix, pat)
        elif "/" in pat:
            if pat.startswith("**/"):
                sub = pat[3:]
                matched = fnmatch.fnmatch(rel_posix, sub) or fnmatch.fnmatch(parts[-1], sub) or fnmatch.fnmatch(rel_posix, pat)
            else:
                matched = fnmatch.fnmatch(rel_posix, pat)
        else:
            matched = fnmatch.fnmatch(parts[-1], pat) or fnmatch.fnmatch(rel_posix, pat)

        if matched:
            ignored = not negated
    return ignored


def _run_git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(WASAT_ROOT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_anti_false_positive_source_files_not_ignored() -> None:
    """Neither .gitignore nor .dockerignore may contain unanchored `memory/` or ignore real source files."""
    gitignore_pats = _read_ignore_patterns(WASAT_ROOT / ".gitignore")
    dockerignore_pats = _read_ignore_patterns(WASAT_ROOT / ".dockerignore")

    assert "memory/" not in gitignore_pats
    assert "memory" not in gitignore_pats
    assert "memory/" not in dockerignore_pats
    assert "memory" not in dockerignore_pats

    source_files: list[str] = []
    for root_dir in (WASAT_ROOT / "backend" / "app", WASAT_ROOT / "frontend" / "src"):
        for f in root_dir.rglob("*"):
            if f.is_file() and f.suffix in (".py", ".ts", ".tsx", ".css"):
                source_files.append(f.relative_to(WASAT_ROOT).as_posix())
    source_files.append("tools/presence_agent.py")
    source_files.append("infra/.env.example")

    assert any(p.startswith("frontend/src/components/memory/") and p.endswith(".tsx") for p in source_files)
    assert "backend/app/agent/memory.py" in source_files

    for rel in source_files:
        assert not _matches_ignore_rule(rel, gitignore_pats), f".gitignore unexpectedly ignores {rel}"
        assert not _matches_ignore_rule(rel, dockerignore_pats), f".dockerignore unexpectedly ignores {rel}"

    if (WASAT_ROOT / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(WASAT_ROOT), "check-ignore", "--stdin"],
            input="\n".join(source_files) + "\n",
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.stdout.strip() == "", f"git check-ignore flagged source files:\n{proc.stdout}"


def test_anti_secret_and_db_leak_rules() -> None:
    """Both .gitignore and .dockerignore must block secrets, keys, and SQLite DB/WAL files."""
    gitignore_pats = _read_ignore_patterns(WASAT_ROOT / ".gitignore")
    dockerignore_pats = _read_ignore_patterns(WASAT_ROOT / ".dockerignore")

    sensitive_paths = [
        ".env",
        ".env.local",
        "backend/.env",
        "secret.key",
        "private.pem",
        "mykey.py",
        "data/wasat.db",
        "data/wasat.db-wal",
        "data/wasat.db-shm",
        "data/attachments/2026-12/sample.jpg",
        "data/stickers/collected/2026-12/meme.webp",
        "data/backups/wasat-auto-20261231.db",
        "data/backups/pre-restore-20261231-120000.db",
        "local.sqlite3",
    ]

    for rel in sensitive_paths:
        assert _matches_ignore_rule(rel, gitignore_pats), f".gitignore failed to ignore {rel}"
        assert _matches_ignore_rule(rel, dockerignore_pats), f".dockerignore failed to ignore {rel}"

    # Example env template must remain unignored
    assert not _matches_ignore_rule("infra/.env.example", gitignore_pats)
    assert not _matches_ignore_rule("infra/.env.example", dockerignore_pats)

    if (WASAT_ROOT / ".git").exists():
        # Double-check with git check-ignore (using -n --no-index so nonexistent paths work cleanly)
        for rel in sensitive_paths:
            chk = _run_git("check-ignore", "--no-index", rel)
            assert chk.returncode == 0, f"git check-ignore did not ignore sensitive path: {rel}"
        chk_ex = _run_git("check-ignore", "--no-index", "infra/.env.example")
        assert chk_ex.returncode != 0, "git check-ignore wrongly ignored infra/.env.example"

        # Ensure zero secrets or SQLite DBs are currently tracked in git index
        ls = _run_git("ls-files")
        assert ls.returncode == 0
        tracked = [line.strip() for line in ls.stdout.splitlines() if line.strip()]
        for path_str in tracked:
            name = Path(path_str).name
            if name == ".env.example":
                continue
            assert not (name == ".env" or name.startswith(".env.")), f"Tracked env file: {path_str}"
            assert not name.endswith((".key", ".pem", ".db", ".db-wal", ".db-shm")), f"Tracked secret/DB: {path_str}"
            assert ".sqlite" not in name, f"Tracked sqlite file: {path_str}"
            assert not path_str.startswith("data/attachments/"), f"Tracked attachment file: {path_str}"
            assert not path_str.startswith("data/stickers/"), f"Tracked sticker file: {path_str}"
            assert not path_str.startswith("data/backups/"), f"Tracked backup file: {path_str}"
            assert not name.endswith(".iki"), f"Tracked .iki binary model: {path_str}"
            assert name != "mykey.py", f"Tracked mykey.py: {path_str}"


def test_avatar_pack_ignore_rules() -> None:
    """Custom packs & official .iki binaries must be ignored by .gitignore, while metadata/docs stay tracked and Docker keeps all."""
    gitignore_pats = _read_ignore_patterns(WASAT_ROOT / ".gitignore")
    dockerignore_pats = _read_ignore_patterns(WASAT_ROOT / ".dockerignore")

    custom_iki = "frontend/public/assets/avatar/custom/megumin_final.iki"
    custom_meta = "frontend/public/assets/avatar/custom/megumin_final.meta.json"
    custom_manifest = "frontend/public/assets/avatar/custom/megumin/manifest.json"
    custom_asset = "frontend/public/assets/avatar/custom/megumin/blink.webp"
    official_castor_iki = "frontend/public/assets/avatar/official/castor.iki"
    official_demo_iki = "frontend/public/assets/avatar/official/demo.iki"
    official_nested_iki = "frontend/public/assets/avatar/official/twins/model.iki"
    official_castor_meta = "frontend/public/assets/avatar/official/castor.meta.json"
    official_readme = "frontend/public/assets/avatar/official/README.md"
    official_license = "frontend/public/assets/avatar/official/LICENSE-ASSETS.md"
    official_manifest = "frontend/public/assets/avatar/official/demo/manifest.json"
    custom_readme = "frontend/public/assets/avatar/custom/README.md"
    custom_gitkeep = "frontend/public/assets/avatar/custom/.gitkeep"

    assert _matches_ignore_rule(custom_iki, gitignore_pats)
    assert _matches_ignore_rule(custom_meta, gitignore_pats)
    assert _matches_ignore_rule(custom_manifest, gitignore_pats)
    assert _matches_ignore_rule(custom_asset, gitignore_pats)
    assert _matches_ignore_rule(official_castor_iki, gitignore_pats)
    assert _matches_ignore_rule(official_demo_iki, gitignore_pats)
    assert _matches_ignore_rule(official_nested_iki, gitignore_pats)
    assert not _matches_ignore_rule(official_castor_meta, gitignore_pats)
    assert not _matches_ignore_rule(official_readme, gitignore_pats)
    assert not _matches_ignore_rule(official_license, gitignore_pats)
    assert not _matches_ignore_rule(official_manifest, gitignore_pats)
    assert not _matches_ignore_rule(custom_readme, gitignore_pats)
    assert not _matches_ignore_rule(custom_gitkeep, gitignore_pats)

    assert not _matches_ignore_rule(custom_iki, dockerignore_pats)
    assert not _matches_ignore_rule(custom_meta, dockerignore_pats)
    assert not _matches_ignore_rule(custom_manifest, dockerignore_pats)
    assert not _matches_ignore_rule(custom_asset, dockerignore_pats)
    assert not _matches_ignore_rule(official_castor_iki, dockerignore_pats)
    assert not _matches_ignore_rule(official_demo_iki, dockerignore_pats)
    assert not _matches_ignore_rule(official_castor_meta, dockerignore_pats)
    assert not _matches_ignore_rule(official_readme, dockerignore_pats)
    assert not _matches_ignore_rule(official_license, dockerignore_pats)
    assert not _matches_ignore_rule(official_manifest, dockerignore_pats)

    if (WASAT_ROOT / ".git").exists():
        chk_custom_iki = _run_git("check-ignore", "--no-index", custom_iki)
        assert chk_custom_iki.returncode == 0, ".gitignore failed to ignore custom .iki model"
        chk_custom = _run_git("check-ignore", "--no-index", custom_manifest)
        assert chk_custom.returncode == 0, ".gitignore failed to ignore custom avatar pack"
        chk_official_iki = _run_git("check-ignore", "--no-index", official_castor_iki)
        assert chk_official_iki.returncode == 0, ".gitignore failed to ignore official .iki model"
        chk_official_demo_iki = _run_git("check-ignore", "--no-index", official_demo_iki)
        assert chk_official_demo_iki.returncode == 0, ".gitignore failed to ignore official demo.iki"
        for tracked_doc in (official_castor_meta, official_readme, official_license, official_manifest):
            chk_doc = _run_git("check-ignore", "--no-index", tracked_doc)
            assert chk_doc.returncode != 0, f".gitignore wrongly ignored {tracked_doc}"


def test_sticker_pack_ignore_rules() -> None:
    """data/stickers/ is ignored everywhere; custom stickers ignored by git but kept in Docker; official tracked."""
    gitignore_pats = _read_ignore_patterns(WASAT_ROOT / ".gitignore")
    dockerignore_pats = _read_ignore_patterns(WASAT_ROOT / ".dockerignore")

    collected_meme = "data/stickers/collected/2026-12/cat_laugh.webp"
    custom_meme = "frontend/public/assets/stickers/custom/無語_貓咪.webp"
    custom_gitkeep = "frontend/public/assets/stickers/custom/.gitkeep"
    custom_readme = "frontend/public/assets/stickers/custom/README.md"
    official_demo = "frontend/public/assets/stickers/official/demo.webp"

    assert _matches_ignore_rule(collected_meme, gitignore_pats)
    assert _matches_ignore_rule(collected_meme, dockerignore_pats)
    assert _matches_ignore_rule(custom_meme, gitignore_pats)
    assert not _matches_ignore_rule(custom_meme, dockerignore_pats)
    assert not _matches_ignore_rule(custom_gitkeep, gitignore_pats)
    assert not _matches_ignore_rule(custom_readme, gitignore_pats)
    assert not _matches_ignore_rule(official_demo, gitignore_pats)
    assert not _matches_ignore_rule(official_demo, dockerignore_pats)

    if (WASAT_ROOT / ".git").exists():
        assert _run_git("check-ignore", "--no-index", collected_meme).returncode == 0
        assert _run_git("check-ignore", "--no-index", custom_meme).returncode == 0
        assert _run_git("check-ignore", "--no-index", custom_readme).returncode != 0
        assert _run_git("check-ignore", "--no-index", official_demo).returncode != 0
