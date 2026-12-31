# -*- coding: utf-8 -*-
"""Независимая проверка итогового документа (не использует данные сборщика)."""
import os, re

ROOT = os.environ.get('PROTOHUMAN_ROOT', '/home/z/my-project')
OUT = os.path.join(ROOT, 'download', 'Проточеловек_полная_линейная_цепь.txt')
UP = os.path.join(ROOT, 'upload') + os.sep
doc = open(OUT, encoding='utf-8').read().splitlines()
m = open(UP + 'Проточеловек.txt', encoding='utf-8').read().splitlines()
a = open(UP + 'ADD_Проточеловек.txt', encoding='utf-8').read().splitlines()
docset = set(' '.join(l.split()) for l in doc)
docjoin = '\n'.join(doc)

print('строк в документе:', len(doc))

# 1. Все 80 баннеров частей по порядку
banners = []
for i, l in enumerate(doc):
    mm = re.match(r'^ЧАСТЬ (\d+) · ЗВЕНО \d+\.', l)
    if mm:
        banners.append((int(mm.group(1)), i))
nums = [n for n, _ in banners]
print('1) баннеров частей:', len(nums), '| по порядку 1..80:', nums == list(range(1, 81)), 'PASS' if nums == list(range(1, 81)) else 'FAIL')

# 2. Сентинельные строки из разных зон исходников присутствуют в документе
sentinels = [
    ('M', 1, 'То есть:'),
    ('M', 5686, '# **Проточеловек. Портрет субъекта пересборки**'),
    ('M', 10850, '# **ОБЯЗАТЕЛЬНЫЙ РЕГЛАМЕНТ РАБОТЫ С «ПРОТОЧЕЛОВЕК.txt»**'),
    ('M', 28030, 'Работаем дальше без подмены первоисточника, без искусственного прогресса и без объявления непроверенного результата завершённым.'),
    ('A', 1, '\\=) Теперь, кажется, мы подошли к тому, ради чего и затевался этот «дубль два».'),
    ('A', 2428, 'И пока не добавляю новых фундаментальных конструкций в исследовательскую архитектуру: сначала проверяем совместимость предложения с уже существующей системой.'),
]
ok = True
for fk, ln, text in sentinels:
    src = m if fk == 'M' else a
    actual = src[ln - 1].strip()
    found = ' '.join(actual.split()) in docset
    ok &= found
    print(f'2) сентинель {fk}:{ln}: {"PASS" if found else "FAIL — " + actual[:60]}')

# 3. Генеалогии по возрастанию внутри документа
pos = []
for tag in ['X.2.2.', 'X.2.3.', 'X.2.4.', 'X.2.5.', 'X.2.6.', 'X.2.7.', 'X.2.8.']:
    for i, l in enumerate(doc):
        st = l.strip()
        if st.startswith(tag) or st.startswith('## **' + tag):
            pos.append((tag, i))
            break
order_ok = [p for _, p in pos] == sorted(p for _, p in pos) and len(pos) == 7
print('3) генеалогии X.2.2→X.2.8 по возрастанию:', 'PASS' if order_ok else 'FAIL ' + str(pos))

# 4. Уникальные строки снятого блока-дубля отсутствуют в цепи, но присутствуют в приложении
def normx(s):
    return ' '.join(s.split())
canon_set = set(normx(l) for l in m[17561:18816] if l.strip())
residues = [normx(l) for l in m[21305:22246] if l.strip() and normx(l) not in canon_set]
# сколько раз каждая residue-строка встречается в исходниках ВНЕ снятого блока
outside = {}
for fk, src in (('M', m), ('A', a)):
    for i, l in enumerate(src):
        if fk == 'M' and 21306 <= i + 1 <= 22246:
            continue
        t = normx(l)
        if t:
            outside[t] = outside.get(t, 0) + 1
app_start = next(i for i, l in enumerate(doc) if l.startswith('ПРИЛОЖЕНИЕ 1'))
body_end = next(i for i, l in enumerate(doc) if l.startswith('РЕЕСТР СНЯТЫХ'))
body_norm = set(normx(l) for l in doc[165:body_end] if l.strip())
app_norm = set(normx(l) for l in doc[app_start:] if l.strip())
leaked = [r for r in residues if r in body_norm and outside.get(r, 0) == 0]
in_app = sum(1 for r in residues if r in app_norm)
print(f'4) уникальных строк снятого блока: {len(residues)} | настоящих протечек в цепь: {len(leaked)}',
      'PASS' if not leaked else 'FAIL ' + str(leaked[:2]),
      f'| в приложении: {in_app} из {len(residues)}', 'PASS' if in_app == len(residues) else 'FAIL')

# 5. Карта цепи: 80 строк с номерами звеньев
map_rows = [l for l in doc if re.match(r'^\s+\d+\s\|\s(Проточеловек|ADD_Проточеловек)\.txt\s+\|', l)]
print('5) строк в карте цепи:', len(map_rows), 'PASS' if len(map_rows) == 80 else 'FAIL')

# 6. Ни одна строка исходников не потеряна: выборочная проверка 2000 случайных строк
import random
random.seed(42)
missing = 0
checked = 0
for fk, src in (('M', m), ('A', a)):
    for _ in range(1000):
        ln = random.randrange(len(src))
        t = ' '.join(src[ln].split())
        if not t:
            continue
        checked += 1
        if t not in docset:
            missing += 1
            if missing <= 5:
                print('   НЕТ В ДОКУМЕНТЕ:', fk, ln + 1, t[:80])
print(f'6) случайная выборка 2000 строк: проверено {checked}, отсутствует {missing}', 'PASS' if missing == 0 else 'FAIL')

print('ИТОГ:', 'ALL PASS' if (ok and order_ok and len(nums) == 80 and len(map_rows) == 80 and missing == 0 and not leaked and in_app == len(residues)) else 'есть FAIL')
