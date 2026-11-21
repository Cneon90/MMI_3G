# Финал: ждём power-cycle (90с) -> poll -> 45с окно нажатий кнопок -> отчёт.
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
    print('Панель не ожила (power off/on не сделан). Лог: live_log_press.txt')
    with open('live_log_press.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

full_log.append('--- панель ожила, прогрев 4с ---')
full_log.append(rd(ser, 4.0))
full_log.append('>>> poll')
full_log.append(cmd(ser, 'poll', 2.0))

full_log.append('--- ОКНО НАЖАТИЙ 45с ---')
tail = rd(ser, 45.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_press.txt', 'w', encoding='utf-8') as f:
    f.write(log)

lines = []
for line in (full_log[-1] + tail).splitlines():
    if any(k in line for k in ('[RX', '[TX', '[POLL', '[BTN', '[WHEEL', '[HAND', '[MMI] event')):
        lines.append(line.strip())
print('\n'.join(lines[-80:]))
print()
print('Байт от панели за окно нажатий:', tail.count('[RX'))
