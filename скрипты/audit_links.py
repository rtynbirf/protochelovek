# -*- coding: utf-8 -*-
"""
П-2 «Аудит привязок»: независимая программная проверка мастер-цепи З-01..З-35
против корпуса (80 звеньев). Не доверяем таблице VI.1 синтеза — пересобираем её
из файлов и проверяем: (1) полноту покрытия 1..80, (2) валидность З-ссылок,
(3) отсутствие осиротевших З, (4) наличие содержательных ключей каждого З
в его корпусных блоках, (5) валидность строковых диапазонов карты.
"""
import os, re
from pathlib import Path

ROOT = Path(os.environ.get('PROTOHUMAN_ROOT', '/home/z/my-project'))
CHAIN = (ROOT / "download" / "Проточеловек_полная_линейная_цепь.txt").read_text(encoding="utf-8").splitlines()
UP = (ROOT / "upload" / "Проточеловек.txt").read_text(encoding="utf-8").splitlines()
ADD = (ROOT / "upload" / "ADD_Проточеловек.txt").read_text(encoding="utf-8").splitlines()
SYN = (ROOT / "download" / "Проточеловек_единая_система_и_мастер-цепь.txt").read_text(encoding="utf-8").splitlines()

def norm(s):
    return s.replace("ё", "е").lower()

# ---------- 1. Карта 80 звеньев из цепи ----------
blocks = {}
for i, ln in enumerate(CHAIN[:2500]):
    m = re.match(r'\s*(\d+)\s*\|\s*(Проточеловек\.txt|ADD_Проточеловек\.txt)\s*\|\s*(\d+)\s*[–-]\s*(\d+)\s*\|', ln)
    if m:
        n, src, a, b = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
        blocks[n] = (src, a, b)
src_files = {"Проточеловек.txt": UP, "ADD_Проточеловек.txt": ADD}
block_text = {n: "\n".join(src_files[s][a-1:b]) for n, (s, a, b) in blocks.items()}
ok_ranges = all(1 <= a <= b <= len(src_files[s]) for s, a, b in blocks.values())
print(f"1) Карта цепи: распознано звеньев: {len(blocks)}; диапазоны строк валидны: {ok_ranges}")

# ---------- 2. Таблица покрытия из синтеза (Часть VI.1) ----------
tab = {}
for ln in SYN:
    m = re.match(r'\s*(\d+)(?:\s*[–-]\s*(\d+))?\s+(З[-–].*?)\s{2,}', ln)
    if m:
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        rows = list(range(a, b + 1))
        zl = set()
        for chunk in m.group(3).split(","):
            mm = re.match(r'\s*З[-–](\d+)\s*(?:\.\.\s*З?[-–]?\s*(\d+))?', chunk)
            if mm:
                a1 = int(mm.group(1)); b1 = int(mm.group(2)) if mm.group(2) else a1
                zl.update(range(a1, b1 + 1))
        for r in rows:
            tab[r] = zl
cov = sorted(tab)
full = cov == list(range(1, 81))
print(f"2) Покрытие из таблицы VI.1: строк-рядов: {len(tab)}; звенья 1..80 все: {full}")

# ---------- 3. Валидность З-ссылок и сироты ----------
all_z = set()
for zl in tab.values():
    all_z |= zl
valid = all(1 <= z <= 35 for z in all_z)
orphans = sorted(set(range(1, 36)) - all_z)
print(f"3) З-ссылки в диапазоне 01..35: {valid}; осиротевшие З: {orphans if orphans else 'нет'}")

# ---------- 4. Ключевой содержательный аудит ----------
KEYS = {
    1:  ["непосредственное взаимодействие"], 2: ["чувственн"], 3: ["закономерност"],
    4: ["инвариант"], 5: ["знак"], 6: ["значение"], 7: ["значимост"],
    8: ["разрешающая способность"], 9: ["совпадени"], 10: ["интерсубъективн"],
    11: ["статус", "триада"], 12: ["обнаружимост"], 13: ["проблематизированн"],
    14: ["опровержен", "переда"], 15: ["локализация", "перестройк"], 16: ["зона трения"],
    17: ["ложн", "динамическ"], 18: ["контактность"], 19: ["аномали", "право не знать"],
    20: ["буфер"], 21: ["очеред", "бюджет"], 22: ["защищенн", "протоархитектур"],
    23: ["процедура смерти", "наследств"], 24: ["аналог"], 25: ["отлучен"],
    26: ["авторств"], 27: ["обратимост"], 28: ["аккредитаци", "маргин", "резерв"],
    29: ["статус"], 30: ["теория проточеловека"], 31: ["протокол", "испытан"],
    32: ["X.2.9", "Обработка заняла", "IX.4.6"], 33: ["X.2.2", "X.2.8"], 34: ["X.3.2"],
    35: ["V.6", "порог 1,5", "рискованн"],
}
results = {}
for z, kws in KEYS.items():
    bl = sorted(n for n, zl in tab.items() if z in zl)
    if not bl:
        results[z] = ("НЕТ ПРИВЯЗКИ", [], [])
        continue
    text = norm("\n".join(block_text[n] for n in bl))
    found = [k for k in kws if norm(k) in text]
    miss = [k for k in kws if norm(k) not in text]
    results[z] = ("PASS" if found else "ПРОВАЛ", found, miss)
