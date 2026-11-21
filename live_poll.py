# Тест истинного poll-кадра головы: wake (если надо) -> poll -> смотрим ACK,
# изменение состояния пингов и появление событий кнопок.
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
full_log = ['--- boot ---', rd(ser, 3.0)[-400:]]
full_log.append(cmd(ser, 'sniff on'))

# Живая панель?
probe = rd(ser, 8.0)
full_log.append(probe)
if '[RX' not in probe and '[HAND' not in probe:
    full_log.append('>>> wake (панель молчала)')
    full_log.append(cmd(ser, 'wake'))
    probe = rd(ser, 10.0)
    full_log.append(probe)

# Ручной poll + наблюдение (автоматический poll придёт на 10с)
full_log.append('>>> poll (ручной)')
full_log.append(cmd(ser, 'poll', 3.0))
full_log.append('--- наблюдение 14с (авто-poll на 10с + диалог) ---')
tail = rd(ser, 14.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_poll.txt', 'w', encoding='utf-8') as f:
    f.write(log)

# Отчёт: строки [RX]/[TX]/[POLL]/[BTN]/[WHEEL]/[HAND] из последних фаз
interesting = []
for line in (probe + tail).splitlines():
    if any(k in line for k in ('[RX', '[TX', '[POLL', '[BTN', '[WHEEL', '[HAND', '[MMI] event', 'poll')):
        interesting.append(line.strip())
print('\n'.join(interesting[-60:]))
print('==== ПРОВЕРКА ====')
# ACK после poll: [TX poll ...] затем [RX] 7E/06
recent = probe + tail
poll_acks = re.findall(r'\[POLL\][^\n]*\n(?:[^\n]*\n)?\[RX @[^\n]*\] ([^\n]+)', recent)
print('Ответы панели после poll:', poll_acks if poll_acks else 'не найдены в разбора — смотри лог выше')
