# Анализ фрагментов из свежего лога юзера: какие истинные STX-кадры дают
# инверсионные образы, СОДЕРЖАЩИЕ эти фрагменты (8E1-инверсия, resume=10).
# Плюс: как выглядит образ нашего poll-кадра (гипотеза эха).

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

FRAGS = {
    'FA FD 31 (нажатия?)':   [0xFA, 0xFD, 0x31],
    '67 FA FD 31':           [0x67, 0xFA, 0xFD, 0x31],
    '67 F2 53':              [0x67, 0xF2, 0x53],
    '67 F2 00':              [0x67, 0xF2, 0x00],
    '67 FE DF':              [0x67, 0xFE, 0xDF],
    '67 06 00':              [0x67, 0x06, 0x00],
    '00 67 DF':              [0x00, 0x67, 0xDF],
    '2A DF 69':              [0x2A, 0xDF, 0x69],
}

def semantic(payload):
    p0 = payload[0]
    if p0 == 0x79: return 'power/state ping'
    if p0 == 0x35: return 'ACTIVATED'
    if p0 in (0x30, 0x31): return 'КНОПКА %s id=%02X' % ('press' if p0 == 0x30 else 'release', payload[1] if len(payload) > 1 else 0)
    if p0 == 0x38: return 'джойстик/событие 38'
    if p0 in (0x40, 0x41, 0x50, 0x51): return 'колесо'
    if p0 == 0xB1: return 'poll головы'
    if p0 == 0x60: return 'illumination'
    if p0 == 0x68: return 'setLight'
    return ''

print('=== Поиск кадров, чьи образы содержат фрагменты ===')
for name, frag in FRAGS.items():
    hits = []
    for p0 in range(256):
        for p1 in range(256):
            payload = [p0, p1]
            cs = (0x25 + p0 + p1) & 0xFF
            img = image_of([0x10, 0x02, p0, p1, 0x10, 0x03, cs])
            # фрагмент целиком или без ведущего 67 (ресинк может съесть первый байт)
            tgt = strip00(frag)
            joined = False
            for cut in (0, 1):
                t = tgt[cut:]
                if not t:
                    continue
                for s in range(len(img) - len(t) + 1):
                    if img[s:s + len(t)] == t:
                        joined = True
                        break
                if joined:
                    break
            if joined:
                hits.append((payload, cs, img))
    sem = [(p, c, img, semantic(p)) for p, c, img in hits]
    interesting = [h for h in sem if h[3]]
    print('--- %s: совпадений %d, осмысленных %d' % (name, len(hits), len(interesting)))
    for p, c, img, s in interesting[:10]:
        print('    10 02 %s 10 03 %02X  [%s]' % (' '.join('%02X' % b for b in p), c, s))
        print('      образ: %s' % ' '.join('%02X' % b for b in img))

print()
print('=== Образ нашего poll-кадра (гипотеза эха) ===')
img = image_of([0x10, 0x02, 0xB1, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x03, 0xD6])
print('poll 10 02 B1 00 00 00 00 00 10 03 D6 -> образ: %s' % ' '.join('%02X' % b for b in img))

print()
print('=== Образы кадров нажатий 30 XX и 31 XX (для сверки с логом) ===')
for ev, name in ((0x30, 'press'), (0x31, 'release')):
    for btn in (0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x0A, 0x0F, 0x10, 0x18, 0x38):
        cs = (0x25 + ev + btn) & 0xFF
        img = image_of([0x10, 0x02, ev, btn, 0x10, 0x03, cs])
        print('%s %02X: образ %s' % (name, btn, ' '.join('%02X' % b for b in img)))
