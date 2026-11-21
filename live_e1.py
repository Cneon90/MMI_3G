# E1: enableKeys ВНУТРИ окна (+2с после оживания) -> 120с непрерывных нажатий.
# Poll уже выключен в прошивке. Цель: удержать поток событий открытым.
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

def cmd(ser, c, wait=0.6):
    ser.write((c + '\n').encode())
    time.sleep(0.1)
    return rd(ser, wait)

ser = serial.Serial(PORT, BAUD, timeout=0.5)
time.sleep(3.5)
ser.reset_input_buffer()
full_log = ['--- boot ---', rd(ser, 2.0)[-200:]]
full_log.append(cmd(ser, 'sniff on'))

# Ждём оживания панели (power-cycle юзером)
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
    print('Панель не ожила за 120с (power off/on?). Лог: live_log_e1.txt')
    with open('live_log_e1.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

print('Панель ожила — ЖМИ КНОПКИ НЕПРЕРЫВНО ~2 МИНУТЫ! enableKeys через 2с...')

# enableKeys на 2-й секунде после оживания (строго в окне)
while time.time() - t0 < 2.0:
    full_log.append(rd(ser, 0.5))
full_log.append('>>> keys на %.1f-й секунде (в окне!)' % (time.time() - t0))
full_log.append(cmd(ser, 'keys'))
print('enableKeys отправлен — продолжай жать!')

# 120с наблюдения с таймстампами событий
while time.time() - t0 < 122.0:
    dt = time.time() - t0
    chunk = rd(ser, 1.0)
    if chunk:
        full_log.append(chunk)
        for line in chunk.splitlines():
            if any(k in line for k in ('[BTN-IMG]', '[BTN]', '[RX @', '[WHEEL', '[MMI] event')):
                print('[%6.1fs] %s' % (dt, line.strip()))

ser.close()
log = '\n'.join(full_log)
with open('live_log_e1.txt', 'w', encoding='utf-8') as f:
    f.write(log)

btns = [l for l in log.splitlines() if '[BTN-IMG]' in l]
print()
print('==== ИТОГ: событий [BTN-IMG]: %d ====' % len(btns))
for b in btns:
    print('  ' + b.strip())
