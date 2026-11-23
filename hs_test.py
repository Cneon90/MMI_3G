import serial, time, sys, os, threading, queue
PORT='COM3'
BAUD=115200
LOG='hs_test_log.txt'
logf=open(LOG,'w',encoding='utf-8')
q=queue.Queue()
stop=threading.Event()

def reader():
    buf=b''
    while not stop.is_set():
        try:
            n=ser.in_waiting
            if n:
                data=ser.read(n)
                ts=time.time()
                try: txt=data.decode('utf-8',errors='replace')
                except: txt=str(data)
                for line in txt.replace('\r\n','\n').replace('\r','\n').split('\n'):
                    if line=='':
                        continue
                    s=f"{time.strftime('%H:%M:%S',time.localtime(ts))}.{int((ts%1)*1000):03d} {line}"
                    print(s, flush=True)
                    logf.write(s+'\n')
                    logf.flush()
                    q.put((ts,line))
            else:
                time.sleep(0.02)
        except Exception as e:
            s=f"[ERR reader] {e}"
            print(s, flush=True); logf.write(s+'\n'); logf.flush(); time.sleep(0.1)

def send(cmd, wait=1.0):
    s=f"{time.strftime('%H:%M:%S')}.000 >>> {cmd}"
    print(s, flush=True); logf.write(s+'\n'); logf.flush()
    ser.write((cmd+'\n').encode())
    ser.flush()
    time.sleep(wait)

def wait_for(pattern, timeout=5.0):
    t0=time.time()
    while time.time()-t0 < timeout:
        try:
            ts,line=q.get(timeout=0.2)
            if pattern.lower() in line.lower():
                return line
        except queue.Empty:
            pass
    return None

ser=serial.Serial(PORT, BAUD, timeout=0.1)
time.sleep(2.0)
ser.reset_input_buffer()
t=threading.Thread(target=reader, daemon=True)
t.start()

# boot wait
time.sleep(5)
send('sniff on', 0.5)
send('ack on', 0.5)
send('stat', 1)

# Test 1: activate
send('keys', 2.0)
send('stat', 1)

# Test 2: hs 0/1
send('hs 0', 2.0)
send('hs 1', 2.0)

# Test 3: hsbe
send('hsbe 0', 1.5)
send('hsbe 1', 1.5)

# Test 4: sweep p0 for BE/AB/32 (idx3==01,idx4==BE/AB/32)
for p0 in list(range(0,16)) + [0x1F,0x20,0x2F,0x30,0x40,0x7F,0x80,0xFF]:
    send(f'hs {p0&1}', 0.1)  # hs only takes 0/1, so manual
    # send raw with cmd
    be=[p0,0x01,0xBE]; ab=[p0,0x01,0xAB]; s32=[p0,0x01,0x32]
    for payload in [be,ab,s32]:
        hx=' '.join(f'{b:02X}' for b in payload)
        send(f'cmd {hx}', 0.15)
    time.sleep(0.3)

# Test 5: sweep hsbe format idx3==BE with various p0
for p0 in [0,1,2,3,4,5,6,7,8,0x10,0x20,0x30,0x40,0x70,0x80,0xFF]:
    hx=f'{p0:02X} BE'
    send(f'cmd {hx}', 0.3)

# Test 6: try BE at idx2 (payload [BE, xx]) and other layouts
for payload in [
    [0xBE,0x01],[0xBE,0x00],[0x01,0xBE,0x00],[0x00,0xBE,0x01],
    [0xBE],[0xAB],[0x32],
    [0x01,0x01,0xBE,0x00],[0x01,0x01,0xAB,0x00],[0x01,0x01,0x32,0x00],
]:
    hx=' '.join(f'{b:02X}' for b in payload)
    send(f'cmd {hx}', 0.25)

time.sleep(10)
send('stat', 1)
stop.set()
time.sleep(1)
ser.close()
logf.close()
print('DONE', flush=True)
