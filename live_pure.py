# ЧИСТЫЙ РЕЖИМ MAWART: панели только мгновенный ACK 0x06 (никаких ka/poll/illum).
# power-cycle (90с) -> глушим все наши кадры -> 120с нажатий -> отчёт.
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
next_wake = time.time() + 12.0
while time.time() < end:
    tail = rd(ser, 1.0)
    full_log.append(tail)
    if '[RX' in tail:
        saw = True
        break
    if time.time() >= next_wake:
        full_log.append('>>> wake (BREAK-пробуждение)')
        full_log.append(cmd(ser, 'wake', 0.3))
        next_wake = time.time() + 12.0

if not saw:
    print('Панель не ожила за 90с (power off/on?). Лог: live_log_pure.txt')
    with open('live_log_pure.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

# ЧИСТЫЙ РЕЖИМ: только мгновенный ACK 0x06 + декодер событий
for c in ('hand off', 'ping30 off', 'j794 off'):
    full_log.append('>>> ' + c)
    full_log.append(cmd(ser, c))

print('ЧИСТЫЙ РЕЖИМ ВКЛЮЧЁН — ЖМИ КНОПКИ НЕПРЕРЫВНО ~2 МИНУТЫ!')
full_log.append('--- ОКНО НАЖАТИЙ 120с (только ACK, никаких наших кадров) ---')
tail = rd(ser, 120.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_pure.txt', 'w', encoding='utf-8') as f:
    f.write(log)

lines = []
for line in tail.splitlines():
    if any(k in line for k in ('[BTN-IMG]', '[BTN]', '[WHEEL', '[RX @', '[TX]', '[TX @', '[HAND', '[MMI] event')):
        lines.append(line.strip())
print('\n'.join(lines[-90:]))
btns = [l for l in tail.splitlines() if '[BTN-IMG]' in l]
downs = [l for l in btns if 'DOWN' in l]
print()
print('==== ИТОГ: [BTN-IMG] всего %d (DOWN %d / UP %d), burst-ов панели %d ====' % (
    len(btns), len(downs), len(btns) - len(downs), tail.count('[RX @')))
