# Эксперимент: брутфорс "расширителя окна" — свип 70 00-1F в первые секунды
# (без ядовитых 11/12), затем непрерывные нажатия. Ищем команду, после которой
# события идут дольше 7с.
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

def cmd(ser, c, wait=0.15):
    ser.write((c + '\n').encode())
    time.sleep(0.05)
    return rd(ser, wait)

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(3.5)
ser.reset_input_buffer()
full_log = ['--- boot ---', rd(ser, 2.0)[-200:]]
full_log.append(cmd(ser, 'sniff on'))

# Ждём power-cycle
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
    print('Панель не ожила за 120с. ВКЛЮЧИ ПИТАНИЕ ПАНЕЛИ! Лог: live_log_sweep.txt')
    with open('live_log_sweep.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

print('Панель ожила — СВип 70-группы + ЖМИ КНОПКИ НЕПРЕРЫВНО 2 МИНУТЫ!')

# ФАЗА 1: свип 70 00-1F (без 11=shutdown, 12=enableKeys-глушитель) прямо в окне
sweep_log = []
for xx in range(0x00, 0x20):
    if xx in (0x11, 0x12):
        continue
    r = cmd(ser, 'cmd 70 %02X' % xx, wait=0.12)
    sweep_log.append(r)
    ack = 'ACK' if ('7E' in r or 'ACK' in r) else '.'
    print('  70 %02X -> %s' % (xx, ack))

full_log.append('--- СВИП 70-группы ---')
full_log.append(''.join(sweep_log))

# ФАЗА 2: нажатия 120с — события с таймстампами
print('--- ЖМИ КНОПКИ НЕПРЕРЫВНО 120с! ---')
full_log.append('--- ОКНО НАЖАТИЙ 120с ---')
tail = rd(ser, 120.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_sweep.txt', 'w', encoding='utf-8') as f:
    f.write(log)

# отчёт: таймлайн событий
lines = []
for line in tail.splitlines():
    if any(k in line for k in ('[BTN-IMG]', '[BTN]', '[RX @', '[WHEEL')):
        lines.append(line.strip())
print('\n'.join(lines[-60:]))
btns = [l for l in tail.splitlines() if '[BTN-IMG]' in l]
print()
print('==== ИТОГ: [BTN-IMG] за 120с: %d ====' % len(btns))
print('(если события есть после 10-й секунды — расширитель найден!)')
