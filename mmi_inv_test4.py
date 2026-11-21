# Финальная проверка теории инверсии (8E1, even parity):
# 1) таблица инверсии одиночных байтов (что читается как 0x7E?)
# 2) DFS-декодер: находит ИСТИННЫЙ STX-кадр для ЛЮБОГО наблюдаемого потока
#    (любая длина payload), включая кадры Neilsproject из реальной машины.

def bits_char(b, parity=True):
    bits = [0]
    for i in range(8):
        bits.append((b >> i) & 1)
    if parity:
        p = 0
        for i in range(8):
            p ^= (b >> i) & 1
        bits.append(p)
    bits.append(1)  # stop
    return bits      # 8E1 = 11 бит

def decode_atmega(bits):
    # приёмник: спад 1->0 = старт, 8 бит данных, после latch продолжаем с +10
    out = []
    i, n = 0, len(bits)
    while i < n - 10:
        if bits[i] == 1 and bits[i + 1] == 0:
            val = 0
            for k in range(8):
                val |= bits[i + 2 + k] << k
            out.append(val)
            i += 10
        else:
            i += 1
    return out

def invert_decode(frame):
    s = [1] * 10
    for b in frame:
        s += bits_char(b)
    s += [1] * 10
    return [b for b in decode_atmega([1 - x for x in s]) if b != 0]

# --- 1) какой байт панель шлёт, чтобы мы прочитали 0x7E? ---
print('=== Инверсия одиночных байтов (8E1): читаемое <- истинный ===')
for true_b in (0x06, 0x03, 0x7E, 0x35):
    print('  истинный %02X -> читаем %s' % (true_b, ' '.join('%02X' % x for x in invert_decode([true_b]))))
inv7e = [b for b in range(256) if invert_decode([b]) == [0x7E]]
print('  байты, читающиеся как 7E: %s' % ' '.join('%02X' % b for b in inv7e))

# --- 2) DFS: истинный STX-кадр (10 02 P... 10 03 cs) для наблюдаемого потока ---
def dfs_solve(target, max_payload=8):
    """Найти все payload P (1..max_payload), что invert_decode(10 02 P 10 03 cs) == target.
       Декодер каузален (resume=10), поэтому pruning по префиксу корректен."""
    results = []

    def prefix_ok(true_frame):
        out = invert_decode(true_frame)
        t = target
        if len(out) < len(t):
            # префикс: выход пока короче — сравниваем что есть
            return out == t[:len(out)]
        return out[:len(t)] == t

    def rec(payload):
        frame = [0x10, 0x02] + payload + [0x10, 0x03, (0x25 + sum(payload)) & 0xFF]
        if not prefix_ok(frame):
            return
        out = invert_decode(frame)
        if out == target:
            results.append(list(payload))
            return
        if len(payload) >= max_payload:
            return
        for nxt in range(256):
            rec(payload + [nxt])

    for first in range(256):
        rec([first])
    return results

TARGETS = {
    'boot (наш)':          [0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5],
    'resp enableKeys':     [0x67, 0x2A, 0xDF, 0xF2, 0x4B],
    'ping st=06':          [0x67, 1 - 1 + 0x1A if False else 0x1A, 0x06, 0x27, 0xC7],
    'spont-3E':            [0x67, 0x3E, 0x8F, 0xBE, 0xF2, 0xE5],
    'spont-1E':            [0x67, 0x1E, 0xF6, 0xBE, 0xF2, 0x41],
    'Neil: poll J794':     [0x67, 0x3A, 0xFD, 0xFF, 0xFF, 0xFF, 0xFF, 0xDF, 0xF2, 0x53],
    'Neil: Nav ON':        [0x67, 0x5E, 0xFA, 0xEA, 0xDF, 0xF2, 0xD9],
    'Neil: Nav OFF':       [0x67, 0x5E, 0xFE, 0xF5, 0xDF, 0xF2, 0xDB],
    'Neil: INFO ON':       [0x67, 0x5E, 0xFA, 0xE6, 0xDF, 0xF2, 0xD7],
    'Neil: CAR ON':        [0x67, 0x5E, 0xFA, 0xE2, 0xBE, 0xF2, 0xD5],
    'Neil: RADIO ON':      [0x67, 0x5E, 0xFA, 0x9E, 0xDF, 0xF2, 0xB3],
    'Neil: MEDIA ON':      [0x67, 0x5E, 0xFA, 0xF6, 0xBE, 0xF2, 0xDF],
}

print('=== DFS: истинные STX-кадры (8E1-инверсия, cs=0x25+sum) ===')
for name, tgt in TARGETS.items():
    sols = dfs_solve(tgt, max_payload=6)
    if sols:
        for p in sols[:6]:
            cs = (0x25 + sum(p)) & 0xFF
            print('  [%s] TRUE: 10 02 %s 10 03 %02X' % (
                name, ' '.join('%02X' % b for b in p), cs))
    else:
        print('  [%s] решения не найдено (payload<=6)' % name)
