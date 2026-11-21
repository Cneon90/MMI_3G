# Тест RES-лестницы (A0=пин13 ResHU, A1=пин14 ResBT) + pingj794 диалог.
# Ждём power-cycle (90с) -> включаем res-монитор и ответы на пинги ->
# 90с окно нажатий -> смотрим [RES] значения, пинги, события.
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

# Ждём power-cycle панели (пользователь делает off/on)
saw = False
end = time.time() + 90.0
while time.time() < end:
    tail = rd(ser, 2.0)
    full_log.append(tail)
    if '[RX' in tail:
        saw = True
        break

if not saw:
    print('Панель не ожила за 90с. Лог: live_log_res.txt')
    with open('live_log_res.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

full_log.append('--- панель ожила, прогрев 4с ---')
full_log.append(rd(ser, 4.0))

# Включаем монитор RES-линий и ответы на пинги панели poll'ом
full_log.append('>>> res on')
full_log.append(cmd(ser, 'res'))
full_log.append('>>> pingj794 on')
full_log.append(cmd(ser, 'pingj794 on'))
full_log.append('>>> poll')
full_log.append(cmd(ser, 'poll', 2.0))

# Окно нажатий
full_log.append('--- ОКНО НАЖАТИЙ 90с (смотри [RES] значения) ---')
tail = rd(ser, 90.0)
full_log.append(tail)

ser.close()
log = '\n'.join(full_log)
with open('live_log_res.txt', 'w', encoding='utf-8') as f:
    f.write(log)

# Отчёт: RES-значения, фрагменты панели, события
lines = []
for line in tail.splitlines():
    if any(k in line for k in ('[RES', '[RX', '[TX', '[BTN', '[WHEEL', '[POLL', '[HAND', '[MMI] event')):
        lines.append(line.strip())
print('\n'.join(lines[-90:]))
res_lines = [l for l in tail.splitlines() if '[RES' in l]
print()
print('==== ИТОГ ====')
print('Событий [RES] (изменения A0/A1): %d' % len(res_lines))
if res_lines:
    print('Первые значения:')
    for l in res_lines[:10]:
        print('  ' + l.strip())
else:
    print('A0/A1 НЕ МЕНЯЛИСЬ: либо пины 13/14 не подключены к A0/A1,')
    print('либо кнопки идут не через резисторную лестницу.')
