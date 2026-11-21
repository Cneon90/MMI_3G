# ТЕСТ 650мс: illum FF каждые 650мс (как KeepPlayingSignal головы!) + нажатия.
import serial, time, sys, threading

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
    print('Панель не ожила за 120с — ВКЛЮЧИ ПИТАНИЕ ПАНЕЛИ! Лог: live_log_650.txt')
    with open('live_log_650.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

print('Панель ожила — ЖМИ КНОПКИ НЕПРЕРЫВНО 2 МИНУТЫ! illum каждые 650мс...')

# Фоновый поток: illum FF каждые 650мс (как KeepPlayingSignal!)
keepalive = True
def ka_thread():
    ser2 = ser
    while keepalive:
        ser2.write(b'illum FF\n')
        time.sleep(0.65)

th = threading.Thread(target=ka_thread, daemon=True)
th.start()

full_log.append('--- illum 650мс + ОКНО НАЖАТИЙ 120с ---')
tail = rd(ser, 120.0)
full_log.append(tail)
keepalive = False
time.sleep(0.7)

ser.close()
log = '\n'.join(full_log)
with open('live_log_650.txt', 'w', encoding='utf-8') as f:
    f.write(log)

lines = []
for line in tail.splitlines():
    if any(k in line for k in ('[BTN-IMG]', '[BTN]', '[RX @', '[TX @', '[WHEEL')):
        lines.append(line.strip())
print('\n'.join(lines[-70:]))
btns = [l for l in tail.splitlines() if '[BTN-IMG]' in l]
print()
print('==== ИТОГ: [BTN-IMG] за 120с при illum-650мс: %d ====' % len(btns))
for b in btns[:15]:
    print('  ' + b.strip())
