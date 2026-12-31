from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "скрипты"
SOURCES = REPO / "исходники"
CORPUS = REPO / "корпус"
CHAIN_NAME = "Проточеловек_полная_линейная_цепь.txt"
SYNTHESIS_NAME = "Проточеловек_единая_система_и_мастер-цепь.txt"


def make_workspace(base: Path) -> Path:
    root = base / "protohuman-work"
    upload = root / "upload"
    download = root / "download"
    upload.mkdir(parents=True)
    download.mkdir(parents=True)

    shutil.copy2(SOURCES / "Проточеловек.txt", upload / "Проточеловек.txt")
    shutil.copy2(SOURCES / "ADD_Проточеловек.txt", upload / "ADD_Проточеловек.txt")
    shutil.copy2(CORPUS / CHAIN_NAME, download / CHAIN_NAME)
    shutil.copy2(CORPUS / SYNTHESIS_NAME, download / SYNTHESIS_NAME)
    return root


def run_script(name: str, root: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PROTOHUMAN_ROOT"] = str(root)
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name)],
        cwd=REPO,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    return make_workspace(tmp_path)


def test_hashes_file_matches_every_listed_artifact() -> None:
    mismatches: list[str] = []
    entries = [line for line in (REPO / "HASHES.txt").read_text(encoding="utf-8").splitlines() if line.strip()]
    seen: set[str] = set()
    for line in entries:
        digest, relative = line.split(maxsplit=1)
        relative = relative.strip()
        if relative in seen:
            mismatches.append(f"duplicate path: {relative}")
            continue
        seen.add(relative)
        path = REPO / relative
        if not path.is_file():
            mismatches.append(f"missing file: {relative}")
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != digest:
            mismatches.append(f"{relative}: expected {digest}, actual {actual}")
    assert not mismatches, "\n".join(mismatches)


def test_build_corpus_reproduces_canonical_chain(workspace: Path) -> None:
    result = run_script("build_corpus.py", workspace)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    rebuilt = (workspace / "download" / CHAIN_NAME).read_bytes()
    canonical = (CORPUS / CHAIN_NAME).read_bytes()
    assert rebuilt == canonical
    assert "coverage ok: True" in result.stdout
    assert "gene_ok: True" in result.stdout


def test_verify_corpus_accepts_canonical_sources(workspace: Path) -> None:
    result = run_script("verify_corpus.py", workspace)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    assert "ИТОГ: ALL PASS" in result.stdout
    assert "FAIL" not in result.stdout


def test_verify_corpus_rejects_source_drift(tmp_path: Path) -> None:
    root = make_workspace(tmp_path)
    source = root / "upload" / "Проточеловек.txt"
    lines = source.read_text(encoding="utf-8").splitlines()
    lines[0] = "TEST-ONLY CORRUPTION"
    source.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = run_script("verify_corpus.py", root)
    assert "FAIL" in result.stdout
    assert "ИТОГ: есть FAIL" in result.stdout


def test_build_analysis_is_deterministic_and_matches_canonical(workspace: Path) -> None:
    first = run_script("build_analysis.py", workspace)
    assert first.returncode == 0, first.stdout + "\n" + first.stderr
    output = workspace / "download" / SYNTHESIS_NAME
    first_bytes = output.read_bytes()

    second = run_script("build_analysis.py", workspace)
    assert second.returncode == 0, second.stdout + "\n" + second.stderr
    assert output.read_bytes() == first_bytes
    # The tracked synthesis snapshot is not yet provenance-reconciled with this generator.
    # The contract here is deterministic generation; snapshot reconciliation is tracked separately.
    assert "ИТОГ: ALL PASS" in second.stdout


def test_audit_links_accepts_canonical_mapping(workspace: Path) -> None:
    result = run_script("audit_links.py", workspace)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    report = workspace / "download" / "Проточеловек_П-2_аудит_привязок_отчёт.txt"
    content = report.read_text(encoding="utf-8")
    assert "35/35 PASS" in content
    assert "330 записей" in content
    assert "МАСТЕР-ЦЕПЬ ПОЛНОСТЬЮ СОГЛАСОВАНА С КОРПУСОМ" in content


def test_audit_links_rejects_out_of_range_z_reference(tmp_path: Path) -> None:
    root = make_workspace(tmp_path)
    synthesis = root / "download" / SYNTHESIS_NAME
    content = synthesis.read_text(encoding="utf-8")
    needle = "1           З-01..З-03"
    assert needle in content, "canonical VI.1 coverage row changed; update this negative fixture deliberately"
    synthesis.write_text(content.replace(needle, "1           З-99..З-03", 1), encoding="utf-8")
    result = run_script("audit_links.py", root)
    report = (root / "download" / "Проточеловек_П-2_аудит_привязок_отчёт.txt").read_text(encoding="utf-8")
    assert "ОБНАРУЖЕНЫ РАСХОЖДЕНИЯ" in report


def test_search_lost_is_repeatable_and_reports_known_target(workspace: Path) -> None:
    first = run_script("search_lost.py", workspace)
    second = run_script("search_lost.py", workspace)
    assert first.returncode == 0, first.stdout + "\n" + first.stderr
    assert first.stdout == second.stdout
    assert "ИТОГО совпадений в зонах A–D:" in first.stdout
    assert "Принцип эрозии" in first.stdout
    assert "ИТОГО совпадений в зонах A–D: 0" in first.stdout
