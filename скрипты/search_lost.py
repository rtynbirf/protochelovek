# -*- coding: utf-8 -*-
"""
П-1 «Поиск утраченного»: скан трёх зон на фрагменты утраченных разделов.
Зоны:
  A) Приложение 1 файла цепи (дубль V.4–V.6)          — chain 30436..31382
  B) Реестр снятых дубликатов (330 удалений)          — chain 29836..30435
  C) Сервисный шов чужой сессии                        — upload 21051..21077
Вспомогательная зона D: ADD-файл и вся цепь (классификация упоминаний по координатам).
Цели: заголовки VI.2–IX.4.5, X.2.1, X.2.9, X.2.10, X.3.3.
"""
import os, re
from pathlib import Path

ROOT = Path(os.environ.get('PROTOHUMAN_ROOT', '/home/z/my-project'))
CHAIN = (ROOT / "download" / "Проточеловек_полная_линейная_цепь.txt").read_text(encoding="utf-8").splitlines()
UPLOAD = (ROOT / "upload" / "Проточеловек.txt").read_text(encoding="utf-8").splitlines()
ADD = (ROOT / "upload" / "ADD_Проточеловек.txt").read_text(encoding="utf-8").splitlines()

# Границы зон (1-индексация строк, как в карте цепи)
ZONES = {
    "A: Приложение 1 (цепь)":      (CHAIN, 30436, 31382),
    "B: Реестр снятых дублей":     (CHAIN, 29836, 30435),
    "C: Шов чужой сессии":         (UPLOAD, 21051, 21077),
    "D: ADD-файл (полностью)":     (ADD, 1, len(ADD)),
}

# Сигнатуры-цели: (метка, regex, вид поиска)
HEADER = re.compile(r'^(#+\s*|\s*)(\*\*)?\s*(VI|VII|VIII|IX)\.\d')
TARGETS = [
    ("VI.2",  r'\bVI\.2\b'),
    ("VI.3",  r'\bVI\.3\b'),
    ("VI.4",  r'\bVI\.4\b'),
    ("VII.1", r'\bVII\.1\b'), ("VII.2", r'\bVII\.2\b'), ("VII.3", r'\bVII\.3\b'),
    ("VII.4", r'\bVII\.4\b'), ("VII.5", r'\bVII\.5\b'),
    ("VIII.1", r'\bVIII\.1\b'), ("VIII.2", r'\bVIII\.2\b'), ("VIII.3", r'\bVIII\.3\b'),
    ("VIII.4", r'\bVIII\.4\b'), ("VIII.5", r'\bVIII\.5\b'), ("VIII.6", r'\bVIII\.6\b'),
    ("VIII.7", r'\bVIII\.7\b'),
    ("IX.1", r'\bIX\.1\b'), ("IX.2", r'\bIX\.2\b'), ("IX.3", r'\bIX\.3\b'),
    ("IX.4.4", r'\bIX\.4\.4\b'), ("IX.4.5", r'\bIX\.4\.5\b'),
    ("X.2.1",  r'X\.2\.1(?!\d)'),
    ("X.2.9",  r'X\.2\.9\b'),
    ("X.2.10", r'X\.2\.10\b'),
    ("X.3.3",  r'X\.3\.3\b'),
]

def scan(name, lines, start, end):
    seg = lines[start-1:end]
    out = {}
    for label, pat in TARGETS:
        rx = re.compile(pat)
        hits = [(start + i, ln.rstrip()) for i, ln in enumerate(seg) if rx.search(ln)]
        if hits:
            out[label] = hits
    return out

print("=" * 100)
print("СКАН ЗОН П-1 (сигнатуры утраченных разделов)")
print("=" * 100)
total_found = 0
for zname, (lines, s, e) in ZONES.items():
    print(f"\n--- Зона {zname} | строки {s}–{e} ({e-s+1} строк) ---")
    res = scan(zname, lines, s, e)
    if not res:
        print("  НИ ОДНОЙ сигнатуры не найдено.")
    else:
        for label, hits in res.items():
            total_found += len(hits)
            kind = []
            for lineno, text in hits[:8]:
                is_header = bool(HEADER.match(text))
                kind.append(f"    стр.{lineno} [{'ЗАГОЛОВОК' if is_header else 'упоминание'}] {text.strip()[:110]}")
            print(f"  {label}: {len(hits)} совпад.")
            print("\n".join(kind))

# Заголовки-сигнатуры отдельно: искать в ЦЕПОЧКЕ и ИСХОДНИКЕ заголовочный вид каждой цели
print("\n" + "=" * 100)
print("ЗАГОЛОВОЧНЫЕ СОВПАДЕНИЯ ПО ВСЕМ ФАЙЛАМ (стиль заголовка: начало строки / ## ** … )")
print("=" * 100)
for fname, lines in [("chain", CHAIN), ("upload", UPLOAD), ("ADD", ADD)]:
    for label, pat in TARGETS:
        rx = re.compile(r'^\s*(#+\s*)?(\*\*)?\s*' + pat)
        for i, ln in enumerate(lines):
            if rx.search(ln):
                print(f"  [{fname}] {label}: стр.{i+1}: {ln.strip()[:120]}")

print(f"\nИТОГО совпадений в зонах A–D: {total_found}")
