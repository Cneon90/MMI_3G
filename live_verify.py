# Живая проверка, фаза 6: capture на boot-пинге (пользователь делает power off/on)
# + btncap на нажатиях кнопок (пользователь жмёт). Разбор обеих полярностей.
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

def parse_cap(log):
    res = {}
    for kind, pat in (('direct', r'\[CAP\] байты \(прямая полярность\): ([0-9A-F ]+)'),
                      ('inv',    r'\[CAP\] байты \(ИНВЕРСИЯ[^:]*\): ([0-9A-F ]+)')):
        for m in re.findall(pat, log):
            res.setdefault(kind, []).extend([int(x, 16) for x in m.split()])
    return res

def find_stx(seq):
    out = []
    for i in range(len(seq) - 4):
        if seq[i] == 0x10 and seq[i + 1] == 0x02:
            for j in range(i + 2, len(seq) - 2):
                if seq[j] == 0x10 and seq[j + 1] == 0x03:
                    payload = seq[i + 2:j]
                    cs = seq[j + 2]
                    if payload and cs == (0x25 + sum(payload)) & 0xFF:
                        out.append((payload, cs))
                    break
    return out

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(3.5)
ser.reset_input_buffer()
full_log = ['--- boot ---', rd(ser, 2.0)[-300:]]
full_log.append(cmd(ser, 'sniff on'))

# Чистая линия: глушим свои передачи (boot-пинги панели останутся единственным трафиком)
for c in ('hand off', 'ping30 off', 'j794 off'):
    full_log.append('>>> ' + c)
    full_log.append(cmd(ser, c))

# ФАЗА A: capture ждёт burst — пользователь делает power off/on панели
full_log.append('--- capture A: жду power-cycle панели (до 26с) ---')
cmd(ser, 'capture', 0.3)
full_log.append(rd(ser, 27.0))

# Панель могла уснуть за время тишины: возвращаем keep-alive и будим BREAK'ом
for c in ('ping30 on', 'j794 on', 'wake'):
    full_log.append('>>> ' + c)
    full_log.append(cmd(ser, c))
full_log.append('--- пауза 6с (оживляем панель) ---')
full_log.append(rd(ser, 6.0))

# ФАЗА B: btncap — пользователь жмёт кнопки подряд (до 6 событий за 60с)
full_log.append('--- btncap: жду нажатия кнопок (60с) ---')
cmd(ser, 'btncap', 0.3)
full_log.append(rd(ser, 62.0))

for c in ('hand on', 'wake'):
    full_log.append('>>> ' + c)
    full_log.append(cmd(ser, c))
full_log.append(rd(ser, 4.0))

ser.close()

log = '\n'.join(full_log)
with open('live_log.txt', 'w', encoding='utf-8') as f:
    f.write(log)

print(log[-4200:])
res = parse_cap(log)
print('==== РАЗБОР ====')
for kind in ('direct', 'inv'):
    if kind in res:
        seq = res[kind]
        print('%s: %s' % (kind, ' '.join('%02X' % b for b in seq)))
        for payload, cs in find_stx(seq):
            print('  ВАЛИДНЫЙ STX: 10 02 %s 10 03 %02X' % (' '.join('%02X' % b for b in payload), cs))
