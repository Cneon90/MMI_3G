# Полная таблица образов press/release для всех 17 кнопок ->
# обратная карта "байт образа -> id кнопки" для декодера в прошивке.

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

BTNS = [0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
        0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x18, 0x38]

press_map = {}
release_map = {}
print('id   press-кадр              образ                     release-кадр             образ')
for b in BTNS:
    cs_p = (0x25 + 0x30 + b) & 0xFF
    ip = image_of([0x10, 0x02, 0x30, b, 0x10, 0x03, cs_p])
    cs_r = (0x25 + 0x31 + b) & 0xFF
    ir = image_of([0x10, 0x02, 0x31, b, 0x10, 0x03, cs_r])
    press_map[ip[2]] = b
    release_map[ir[2]] = b
    print('%02X   10 02 30 %02X 10 03 %02X  %s   10 02 31 %02X 10 03 %02X  %s' % (
        b, b, cs_p, ' '.join('%02X' % x for x in ip), b, cs_r, ' '.join('%02X' % x for x in ir)))

print()
print('press-карта (байт образа -> кнопка):')
for k in sorted(press_map):
    print('  0x%02X -> 0x%02X' % (k, press_map[k]))
print('release-карта:')
for k in sorted(release_map):
    print('  0x%02X -> 0x%02X' % (k, release_map[k]))
