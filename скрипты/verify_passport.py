# -*- coding: utf-8 -*-
"""Сверка паспорта репозитория с живым деревом (issue #4).

Проверяет, что MANIFEST.json и SHA256SUMS.txt — честная инвентаризация
именно этого дерева, а не ручной или устаревший список. FAIL (код 1) если:

  1) MANIFEST.json или SHA256SUMS.txt отсутствуют либо не парсятся;
  2) схема паспорта не совпадает (schema, repository, default_branch,
     source_sha, generated_at, hash_algorithm, exclusions — см. build_passport.py);
  3) инвентарь не полон: отслеживаемый файл пропущен ИЛИ запись без файла;
  4) размер или SHA-256 записи не совпадает с файлом
     (изменённый файл со старой суммой);
  5) SHA256SUMS.txt расходится с MANIFEST.json (разные множества/суммы);
  6) в дереве есть неотслеживаемый артефакт (git ls-files --others
     --exclude-standard) — файлы вне индекса невидимы паспорту.

PASS печатает «ИТОГ: ALL PASS» и возвращает 0. Проверка офлайн, без сети:
живое дерево — рабочая копия на точном SHA. Опубликованный паспорт
сверяется с этим же SHA извне (CI-шаг read-back по raw на github.sha).

Запуск из корня репозитория:
  python3 скрипты/verify_passport.py
  python3 скрипты/verify_passport.py --root <копия репо>   # тесты
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCHEMA = "protochelovek-passport/1"
REPOSITORY = "rtynbirf/protochelovek"
DEFAULT_BRANCH = "main"
EXCLUDED = ("MANIFEST.json", "SHA256SUMS.txt")
HEX64 = re.compile(r"[0-9a-f]{64}")


def git_lines(root: Path, *args: str) -> list:
    # core.quotepath=off: без него git экранирует не-ASCII пути (кавычки +
    # восьмеричные \320\...) и файл «ОТЧЁТ.md» ищется под литералом-экраном
    out = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("git {} не удался в {}: {}".format(" ".join(args), root, out.stderr.strip()))
    return [line for line in out.stdout.splitlines() if line.strip()]


def parse_sums(text: str) -> list:
    entries = []
    for line in text.splitlines():
        if not line.strip():
            continue
        digest, relative = line.split(maxsplit=1)
        entries.append((digest.lower(), relative.strip()))
    return entries


def main() -> int:
    ap = argparse.ArgumentParser(description="сверка MANIFEST.json + SHA256SUMS.txt с деревом")
    ap.add_argument("--root", default=str(REPO), help="корень репозитория (по умолчанию — сам репо)")
    root = Path(ap.parse_args().root).resolve()

    problems = []

    def check(ok: bool, message: str) -> bool:
        print("{}: {}".format(message, "PASS" if ok else "FAIL"))
        if not ok:
            problems.append(message)
        return ok

    # 1-2) артефакты на месте и парсятся
    manifest_path = root / "MANIFEST.json"
    sums_path = root / "SHA256SUMS.txt"
    manifest = None
    sums = None
    if check(manifest_path.is_file(), "1) MANIFEST.json присутствует"):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            print("   MANIFEST.json парсится: PASS")
        except Exception as e:
            print("   MANIFEST.json парсится: FAIL — {}".format(e))
            problems.append("MANIFEST.json не парсится")
            manifest = None
    if check(sums_path.is_file(), "2) SHA256SUMS.txt присутствует"):
        try:
            sums = parse_sums(sums_path.read_text(encoding="utf-8"))
            bad = [p for d, p in sums if not HEX64.fullmatch(d)]
            check(not bad, "   строки SHA256SUMS.txt — 64 hex-суммы")
            if bad:
                print("   битые строки: " + ", ".join(bad[:5]))
        except Exception as e:
            print("   SHA256SUMS.txt парсится: FAIL — {}".format(e))
            problems.append("SHA256SUMS.txt не парсится")
            sums = None

    tracked = set(git_lines(root, "ls-files"))
    expected = tracked - set(EXCLUDED)

    # 3-9) схема и идентичность паспорта
    if manifest is not None:
        files = manifest.get("files", [])
        listed = [f.get("path", "") for f in files if isinstance(f, dict)]
        check(manifest.get("schema") == SCHEMA, "3) схема паспорта известна")
        check(manifest.get("repository") == REPOSITORY, "4) идентичность репозитория")
        check(manifest.get("default_branch") == DEFAULT_BRANCH, "5) ветка по умолчанию — main")
        check(bool(re.fullmatch(r"[0-9a-f]{40}", manifest.get("source_sha", ""))),
              "6) источник SHA — 40 hex")
        check(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",
                                str(manifest.get("generated_at", "")))),
              "7) штамп генерации — ISO UTC")
        check(manifest.get("hash_algorithm") == "sha256", "8) алгоритм хеширования — sha256")
        check(tuple(manifest.get("exclusions", {}).get("files", ())) == EXCLUDED,
              "9) исключения задокументированы (паспорт и суммы исключают сами себя)")

        # 10-12) полнота инвентаря против индекса git
        check(len(listed) == len(set(listed)), "10) путей-дубликатов в паспорте нет")
        missing = expected - set(listed)
        extra = set(listed) - expected
        check(not missing,
              "11) инвентарь полон: отслеживаемых файлов вне паспорта нет ({})".format(len(missing)))
        if missing:
            print("   пропущены: " + ", ".join(sorted(missing)[:10]))
        check(not extra, "12) лишних записей вне дерева нет ({})".format(len(extra)))
        if extra:
            print("   лишние: " + ", ".join(sorted(extra)[:10]))

        # 13-14) каждая запись — это файл с теми же байтами и суммой
        gone, stale = [], []
        for f in files:
            if not isinstance(f, dict):
                stale.append("запись не является объектом: {!r}".format(f))
                continue
            rel = f.get("path", "")
            path = root / rel
            if not path.is_file():
                gone.append(rel)
                continue
            data = path.read_bytes()
            if f.get("type") != "file":
                stale.append("{}: неожиданный тип {!r}".format(rel, f.get("type")))
                continue
            if f.get("size") != len(data):
                stale.append("{}: размер {} != {}".format(rel, f.get("size"), len(data)))
            if f.get("sha256") != hashlib.sha256(data).hexdigest():
                stale.append("{}: сумма не совпадает (изменён файл со старой суммой)".format(rel))
        check(not gone, "13) все перечисленные файлы на месте ({})".format(len(gone)))
        if gone:
            print("   исчезли: " + ", ".join(sorted(gone)[:10]))
        check(not stale, "14) размеры и суммы совпадают с деревом ({} расхождений)".format(len(stale)))
        for s in stale[:10]:
            print("   " + s)

    # 15-17) SHA256SUMS.txt против дерева и паспорта
    if sums is not None:
        paths = [p for _, p in sums]
        check(len(paths) == len(set(paths)), "15) строк-дубликатов в SHA256SUMS.txt нет")
        sums_set = set(paths)
        missed = expected - sums_set
        surplus = sums_set - expected
        check(not missed and not surplus,
              "16) SHA256SUMS.txt покрывает все отслеживаемые файлы "
              "({} пропущено, {} лишних)".format(len(missed), len(surplus)))
        if missed:
            print("   пропущены: " + ", ".join(sorted(missed)[:10]))
        if surplus:
            print("   лишние: " + ", ".join(sorted(surplus)[:10]))
        if manifest is not None:
            m_hash = {f.get("path"): f.get("sha256") for f in manifest.get("files", [])
                      if isinstance(f, dict)}
            div = [p for d, p in sums if m_hash.get(p) not in (None, d)]
            check(not div, "17) суммы SHA256SUMS.txt == MANIFEST.json ({} расхождений)".format(len(div)))
            if div:
                print("   расходятся: " + ", ".join(sorted(div)[:10]))

    # 18) неотслеживаемые артефакты невидимы паспорту — их быть не должно
    untracked = git_lines(root, "ls-files", "--others", "--exclude-standard")
    check(not untracked, "18) неотслеживаемых артефактов нет ({})".format(len(untracked)))
    if untracked:
        print("   вне индекса: " + ", ".join(untracked[:10]))

    print()
    if problems:
        print("ИТОГ: есть FAIL ({})".format(len(problems)))
        return 1
    print("ИТОГ: ALL PASS — {} файлов в паспорте, все суммы сверены с деревом".format(len(expected)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
