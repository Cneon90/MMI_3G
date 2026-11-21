# РЕШАЮЩАЯ ПРОВЕРКА формата mawart: кадры Нила (67 5E FA/FE [unit] ...) —
# это образы STX-кадров 10 02 FA/FE [unit] 10 03 cs?
# Плюс: пересмотр «спонтанных» кадров нашего стенда в этом формате.

def bits_char(b):
    bits = [0]
    for i in range(8):
        bits.append((b >> i) & 1)
    p = 0
    for i in range(8):
        p ^= (b >> i) & 1
    bits.append(p)
    bits.append(1)
    return bits

def decode_pos(bits):
    out = []
    i, n = 0, len(bits)
    while i < n - 10:
        if bits[i] == 1 and bits[i + 1] == 0:
            val = 0
            for k in range(8):
                val |= bits[i + 2 + k] << k
            out.append((val, i + 9))
            i += 10
        else:
            i += 1
    return out

def strip00(seq):
    return [b for b in seq if b != 0]

def image_of(frame):
    s = [1] * 10
    for b in frame:
        s += bits_char(b)
    s += [1] * 10
    return strip00([v for v, _ in decode_pos([1 - x for x in s])])

UNIT_ON  = {0xE6: 'INFO', 0xEA: 'NAV', 0xDE: 'SETUP', 0xEE: 'TEL',
            0xF2: 'NAME', 0xF6: 'MEDIA', 0xE2: 'CAR', 0x9E: 'RADIO'}
UNIT_OFF = {0xF3: 'INFO', 0xF5: 'NAV', 0xEF: 'SETUP', 0xF7: 'TEL',
            0xF9: 'NAME', 0xFB: 'MEDIA', 0xF1: 'CAR', 0xCF: 'RADIO'}

NEIL = {
    'Nav ON':   (0xFA, 0xEA, [0x67, 0x5E, 0xFA, 0xEA, 0xDF, 0xF2, 0xD9]),
    'Nav OFF':  (0xFE, 0xF5, [0x67, 0x5E, 0xFE, 0xF5, 0xDF, 0xF2, 0xDB]),
    'INFO ON':  (0xFA, 0xE6, [0x67, 0x5E, 0xFA, 0xE6, 0xDF, 0xF2, 0xD7]),
    'CAR ON':   (0xFA, 0xE2, [0x67, 0x5E, 0xFA, 0xE2, 0xBE, 0xF2, 0xD5]),
    'SETUP ON': (0xFA, 0xDE, [0x67, 0x5E, 0xFA, 0xDE, 0xBE, 0xF2, 0xD3]),
    'RADIO ON': (0xFA, 0x9E, [0x67, 0x5E, 0xFA, 0x9E, 0xDF, 0xF2, 0xB3]),
    'MEDIA ON': (0xFA, 0xF6, [0x67, 0x5E, 0xFA, 0xF6, 0xBE, 0xF2, 0xDF]),
    'NAME ON':  (0xFA, 0xF2, [0x67, 0x5E, 0xFA, 0xF2, 0xDF, 0xF2, 0xDD]),
    'TEL ON':   (0xFA, 0xEE, [0x67, 0x5E, 0xFA, 0xEE, 0xBE, 0xF2, 0xDB]),
}

print('=== Кадры Нила vs образы STX 10 02 FA/FE [unit] 10 03 cs ===')
ok = 0
for name, (ev, unit, observed) in NEIL.items():
    cs = (0x25 + ev + unit) & 0xFF
    img = image_of([0x10, 0x02, ev, unit, 0x10, 0x03, cs])
    match = img == strip00(observed)
    ok += match
    print('%-9s 10 02 %02X %02X 10 03 %02X -> образ %s  %s' % (
        name, ev, unit, cs, ' '.join('%02X' % b for b in img),
        'СОВПАДАЕТ' if match else 'не совпадает (Нил: %s)' % ' '.join('%02X' % b for b in strip00(observed))))
print('Совпало %d/%d' % (ok, len(NEIL)))

print()
print('=== Пересмотр «спонтанных» кадров стенда в формате mawart ===')
# ищем FA/FE-кадры (cs по конвенции), чьи образы = исторические кадры стенда
BENCH = {
    'спонт-3E (67 3E 8F BE F2 E5)': [0x67, 0x3E, 0x8F, 0xBE, 0xF2, 0xE5],
    'спонт-1E (67 1E F6 BE F2 41)': [0x67, 0x1E, 0xF6, 0xBE, 0xF2, 0x41],
    'фрагмент 67 9E DF (1-е нажатие)': [0x67, 0x9E, 0xDF],
}
for name, tgt in BENCH.items():
    tgt = strip00(tgt)
    hits = []
    for ev in (0xFA, 0xFE):
        for unit in list(UNIT_ON) + list(UNIT_OFF):
            cs = (0x25 + ev + unit) & 0xFF
            img = image_of([0x10, 0x02, ev, unit, 0x10, 0x03, cs])
            # точное совпадение или фрагмент целиком внутри образа
            full = img == tgt
            inside = any(img[s:s+len(tgt)] == tgt for s in range(len(img)-len(tgt)+1)) if len(tgt) <= len(img) else False
            # либо образ целиком внутри фрагмента (фрагмент длиннее из-за хвостов)
            rev = any(tgt[s:s+len(img)] == img for s in range(len(tgt)-len(img)+1)) if len(img) <= len(tgt) else False
            if full or inside or rev:
                hits.append((ev, unit, cs, img))
    print('--- %s' % name)
    for ev, unit, cs, img in hits:
        tbl = UNIT_ON.get(unit) or UNIT_OFF.get(unit)
        print('    10 02 %02X %02X 10 03 %02X  [%s %s]  образ: %s' % (
            ev, unit, cs, 'on' if ev == 0xFA else 'off', tbl, ' '.join('%02X' % b for b in img)))
    if not hits:
        print('    FA/FE-кадров с таким образом нет')

print()
print('=== Фрагмент первого нажатия 67 9E DF — RADIO? ===')
cs = (0x25 + 0xFA + 0x9E) & 0xFF
img = image_of([0x10, 0x02, 0xFA, 0x9E, 0x10, 0x03, cs])
print('10 02 FA 9E 10 03 %02X (RADIO on) -> образ: %s' % (cs, ' '.join('%02X' % b for b in img)))
