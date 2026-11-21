# Живая проверка после фикса подтверждений: wake -> poll -> 45с окно нажатий.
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
full_log = ['--- boot ---', rd(ser, 3.0)[-300:]]
full_log.append(cmd(ser, 'sniff on'))

probe = rd(ser, 8.0)
full_log.append(probe)
if '[RX' not in probe and '[HAND' not in probe:
    full_log.append('>>> wake')
    full_log.append(cmd(ser, 'wake'))
    probe = rd(ser, 10.0)
    full_log.append(probe)

full_log.append('>>> poll')
full_log.append(cmd(ser, 'poll', 2.0))

# Окно нажатий: пользователь жмёт кнопки
full_log.append('--- ОКНО НАЖАТИЙ 45с ---')
tail = rd(ser, 45.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_check2.txt', 'w', encoding='utf-8') as f:
    f.write(log)

lines = []
for line in (probe + tail).splitlines():
    if any(k in line for k in ('[RX', '[TX', '[POLL', '[BTN', '[WHEEL', '[HAND', '[MMI] event', 'подтверждение', 'CONFIRM')):
        lines.append(line.strip())
print('\n'.join(lines[-80:]))
