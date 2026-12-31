# -*- coding: utf-8 -*-
"""Генератор паспорта репозитория: MANIFEST.json + SHA256SUMS.txt (issue #4).

Паспорт — машиночитаемая инвентаризация ВСЕХ отслеживаемых файлов этого
репозитория, вычисленная из живого дерева, а не из ручных счётчиков:

  MANIFEST.json  — идентичность репозитория, ветка по умолчанию, точный
                   источник SHA, штамп генерации, алгоритм хеширования и
                   пофайловый перечень: путь / тип / размер в байтах / SHA-256;
  SHA256SUMS.txt — те же суммы в формате GNU `sha256sum -c`.

Оба файла описывают ОДНО И ТО ЖЕ множество и исключают только самих себя:
MANIFEST.json и SHA256SUMS.txt вне перечня (файл не суммирует сам себя) —
исключение задокументировано в обоих артефактах. Узкая запись HASHES.txt
(артефакты корпуса, отчётов и скриптов обработки) сохраняется как есть и не
дублируется: полной инвентаризацией становится SHA256SUMS.txt.

Перечень берётся из индекса git (`git ls-files`) — генерировать после
`git add -A`. Детерминизм: одно дерево + одинаковые --source-sha и
--generated-at дают байто-в-байт одинаковый вывод; кроме штампа генерации
меняться нечему (правило issue #4).

Запуск из корня репозитория:
  python3 скрипты/build_passport.py
  python3 скрипты/build_passport.py --out <каталог> \
      --source-sha <40-hex> --generated-at <ISO-UTC>   # проверка детерминизма
"""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCHEMA = "protochelovek-passport/1"
REPOSITORY = "rtynbirf/protochelovek"
DEFAULT_BRANCH = "main"
EXCLUDED = ("MANIFEST.json", "SHA256SUMS.txt")


def git_lines(root: Path, *args: str) -> list:
    # core.quotepath=off: без него git экранирует не-ASCII пути (кавычки +
    # восьмеричные \320\...) и файл «ОТЧЁТ.md» ищется под литералом-экраном
    out = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("git {} не удался в {}: {}".format(" ".join(args), root, out.stderr.strip()))
    return [line for line in out.stdout.splitlines() if line.strip()]


def build(root: Path, source_sha: str, generated_at: str):
    """Возвращает (текст MANIFEST.json, текст SHA256SUMS.txt, число файлов)."""
    entries = []
    for rel in git_lines(root, "ls-files"):
        if rel in EXCLUDED:
            continue
        data = (root / rel).read_bytes()
        entries.append({"path": rel, "type": "file", "size": len(data),
                        "sha256": hashlib.sha256(data).hexdigest()})
    entries.sort(key=lambda e: e["path"])
    manifest = {
        "schema": SCHEMA,
        "repository": REPOSITORY,
        "default_branch": DEFAULT_BRANCH,
        "source_sha": source_sha,
        "generated_at": generated_at,
        "hash_algorithm": "sha256",
        "exclusions": {
            "files": list(EXCLUDED),
            "reason": "паспорт и файл сумм не суммируют сами себя; полнота "
                      "инвентаря доказывается сверкой с деревом (скрипты/verify_passport.py)",
        },
        "checksum_authorities": [
            {"file": "SHA256SUMS.txt",
             "scope": "полная инвентаризация всех отслеживаемых файлов, кроме "
                      "MANIFEST.json и SHA256SUMS.txt"},
            {"file": "HASHES.txt",
             "scope": "узкая историческая запись артефактов корпуса, отчётов и "
                      "скриптов обработки; сохранена, не конкурирует"},
        ],
        "files": entries,
    }
    manifest_text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    sums_text = "".join("{}  {}\n".format(e["sha256"], e["path"]) for e in entries)
    return manifest_text, sums_text, len(entries)


def main() -> None:
    ap = argparse.ArgumentParser(description="генерация MANIFEST.json + SHA256SUMS.txt")
    ap.add_argument("--root", default=str(REPO), help="корень репозитория (по умолчанию — сам репо)")
    ap.add_argument("--out", default=None, help="куда писать (по умолчанию — корень репо)")
    ap.add_argument("--source-sha", default=None,
                    help="SHA источника (по умолчанию — git HEAD; 40 hex)")
    ap.add_argument("--generated-at", default=None,
                    help="штамп генерации ISO UTC (по умолчанию — сейчас)")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    out = Path(args.out).resolve() if args.out else root
    source_sha = args.source_sha or git_lines(root, "rev-parse", "HEAD")[0]
    generated_at = args.generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    manifest_text, sums_text, n = build(root, source_sha, generated_at)
    (out / "MANIFEST.json").write_text(manifest_text, encoding="utf-8")
    (out / "SHA256SUMS.txt").write_text(sums_text, encoding="utf-8")
    print("MANIFEST.json: {} файлов · источник {} · штамп {}".format(n, source_sha, generated_at))
    print("SHA256SUMS.txt: {} строк (формат sha256sum -c)".format(n))


if __name__ == "__main__":
    main()
