# РЕШАЮЩИЙ ТЕСТ гипотезы инверсии: существует ли кадр STX (10 02 P 10 03 cs),
# который при инверсии уровней и стандартном декодировании даёт НАБЛЮДАЕМЫЕ 67-кадры?
# Перебор всех payload с ВАЛИДНОЙ контрольной суммой cs = 0x25 + sum(payload).

def bits_char(b, stops=2):
    bits = [0]
    for i in range(8):
        bits.append((b >> i) & 1)
    return bits + [1] * stops

def make_stream(seq, pre=10, post=10, stops=2, gap=0):
    s = [1] * pre
    for i, b in enumerate(seq):
        s += bits_char(b, stops)
        if gap and i < len(seq) - 1:
            s += [1] * gap
    s += [1] * post
    return s

def decode_atmega(bits, resume=10):
    # Модель приёмника ATmega: спад 1->0 = старт; 8 бит; стоп; FE-байт всё равно
    # выдаётся; после latch продолжаем с позиции стоп-бита (resume) и ждём
    # СЛЕДУЮЩИЙ спад (внутри принятого кадра спады пропускаются).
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

def invert_decode(frame, stops=2, gap=0, resume=10):
    s = make_stream(frame, stops=stops, gap=gap)
    inv = [1 - x for x in s]
    return decode_atmega(inv, resume)

# Наблюдаемые кадры (ведущий/хвостовой 00 = break-артефакт, отрезаем)
TARGETS = {
    'boot(st=02)':      [0x67, 0x1A, 0x02, 0xDF, 0xF2, 0xC5],
    'resp-enableKeys':  [0x67, 0x2A, 0xDF, 0xF2, 0x4B],
    'ping(st=06)':      [0x67, 0x1A, 0x06, 0x27, 0xC7],
    'spont-3E':         [0x67, 0x3E, 0x8F, 0xBE, 0xF2, 0xE5],
    'spont-1E':         [0x67, 0x1E, 0xF6, 0xBE, 0xF2, 0x41],
}

for stops in (2, 1):
    for gap in (0,):
        for resume in (10, 1):
            print('=== stops=%d gap=%d resume=%d ===' % (stops, gap, resume))
            found_any = False
            for name, tgt in TARGETS.items():
                matches = []
                for p0 in range(256):
                    cs0 = (0x25 + p0) & 0xFF
                    # 1-payload
                    out = strip00(invert_decode([0x10, 0x02, p0, 0x10, 0x03, cs0], stops, gap, resume))
                    if out == tgt:
                        matches.append((p0,))
                for p0 in range(256):
                    for p1 in range(256):
                        cs = (0x25 + p0 + p1) & 0xFF
                        out = strip00(invert_decode([0x10, 0x02, p0, p1, 0x10, 0x03, cs], stops, gap, resume))
                        if out == tgt:
                            matches.append((p0, p1))
                if matches:
                    found_any = True
                    print('  [%s] совпадения: %s' % (name, ['%02X %02X' % m if len(m)==2 else '%02X' % m[0] for m in matches][:12]))
                else:
                    print('  [%s] СОВПАДЕНИЙ НЕТ' % name)
            print('  --> %s' % ('есть совпадения' if found_any else 'ни одного кадра STX не даёт наблюдаемые байты'))

# Тест ACK: какой одиночный байт при инверсии даёт 0x7E?
print('=== ACK: инверсия одиночных байтов ===')
for stops in (2, 1):
    inv06 = strip00(invert_decode([0x06], stops))
    b7e = [b for b in range(256) if strip00(invert_decode([b], stops)) == [0x7E]]
    print('  stops=%d: invert(0x06)=%s ; байты, дающие 7E: %s' % (
        stops, ' '.join('%02X' % b for b in inv06), ' '.join('%02X' % b for b in b7e) or 'нет'))
