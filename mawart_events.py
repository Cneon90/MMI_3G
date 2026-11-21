# Образы НОВЫХ типов кадров из mawart: heartbeat (0x33) и ack (0x72) —
# и сверка с нашими повторяющимися фрагментами (67 F2 00, 67 F2 53, 67 F2).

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

def image_of(frame):
    s = [1] * 10
    for b in frame:
        s += bits_char(b)
    s += [1] * 10
    return [v for v, _ in decode_pos([1 - x for x in s])]

CANDIDATES = {
    'heartbeat 10 02 33 10 03 58': [0x10, 0x02, 0x33, 0x10, 0x03, 0x58],
    'ack       10 02 72 10 03 97': [0x10, 0x02, 0x72, 0x10, 0x03, 0x97],
    'heartbeat 10 02 33 33 10 03 8B': [0x10, 0x02, 0x33, 0x33, 0x10, 0x03, 0x8B],
    'ack       10 02 72 72 10 03 E1': [0x10, 0x02, 0x72, 0x72, 0x10, 0x03, 0xE1],
}
for name, fr in CANDIDATES.items():
    print('%s -> образ: %s' % (name, ' '.join('%02X' % b for b in image_of(fr))))

print()
print('=== Перебор 1-payload кадров, чьи образы СОДЕРЖАТ наши фрагменты ===')
FRAGS = {'67 F2 00': [0x67, 0xF2, 0x00], '67 F2 53': [0x67, 0xF2, 0x53], '67 F2': [0x67, 0xF2]}
for name, frag in FRAGS.items():
    hits = []
    for p0 in range(256):
        cs = (0x25 + p0) & 0xFF
        img = image_of([0x10, 0x02, p0, 0x10, 0x03, cs])
        t = [x for x in frag if x != 0x00]
        for s in range(len(img) - len(t) + 1):
            if img[s:s + len(t)] == t:
                hits.append((p0, cs, img))
                break
    print('--- %s: %d совпадений' % (name, len(hits)))
    for p0, cs, img in hits:
        tag = {0x33: 'HEARTBEAT!', 0x72: 'ACK!'}.get(p0, '')
        mark = ' <<<< ' + tag if tag else ''
        print('    10 02 %02X 10 03 %02X%s  образ: %s' % (
            p0, cs, mark, ' '.join('%02X' % b for b in img)))
