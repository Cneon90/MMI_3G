# Эксперимент: ACKed-команды (70 00/01/05/15/16/17/1C) связкой в окне
# + illum 650мс + нажатия. Ищем: продолжится ли стрим после 7с.
import serial, time, sys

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

def cmd(ser, c, wait=0.12):
    ser.write((c + '\n').encode())
    time.sleep(0.05)
    return rd(ser, wait)

ACKED = ['70 00', '70 01', '70 05', '70 15', '70 16', '70 17', '70 1C']

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(3.5)
ser.reset_input_buffer()
full_log = ['--- boot ---', rd(ser, 2.0)[-200:]]
ser.write(b'sniff on\n'); time.sleep(0.2)

saw = False
t0 = None
end = time.time() + 120.0
while time.time() < end:
    tail = rd(ser, 1.0)
    full_log.append(tail)
    if '[RX' in tail:
        saw = True
        t0 = time.time()
        break

if not saw:
    print('Панель не ожила за 120с — ВКЛЮЧИ ПИТАНИЕ ПАНЕЛИ! Лог: live_log_ack.txt')
    with open('live_log_ack.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

print('Панель ожила — шлю ACKed-команды связкой, ЖМИ КНОПКИ НЕПРЕРЫВНО 2 МИНУТЫ!')

# ФАЗА 1: связка ACKed-команд + illum сразу после оживания (в окне)
for c in ACKED:
    full_log.append('>>> cmd ' + c)
    full_log.append(cmd(ser, 'cmd ' + c))

# ФАЗА 2: illum 650мс цикл (быстрый, в главном потоке — чередуем с чтением)
full_log.append('--- illum 650мс + ЖМИ КНОПКИ 120с ---')
last_illum = time.time()
tail_log = []
while time.time() - t0 < 120.0:
    chunk = rd(ser, 0.25)
    if chunk:
        tail_log.append(chunk)
        full_log.append(chunk)
        for line in chunk.splitlines():
            if '[BTN-IMG]' in line or '[BTN]' in line:
                print('[%6.1fs] %s' % (time.time() - t0, line.strip()))
    if time.time() - last_illum >= 0.65:
        ser.write(b'illum FF\n')
        last_illum = time.time()

ser.close()
log = '\n'.join(full_log)
with open('live_log_ack.txt', 'w', encoding='utf-8') as f:
    f.write(log)

tail = '\n'.join(tail_log)
lines = []
for line in tail.splitlines():
    if any(k in line for k in ('[BTN-IMG]', '[BTN]', '[RX @', '[WHEEL')):
        lines.append(line.strip())
print('\n'.join(lines[-50:]))
btns = [l for l in tail.splitlines() if '[BTN-IMG]' in l]
print()
print('==== ИТОГ: [BTN-IMG] за окно нажатий: %d ====' % len(btns))