fails = [z for z, (st, _, _) in results.items() if st != "PASS"]
nobl = [z for z, (st, _, _) in results.items() if st == "НЕТ ПРИВЯЗКИ"]
print(f"4) Ключевой аудит 35 З-звеньев: PASS: {35-len(fails)-len(nobl)}; без привязки: {nobl or 'нет'}; провал ключей: {fails or 'нет'}")

# ---------- 5. Контрольные числа: реестр и сверка цепь↔синтез ----------
reg_seg = CHAIN[29836:30435]
reg_entries = [ln for ln in reg_seg if re.match(r'\s*\d+\.\s+(Проточеловек\.txt|ADD_Проточеловек\.txt)\s*:', ln)]
reg_count = len(reg_entries)

def nums(seg):
    out = {}
    for ln in seg:
        m = re.match(r'^([^:0-9]+):\s*([\d\s]+)\s*$', ln)
        if m:
            out[norm(m.group(1).strip().rstrip('.'))] = int(m.group(2).replace(" ", ""))
    return out

ctl = nums(CHAIN[31383:])
syn = nums([ln for ln in SYN if ":" in ln and re.search(r'\d\s*$', ln)])
mismatch = []
for k, v in ctl.items():
    key = norm(k)
    cand = [v2 for k2, v2 in syn.items() if key.startswith(k2[:25]) or k2.startswith(key[:25])]
    if cand and cand[0] != v:
        mismatch.append((k, v, cand[0]))
print(f"5) Реестр: {reg_count} записей (заявлено 330): {'PASS' if reg_count == 330 else 'РАСХОЖДЕНИЕ'}")
print(f"   Контрольные числа цепи↔синтез: сравнено {len(ctl)}; расхождения: {mismatch if mismatch else 'нет'}")

# ---------- Отчёт ----------
rep = []
rep.append("П-2. АУДИТ ПРИВЯЗОК МАСТЕР-ЦЕПИ (З-01..З-35) К КОРПУСУ (80 ЗВЕНЬЕВ)")
rep.append("Независимая программная проверка; таблица VI.1 синтеза не принималась на веру.")
rep.append("=" * 92)
rep.append("")
rep.append(f"1. Карта цепи: {len(blocks)} звеньев распознано; строковые диапазоны валидны: {ok_ranges}")
rep.append(f"2. Таблица покрытия: {len(tab)} рядов; звенья 1..80 покрыты полностью: {full}")
rep.append(f"3. З-ссылки в диапазоне 01..35: {valid}; осиротевшие З: {', '.join(map(str, orphans)) if orphans else 'нет'}")
rep.append("")
rep.append("4. Ключевой содержательный аудит (ключ ищется в объединённом тексте привязанных блоков; ё-нормализация):")
rep.append(f"{'З-звено':<9}{'Статус':<10}{'Блоки корпуса':<24}{'Найдено ключей':<28}Пропущено")
rep.append("-" * 92)
for z in sorted(results):
    st, found, miss = results[z]
    bl = ",".join(str(n) for n in sorted(n for n, zl in tab.items() if z in zl))
    bl_s = bl if len(bl) < 22 else bl[:19] + "..."
    rep.append(f"З-{z:02d}     {st:<10}{bl_s:<24}{', '.join(found) if found else '—':<28}{', '.join(miss) if miss else '—'}")
rep.append("-" * 92)
rep.append(f"Итог: {35 - len(fails) - len(nobl)}/35 PASS; без привязки: {nobl or 'нет'}; провалы ключей: {fails or 'нет'}")
rep.append(f"5. Реестр снятых дублей: {reg_count} записей (заявлено 330): {'PASS' if reg_count == 330 else 'РАСХОЖДЕНИЕ'}")
rep.append("   Контрольные числа цепи↔синтез: сравнено " + str(len(ctl)) + " показателей; расхождения: " + (str(mismatch) if mismatch else "нет"))
rep.append("")
_ok = (full and valid and not orphans and not fails and not nobl
       and reg_count == 330 and not mismatch)
rep.append("ВЕРДИКТ П-2: " + ("МАСТЕР-ЦЕПЬ ПОЛНОСТЬЮ СОГЛАСОВАНА С КОРПУСОМ — все проверки PASS."
                     if _ok else "ОБНАРУЖЕНЫ РАСХОЖДЕНИЯ — см. строки отчёта выше."))
out = ROOT / "download" / "Проточеловек_П-2_аудит_привязок_отчёт.txt"
out.write_text("\n".join(rep), encoding="utf-8")
print(f"\nОтчёт: {out}")
