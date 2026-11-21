# Дополнительное покрытие: 3-payload кадры, 8E1, и сравнение БЕЗ отбрасывания 00
# (щедрое к теории: 00-байты разрешены где угодно в выходе).

def bits_char(b, stops=2, parity=False):
    bits = [0]
    for i in range(8):
        bits.append((b >> i) & 1)
    if parity:
        p = 0
        for i in range(8):
            p ^= (b >> i) & 1
        bits.append(p)  # even parity
    return bits + [1] * stops

def make_stream(seq, pre=10, post=10, stops=2, parity=False, gap=0):
    s = [1] * pre
    for i, b in enumerate(seq):
        s += bits_char(b, stops, parity)
        if gap and i < len(seq) - 1:
            s += [1] * gap
    s += [1] * post
    return s

def decode_atmega(bits, resume=10):
    out = []
    i, n = 0, len(bits)
    while i < n - 10:
        if bits[i] == 1 and bits[i + 1] == 0:
            val = 0
            for k in range(8):
                val |= bits[i + 2 + k] << k
            out.append(val)
            i += resume
        else:
            i += 1
    return out

def strip00(seq):
    return [b for b in seq if b != 0]

def invert_decode(frame, stops=2, parity=False, gap=0, resume=10):
    inv = [1 - x for x in make_stream(frame, stops=stops, parity=parity, gap=gap)]
    return decode_atmega(inv, resume)

TARGETS = {
    'boot(st=02)':     [0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5],
    'resp-enableKeys': [0x67, 0x2A, 0xDF, 0xF2, 0x4B],
    'ping(st=06)':     [0x67, 0x1A, 0x06, 0x27, 0xC7],
    'spont-3E':        [0x67, 0x3E, 0x8F, 0xBE, 0xF2, 0xE5],
    'spont-1E':        [0x67, 0x1E, 0xF6, 0xBE, 0xF2, 0x41],
}

def check(matches, name, tag):
    if matches:
        print('  [%s|%s] СОВПАДЕНИЯ: %s' % (tag, name, matches[:10]))
        return True
    return False

total_hits = 0

# 1) 3-payload кадры 10 02 p0 p1 p2 10 03 cs, 8N2, щедрое сравнение (00 игнорируются)
print('=== 8N2, 3-payload, подмножество p2 (00-игнор) ===')
P2SET = [0x01, 0x10, 0x99, 0xFF, 0x38, 0x00]
for resume in (10, 1):
    for name, tgt in TARGETS.items():
        hits = []
        for p0 in range(256):
            for p1 in range(256):
                for p2 in P2SET:
                    cs = (0x25 + p0 + p1 + p2) & 0xFF
                    out = strip00(invert_decode([0x10, 0x02, p0, p1, p2, 0x10, 0x03, cs], 2, False, 0, resume))
                    if out == tgt:
                        hits.append('%02X %02X %02X' % (p0, p1, p2))
        total_hits += check(hits, name, 'r%d' % resume)

# 2) 8E1 (even parity), 1-2 payload, полное перебор
print('=== 8E1 (even parity), 1-2 payload (00-игнор) ===')
for resume in (10, 1):
    for name, tgt in TARGETS.items():
        hits = []
        for p0 in range(256):
            cs0 = (0x25 + p0) & 0xFF
            if strip00(invert_decode([0x10, 0x02, p0, 0x10, 0x03, cs0], 1, True, 0, resume)) == tgt:
                hits.append('%02X' % p0)
        for p0 in range(256):
            for p1 in range(256):
                cs = (0x25 + p0 + p1) & 0xFF
                if strip00(invert_decode([0x10, 0x02, p0, p1, 0x10, 0x03, cs], 1, True, 0, resume)) == tgt:
                    hits.append('%02X %02X' % (p0, p1))
        total_hits += check(hits, name, '8E1-r%d' % resume)

# 3) Сравнение с сохранением 00 как реальных выходных байтов (точное, 8N2, 1-2 payload)
print('=== 8N2, точное сравнение ВКЛЮЧАЯ 00-байты, 1-2 payload ===')
FULL_TARGETS = {
    'boot+00':     [0x00, 0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5],
    'boot-lead':   [0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5],
    'resp+00':     [0x67, 0x2A, 0xDF, 0xF2, 0x4B, 0x00],
    'resp':        [0x67, 0x2A, 0xDF, 0xF2, 0x4B],
    'ping+00':     [0x67, 0x1A, 0x06, 0x27, 0xC7, 0x00],
    'ping':        [0x67, 0x1A, 0x06, 0x27, 0xC7],
}
for resume in (10, 1):
    for name, tgt in FULL_TARGETS.items():
        hits = []
        for p0 in range(256):
            cs0 = (0x25 + p0) & 0xFF
            if invert_decode([0x10, 0x02, p0, 0x10, 0x03, cs0], 2, False, 0, resume) == tgt:
                hits.append('%02X' % p0)
        for p0 in range(256):
            for p1 in range(256):
                cs = (0x25 + p0 + p1) & 0xFF
                if invert_decode([0x10, 0x02, p0, p1, 0x10, 0x03, cs], 2, False, 0, resume) == tgt:
                    hits.append('%02X %02X' % (p0, p1))
        total_hits += check(hits, name, 'exact-r%d' % resume)

print('=== ИТОГ: совпадений за всё время: %d ===' % total_hits)
