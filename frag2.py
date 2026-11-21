# Свежие фрагменты из лога 18:08 (первое нажатие!): 67 3E DF, 67 9E DF, 24.
# Поиск истинных кадров (1-payload, 2-payload), чьи образы содержат эти фрагменты.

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

def contains(img, frag):
    t = strip00(frag)
    for cut in (0, 1):
        tt = t[cut:]
        if not tt:
            continue
        for s in range(len(img) - len(tt) + 1):
            if img[s:s + len(tt)] == tt:
                return True
    return False

FRAGS = {
    '67 9E DF':        [0x67, 0x9E, 0xDF],
    '67 9E DF 24':     [0x67, 0x9E, 0xDF, 0x24],
    '9E DF 24':        [0x9E, 0xDF, 0x24],
    '67 3E DF (press?)': [0x67, 0x3E, 0xDF],
}

def semantic(p):
    p0 = p[0] if p else 0
    names = {0x79: 'power/state', 0x35: 'ACTIVATED', 0x38: 'event38/joy',
             0x40: 'wheel40+', 0x41: 'wheel40-', 0x50: 'wheel50+', 0x51: 'wheel50-',
             0xB1: 'poll', 0x60: 'illum', 0x68: 'setLight', 0x70: 'keys/shutdown'}
    if p0 in (0x30, 0x31):
        return '%s id=%02X' % ('PRESS' if p0 == 0x30 else 'RELEASE', p[1] if len(p) > 1 else 0)
    return names.get(p0, '')

print('=== 1-payload кадры (10 02 P 10 03 cs) с подходящим образом ===')
for name, frag in FRAGS.items():
    hits = []
    for p0 in range(256):
        cs = (0x25 + p0) & 0xFF
        img = image_of([0x10, 0x02, p0, 0x10, 0x03, cs])
        if contains(img, frag):
            hits.append((p0, cs, img))
    sem = [(h[0], h[1], h[2], semantic([h[0]])) for h in hits]
    inter = [h for h in sem if h[3]]
    print('--- %s: совпадений %d, осмысленных %d' % (name, len(hits), len(inter)))
    for p0, cs, img, s in inter[:8]:
        print('    10 02 %02X 10 03 %02X [%s]  образ: %s' % (
            p0, cs, s, ' '.join('%02X' % b for b in img)))

print('=== 2-payload кадры с образом, СОДЕРЖАЩИМ фрагмент ===')
for name, frag in FRAGS.items():
    hits = []
    for p0 in range(256):
        for p1 in range(256):
            cs = (0x25 + p0 + p1) & 0xFF
            img = image_of([0x10, 0x02, p0, p1, 0x10, 0x03, cs])
            if contains(img, frag):
                hits.append((p0, p1, cs, img))
    sem = [(h[0], h[1], h[2], h[3], semantic(h[:2])) for h in hits]
    inter = [h for h in sem if h[4]]
    print('--- %s: совпадений %d, осмысленных %d' % (name, len(hits), len(inter)))
    for p0, p1, cs, img, s in inter[:10]:
        print('    10 02 %02X %02X 10 03 %02X [%s]  образ: %s' % (
            p0, p1, cs, s, ' '.join('%02X' % b for b in img)))

print('=== Уточнение: press 0x10 (NEXT) полный образ ===')
cs = (0x25 + 0x30 + 0x10) & 0xFF
img = image_of([0x10, 0x02, 0x30, 0x10, 0x10, 0x03, cs])
print('10 02 30 10 10 03 %02X -> образ: %s' % (cs, ' '.join('%02X' % b for b in img)))
# и его release
cs = (0x25 + 0x31 + 0x10) & 0xFF
img = image_of([0x10, 0x02, 0x31, 0x10, 0x10, 0x03, cs])
print('10 02 31 10 10 03 %02X -> образ: %s' % (cs, ' '.join('%02X' % b for b in img)))
