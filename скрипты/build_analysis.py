# -*- coding: utf-8 -*-
"""Сборка аналитического документа из трёх частей + контроль качества."""
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("PROTOHUMAN_ROOT", "/home/z/my-project"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anal_part_a import TEXT_A
from anal_part_b import TEXT_B
from anal_part_c import TEXT_C

OUT = ROOT / "download" / "Проточеловек_единая_система_и_мастер-цепь.txt"

doc = TEXT_A + TEXT_B + TEXT_C
# нормализуем тройные пустые строки
while "\n\n\n\n" in doc:
    doc = doc.replace("\n\n\n\n", "\n\n\n")

with open(OUT, "w", encoding="utf-8") as f:
    f.write(doc)

lines = doc.splitlines()
print(f"Записано: {OUT}")
print(f"Строк в документе: {len(lines)}")
print(f"Символов: {len(doc)}")

fail = []

# 1. Плейсхолдеры и мусор
bad_patterns = ["TODO", "XXX", "【", "待补充", "undefined", "NaN", "PLACEHOLDER", "заполнить"]
for bp in bad_patterns:
    hits = [i + 1 for i, ln in enumerate(lines) if bp in ln]
    if hits:
        fail.append(f"плейсхолдер '{bp}' в строках {hits[:5]}")

# 2. Непрерывность нумерации
def check_range(prefix, n_max, pad=2):
    missing = []
    for n in range(1, n_max + 1):
        tag = f"{prefix}-{n:0{pad}d}"
        if tag not in doc:
            missing.append(tag)
    return missing

for prefix, nmax, pad in [("П", 80, 2), ("З", 35, 2), ("ЕП", 17, 2), ("ОВ", 6, 1), ("ПР", 10, 1)]:
    miss = check_range(prefix, nmax, pad)
    if miss:
        fail.append(f"{prefix}: отсутствуют {miss}")
    else:
        print(f"Нумерация {prefix}-01..{prefix}{nmax}: PASS")

# СВ-1..СВ-7 (однозначная нумерация)
for n in range(1, 8):
    if f"СВ-{n} " not in doc and f"СВ-{n}\n" not in doc and f"СВ-{n}." not in doc:
        fail.append(f"СВ-{n} отсутствует")
print("Нумерация СВ-1..СВ-7: " + ("PASS" if not any("СВ-" in x for x in fail) else "FAIL"))

# 3. Покрытие 80 звеньев в таблице VI.1
cover = re.findall(r"^\s{2,}(\d{1,2}(?:–\d{1,2})?)\s{2,}З-", doc, re.M)
nums = set()
for c in cover:
    if "–" in c:
        a, b = c.split("–")
        nums.update(range(int(a), int(b) + 1))
    else:
        nums.add(int(c))
missing_links = [n for n in range(1, 81) if n not in nums]
if missing_links:
    fail.append(f"таблица покрытия: нет звеньев {missing_links}")
else:
    print(f"Покрытие карты 80 звеньев в VI.1: PASS ({len(cover)} строк таблицы)")

# 4. Ключевые разделы присутствуют
for marker in ["ПАСПОРТ ДОКУМЕНТА", "ЧАСТЬ I.", "ЧАСТЬ II.", "ЧАСТЬ III.", "ЧАСТЬ IV.",
               "ЧАСТЬ V.", "ЧАСТЬ VI.", "СВОДНЫЙ ВЕРДИКТ РАЗБОРА", "СТАДИЯ A", "СТАДИЯ E"]:
    if marker not in doc:
        fail.append(f"нет раздела: {marker}")

# 5. Нет маркеров конца/незавершённости
for bad in ["Конец отчёта", "Конец документа", "to be completed", "ТБС"]:
    if bad in doc:
        fail.append(f"лишний маркер: {bad}")

print()
if fail:
    print("ПРОВЕРКИ ПРОВАЛЕНЫ:")
    for x in fail:
        print(" -", x)
    sys.exit(1)
print("ИТОГ: ALL PASS")
