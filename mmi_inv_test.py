# Проверка гипотезы "инверсия + сдвиг фрейминга" из ИИ-чата:
# даёт ли инвертированный/сдвинутый UART-декод кадры STX (10 02 ... 10 03)
# из наблюдаемых 67-кадров, или кадры STX из 67-кадров.

def bits_char(b, stops=2):
    bits = [0]                    # стартовый бит
    for i in range(8):
        bits.append((b >> i) & 1) # данные, LSB первым
    return bits + [1] * stops     # стоп-биты

def make_stream(seq, pre=10, post=10, stops=2, gap=0):
    s = [1] * pre
    for b in seq:
        s += bits_char(b, stops)
        s += [1] * gap
    s += [1] * post
    return s

def decode_stream(bits):
    # стандартный декодер: ждёт спад 1->0 (старт), 8 бит данных, проверка стопа
    out = []
    i, n = 0, len(bits)
    while i < n - 1:
        if bits[i] == 1 and bits[i + 1] == 0:
            if i + 10 >= n:
                break
            val = 0
            for k in range(8):
                val |= bits[i + 2 + k] << k
            stop1 = bits[i + 10] if i + 10 < n else 0
            out.append((val, stop1 == 1))
            i += 10
        else:
            i += 1
    return out

def fmt(dec):
    return ' '.join('%02X%s' % (v, '' if ok else '!') for v, ok in dec) or '(ничего)'

def run(name, seq, stops=2):
    print('=== %s ===' % name)
    print('  байты: %s' % ' '.join('%02X' % b for b in seq))
    s = make_stream(seq, stops=stops)
    print('  прямая полярность (как видит Mega):', fmt(decode_stream(s)))
    inv = [1 - x for x in s]
    for shift in range(-4, 5):
        t = inv[shift:] if shift > 0 else [1] * (-shift) + inv
        print('  ИНВЕРСИЯ, сдвиг %+d:' % shift, fmt(decode_stream(t)))

# A) "истинный" кадр по версии ИИ-чата: стартовый кадр панели 10 02 79 FF 10 03 9D
run('A: гипотеза ИИ: панель шлёт 10 02 79 FF 10 03 9D', [0x10, 0x02, 0x79, 0xFF, 0x10, 0x03, 0x9D])
print()
# B) наблюдаемый boot-ping: 00 67 1A 02 DF F2 C5 — если инверсия верна,
#    инвертированный декод обязан дать 10 02 ... 10 03
run('B: наблюдаемый boot-ping 00 67 1A 02 DF F2 C5', [0x00, 0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5])
print()
# C) наблюдаемый ответ на enableKeys
run('C: наблюдаемый ответ 67 2A DF F2 4B 00', [0x67, 0x2A, 0xDF, 0xF2, 0x4B, 0x00])
print()
# D) ACK: ИИ утверждает, что 7E = искажённый 0x06
run('D: гипотеза ИИ: панель шлёт 0x06', [0x06])
print()
run('E: наблюдаемый ACK панели 0x7E', [0x7E])
