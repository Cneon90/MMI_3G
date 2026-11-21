# Эксперимент «тихий режим»: power-cycle -> hand off (только ka+poll+ACK) ->
# 60с нажатий (фаза A) -> ОДИН enableKeys -> 60с нажатий (фаза B).
# Цель: найти, что закрывает панель — диалог [HAND] или режим.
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
    print('Панель не ожила за 90с (power off/on?). Лог: live_log_quiet.txt')
    with open('live_log_quiet.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_log))
    ser.close()
    sys.exit(1)

# ТИХИЙ РЕЖИМ: глушим [HAND]-диалог (enableKeys/illum/подтверждения не шлются).
# Остаются: ka 0x30, poll B1, ACK 06, декодер [BTN-IMG].
full_log.append('>>> hand off (тихий режим)')
full_log.append(cmd(ser, 'hand off'))

full_log.append('--- ФАЗА A: жми кнопки 60с (без enableKeys!) ---')
phaseA = rd(ser, 60.0)
full_log.append(phaseA)

full_log.append('>>> keys (ОДИН enableKeys)')
full_log.append(cmd(ser, 'keys'))

full_log.append('--- ФАЗА B: продолжай жать 60с (после одиночного enableKeys) ---')
phaseB = rd(ser, 60.0)
full_log.append(phaseB)

ser.close()
log = '\n'.join(full_log)
with open('live_log_quiet.txt', 'w', encoding='utf-8') as f:
    f.write(log)

def summary(name, txt):
    evts = [l.strip() for l in txt.splitlines() if ('[BTN-IMG]' in l or '[BTN]' in l or '[WHEEL' in l)]
    acks = txt.count('ACK панели')
    rxs = txt.count('[RX')
    print('%s: [RX] burst-ов=%d, ACK-ов=%d, событий кнопок=%d' % (name, rxs, acks, len(evts)))
    for e in evts[:20]:
        print('   ' + e)

print('==== ИТОГ ====')
summary('ФАЗА A (без enableKeys)', phaseA)
summary('ФАЗА B (после keys)', phaseB)
