# DFS v2: корректный pruning (частичные кадры БЕЗ ETX, валидация только
# "завершённых" защёлок, чьё окно целиком внутри построенных битов).

def bits_char(b):
    bits = [0]
    for i in range(8):
        bits.append((b >> i) & 1)
    p = 0
    for i in range(8):
        p ^= (b >> i) & 1
    bits.append(p)  # even parity (8E1)
    bits.append(1)  # stop
    return bits     # 11 бит

def decode_pos(bits):
    """Декодер ATmega: спад 1->0 = старт, 8 бит данных, latch, продолжение с +10.
       Возвращает (значение, индекс_последнего_битa_данных)."""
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

def full_frame(payload):
    return [0x10, 0x02] + list(payload) + [0x10, 0x03, (0x25 + sum(payload)) & 0xFF]

def invert_decode_full(frame):
    s = [1] * 10
    for b in frame:
        s += bits_char(b)
    s += [1] * 10  # пост-idiл: истинный HIGH -> инверсный LOW (break)
    return strip00([v for v, _ in decode_pos([1 - x for x in s])])

def partial_latches(payload):
    """Защёлки, чьё окно данных целиком внутри 10 02 + payload (без ETX).
       Это неубывающий префикс полной цепочки — по ним корректен pruning."""
    true_bits = [1] * 10 + bits_char(0x10) + bits_char(0x02)
    for b in payload:
        true_bits += bits_char(b)
    n_chars = len(true_bits)
    latches = [(v, e) for v, e in decode_pos([1 - x for x in true_bits]) if e < n_chars]
    return [v for v, _ in latches]

def dfs_solve(target, max_payload=6):
    results = []
    def rec(payload):
        # 1) полный кадр текущей длины
        out = invert_decode_full(full_frame(payload))
        if out == target:
            results.append(list(payload))
        # 2) pruning по завершённым защёлкам частичного кадра
        if len(payload) >= max_payload:
            return
        pl = partial_latches(payload)
        if pl != target[:len(pl)]:
            return
        for nxt in range(256):
            rec(payload + [nxt])
    rec([])
    return results

TARGETS = {
    'наш boot':            [0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5],
    'resp enableKeys':     [0x67, 0x2A, 0xDF, 0xF2, 0x4B],
    'ping st=06':          [0x67, 0x1A, 0x06, 0x27, 0xC7],
    'спонт-3E':            [0x67, 0x3E, 0x8F, 0xBE, 0xF2, 0xE5],
    'спонт-1E':            [0x67, 0x1E, 0xF6, 0xBE, 0xF2, 0x41],
    'Neil poll J794':      [0x67, 0x3A, 0xFD, 0xFF, 0xFF, 0xFF, 0xFF, 0xDF, 0xF2, 0x53],
    'Neil Nav ON':         [0x67, 0x5E, 0xFA, 0xEA, 0xDF, 0xF2, 0xD9],
    'Neil Nav OFF':        [0x67, 0x5E, 0xFE, 0xF5, 0xDF, 0xF2, 0xDB],
    'Neil INFO ON':        [0x67, 0x5E, 0xFA, 0xE6, 0xDF, 0xF2, 0xD7],
    'Neil CAR ON':         [0x67, 0x5E, 0xFA, 0xE2, 0xBE, 0xF2, 0xD5],
    'Neil SETUP ON':       [0x67, 0x5E, 0xFA, 0xDE, 0xBE, 0xF2, 0xD3],
    'Neil RADIO ON':       [0x67, 0x5E, 0xFA, 0x9E, 0xDF, 0xF2, 0xB3],
    'Neil MEDIA ON':       [0x67, 0x5E, 0xFA, 0xF6, 0xBE, 0xF2, 0xDF],
    'Neil NAME ON':        [0x67, 0x5E, 0xFA, 0xF2, 0xDF, 0xF2, 0xDD],
    'Neil TEL ON':         [0x67, 0x5E, 0xFA, 0xEE, 0xBE, 0xF2, 0xDB],
}

print('=== DFS v2: истинные STX-кадры (инверсия, 8E1, cs=0x25+sum) ===')
for name, tgt in TARGETS.items():
    mp = 6 if len(tgt) >= 8 else 4
    sols = dfs_solve(tgt, mp)
    if sols:
        for p in sols[:8]:
            cs = (0x25 + sum(p)) & 0xFF
            print('  [%-18s] TRUE: 10 02 %s 10 03 %02X' % (
                name, ' '.join('%02X' % b for b in p), cs))
        if len(sols) > 8:
            print('  [%-18s] ... всего решений: %d' % (name, len(sols)))
    else:
        print('  [%-18s] решений нет (payload<=%d)' % (name, mp))
