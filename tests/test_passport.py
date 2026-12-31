from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "скрипты"
MANIFEST = REPO / "MANIFEST.json"
SUMS = REPO / "SHA256SUMS.txt"
EXCLUDED = {"MANIFEST.json", "SHA256SUMS.txt"}


def git(root: Path, *args: str) -> str:
    # core.quotepath=off — как в скриптах паспорта: не-ASCII пути без экранирования
    out = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


def tracked(root: Path) -> list[str]:
    return [line for line in git(root, "ls-files").splitlines() if line.strip()]


def make_repo_copy(tmp_path: Path) -> Path:
    """Изолированная копия репо с собственным git-индексом (без .git оригинала)."""
    dst = tmp_path / "repo"
    dst.mkdir()
    for rel in tracked(REPO):
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, target)
    git(dst, "init", "-q", "-b", "main")
    git(dst, "add", "-A")
    return dst


def run_script(name: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args],
        cwd=cwd or REPO,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_present_with_documented_schema_and_exclusions() -> None:
    manifest = load_manifest()
    assert manifest["schema"] == "protochelovek-passport/1"
    assert manifest["repository"] == "rtynbirf/protochelovek"
    assert manifest["default_branch"] == "main"
    assert manifest["hash_algorithm"] == "sha256"
    assert set(manifest["exclusions"]["files"]) == EXCLUDED
    assert manifest["exclusions"]["reason"]
    # единственный авторитет полноты — SHA256SUMS.txt; HASHES.txt остаётся узкой записью
    scopes = {a["file"] for a in manifest["checksum_authorities"]}
    assert scopes == {"SHA256SUMS.txt", "HASHES.txt"}


def test_manifest_covers_every_tracked_file() -> None:
    listed = {f["path"] for f in load_manifest()["files"]}
    assert listed == set(tracked(REPO)) - EXCLUDED


def test_manifest_entries_match_tree_bytes_and_hashes() -> None:
    for f in load_manifest()["files"]:
        data = (REPO / f["path"]).read_bytes()
        assert f["type"] == "file"
        assert f["size"] == len(data)
        assert f["sha256"] == hashlib.sha256(data).hexdigest()


def test_sha256sums_agrees_with_manifest_and_gnu_format() -> None:
    manifest = {f["path"]: f["sha256"] for f in load_manifest()["files"]}
    seen: set[str] = set()
    for line in SUMS.read_text(encoding="utf-8").splitlines():
        digest, relative = line.split(maxsplit=1)
        relative = relative.strip()
        assert relative in manifest, f"строка вне паспорта: {relative}"
        assert digest == manifest[relative], relative
        seen.add(relative)
    assert seen == set(manifest)


def test_generator_is_deterministic_on_same_tree(tmp_path: Path) -> None:
    """Одно дерево + те же источник/штамп = байто-в-байт тот же паспорт."""
    source = load_manifest()
    result = run_script(
        "build_passport.py",
        "--out", str(tmp_path),
        "--source-sha", source["source_sha"],
        "--generated-at", source["generated_at"],
    )
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    assert (tmp_path / "MANIFEST.json").read_text(encoding="utf-8") == MANIFEST.read_text(encoding="utf-8")
    assert (tmp_path / "SHA256SUMS.txt").read_text(encoding="utf-8") == SUMS.read_text(encoding="utf-8")


def test_verify_passport_accepts_clean_tree() -> None:
    result = run_script("verify_passport.py")
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    assert "ИТОГ: ALL PASS" in result.stdout
    assert "FAIL" not in result.stdout


def test_verify_passport_rejects_modified_file_with_stale_checksum(tmp_path: Path) -> None:
    repo = make_repo_copy(tmp_path)
    (repo / "README.md").write_text("локальное искажение README — тест устаревшей суммы\n",
                                    encoding="utf-8")
    result = run_script("verify_passport.py", "--root", str(repo))
    assert result.returncode == 1
    assert "сумма не совпадает" in result.stdout
    assert "ИТОГ: есть FAIL" in result.stdout


def test_verify_passport_rejects_omitted_tracked_file(tmp_path: Path) -> None:
    repo = make_repo_copy(tmp_path)
    (repo / "новый_файл.txt").write_text("файл в индексе, но не в паспорте\n", encoding="utf-8")
    git(repo, "add", "новый_файл.txt")
    result = run_script("verify_passport.py", "--root", str(repo))
    assert result.returncode == 1
    assert "11) инвентарь полон: отслеживаемых файлов вне паспорта нет (1): FAIL" in result.stdout


def test_verify_passport_rejects_missing_listed_file(tmp_path: Path) -> None:
    repo = make_repo_copy(tmp_path)
    (repo / "LICENSE").unlink()
    result = run_script("verify_passport.py", "--root", str(repo))
    assert result.returncode == 1
    assert "13) все перечисленные файлы на месте (1): FAIL" in result.stdout


def test_verify_passport_rejects_untracked_artifact(tmp_path: Path) -> None:
    repo = make_repo_copy(tmp_path)
    (repo / "stray_artifact.txt").write_text("неотслеживаемый артефакт\n", encoding="utf-8")
    result = run_script("verify_passport.py", "--root", str(repo))
    assert result.returncode == 1
    assert "18) неотслеживаемых артефактов нет (1): FAIL" in result.stdout
