# Финальная проверка: power-cycle (90с) -> 120с окно нажатий -> отчёт по каждому событию.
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

saw = False
end = time.time() + 90.0
while time.time() < end:
    tail = rd(ser, 2.0)
    full_log.append(tail)
    if '[RX' in tail:
        saw = True
        break

if not saw:
    print('Панель не ожила за 90с (power off/on?). Лог: live_log_final2.txt')
    with open('live_log_final2.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

full_log.append('--- панель ожила, прогрев 3с ---')
full_log.append(rd(ser, 3.0))

full_log.append('--- ОКНО НАЖАТИЙ 120с: жми все кнопки подряд! ---')
tail = rd(ser, 120.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_final2.txt', 'w', encoding='utf-8') as f:
    f.write(log)

lines = []
for line in tail.splitlines():
    if any(k in line for k in ('[BTN-IMG]', '[BTN]', '[WHEEL', '[RX @', '[TX @', '[HAND', '[MMI] event', '[POLL]')):
        lines.append(line.strip())
print('\n'.join(lines[-100:]))
btns = [l for l in tail.splitlines() if '[BTN-IMG]' in l]
print()
print('==== ИТОГ: событий [BTN-IMG]: %d ====' % len(btns))
downs = [l for l in btns if 'DOWN' in l]
ups = [l for l in btns if 'UP' in l]
print('DOWN: %d, UP: %d' % (len(downs), len(ups)))
