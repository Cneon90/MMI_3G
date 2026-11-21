# Финальный раунд: ждём power-cycle (90с) -> [HAND] -> btncap 60с (нажатия кнопок)
# -> DFS-декод каждого события.
import serial, time, re, sys

PORT = 'COM3'
BAUD = 115200

def rd(ser, seconds):
    end = time.time() + seconds
    out = b''
    while time.time() < end:
        chunk = ser.read(16384)
        if chunk:
            out += chunk
    return out.decode('utf-8', 'replace')

def cmd(ser, c, wait=0.6):
    ser.write((c + '\n').encode())
    time.sleep(0.1)
    return rd(ser, wait)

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

def invert_decode_full(frame):
    s = [1] * 10
    for b in frame:
        s += bits_char(b)
    s += [1] * 10
    return strip00([v for v, _ in decode_pos([1 - x for x in s])])

def partial_latches(payload):
    true_bits = [1] * 10 + bits_char(0x10) + bits_char(0x02)
    for b in payload:
        true_bits += bits_char(b)
    n_chars = len(true_bits)
    return [v for v, e in decode_pos([1 - x for x in true_bits]) if e < n_chars]

def dfs_solve(target, max_payload=4):
    results = []
    def rec(payload):
        if invert_decode_full([0x10, 0x02] + payload + [0x10, 0x03, (0x25 + sum(payload)) & 0xFF]) == target:
            results.append(list(payload))
        if len(payload) >= max_payload:
            return
        pl = partial_latches(payload)
        if pl != target[:len(pl)]:
            return
        for nxt in range(256):
            rec(payload + [nxt])
    rec([])
    return results

def parse_blocks(log):
    blocks = []
    cur = None
    for line in log.splitlines():
        if '========' in line and ('событие' in line or 'ёюс√Єшх' in line):
            cur = {}
            blocks.append(cur)
            continue
        if cur is not None:
            m = re.search(r'прямая полярность\): ([0-9A-F ]+)', line)
            if not m:
                m = re.search(r'яюы ЁэюёЄ№\): ([0-9A-F ]+)', line)
            if m:
                cur['direct'] = [int(x, 16) for x in m.group(1).split()]
                continue
            m = re.search(r'ИНВЕРСИЯ[^:]*\): ([0-9A-F ]+)', line)
            if not m:
                m = re.search(r'╚═┬┼╨╤╚▀[^:]*\): ([0-9A-F ]+)', line)
            if m:
                cur['inv'] = [int(x, 16) for x in m.group(1).split()]
    return blocks

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(3.5)
ser.reset_input_buffer()
full_log = ['--- boot ---', rd(ser, 2.0)[-200:]]
full_log.append(cmd(ser, 'sniff on'))

# Ждём power-cycle панели (90с). Панель после включения свободно пингует 1 Гц,
# [HAND] сам пошлёт enableKeys, keep-alives (ka/j794) включены по умолчанию.
saw = False
end = time.time() + 90.0
while time.time() < end:
    tail = rd(ser, 2.0)
    full_log.append(tail)
    if '[RX' in tail:
        saw = True
        break

if not saw:
    print('Панель не ожила за 90с (power off/on не сделан?). Лог: live_log_final.txt')
    with open('live_log_final.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

full_log.append('--- панель ожила, 4с прогрева ---')
full_log.append(rd(ser, 4.0))

full_log.append('--- btncap: ЖМИ КНОПКИ 60с ---')
cmd(ser, 'btncap', 0.3)
btn_log = rd(ser, 62.0)
full_log.append(btn_log)

full_log.append(cmd(ser, 'wake'))
full_log.append(rd(ser, 5.0))
ser.close()

log = '\n'.join(full_log)
with open('live_log_final.txt', 'w', encoding='utf-8') as f:
    f.write(log)

print(btn_log[-3800:])
print('==== РАЗБОР СОБЫТИЙ ====')
seen = set()
for idx, blk in enumerate(parse_blocks(log), 1):
    for kind in ('direct', 'inv'):
        seq = blk.get(kind)
        if not seq:
            continue
        s = ' '.join('%02X' % b for b in seq)
        if (kind, s) in seen:
            print('#%d %s %s -> повтор' % (idx, kind, s))
            continue
        seen.add((kind, s))
        sols = dfs_solve(strip00(seq))
        if sols:
            for p in sols[:3]:
                cs = (0x25 + sum(p)) & 0xFF
                print('#%d %s %s -> ИСТИННЫЙ: 10 02 %s 10 03 %02X' % (
                    idx, kind, s, ' '.join('%02X' % b for b in p), cs))
        else:
            print('#%d %s %s -> решений DFS нет' % (idx, kind, s))
