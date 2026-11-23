import serial, time, threading, queue, sys, os
os.environ['PYTHONIOENCODING']='utf-8'
PORT='COM3'; BAUD=115200
LOG='hs_test2.txt'
stop=threading.Event()
q=queue.Queue()
ser=serial.Serial(PORT,BAUD,timeout=0.1)
time.sleep(2); ser.reset_input_buffer()
def reader():
    with open(LOG,'w',encoding='utf-8',errors='replace') as f:
        while not stop.is_set():
            try:
                n=ser.in_waiting
                if n:
                    data=ser.read(n)
                    ts=time.time()
                    txt=data.decode('utf-8',errors='replace')
                    for line in txt.replace('\r\n','\n').replace('\r','\n').split('\n'):
                        if line=='': continue
                        s=f"{time.strftime('%H:%M:%S')}.{int((ts%1)*1000):03d} {line}"
                        print(s)
                        f.write(s+'\n'); f.flush()
                        q.put((ts,line))
                else:
                    time.sleep(0.02)
            except Exception as e:
                print('ERR',e); time.sleep(0.1)
threading.Thread(target=reader,daemon=True).start()
def send(cmd,wait=0.8):
    s=f">>> {cmd}"; print(s)
    with open(LOG,'a',encoding='utf-8',errors='replace') as f: f.write(s+'\n')
    ser.write((cmd+'\r\n').encode()); ser.flush(); time.sleep(wait)
def drain():
    time.sleep(0.2)
    while not q.empty():
        try: q.get_nowait()
        except: break

time.sleep(4)
send('sniff on',0.3); send('ack on',0.3)
send('stat',1)
send('rxtest',12)  # rxtest takes ~3s but prints results
send('stat',1)
send('keys',2)
send('stat',1)
# try handshake after keys
for p0 in [0,1]:
    send(f'hs {p0}',2)
    send('stat',1)
# try hsbe
for p0 in [0,1]:
    send(f'hsbe {p0}',2)
    send('stat',1)
# sweep p0 for 3-step
for p0 in range(0,256,1):
    for payload in ([p0,1,0xBE],[p0,1,0xAB],[p0,1,0x32]):
        send('cmd '+' '.join(f'{b:02X}' for b in payload),0.12)
    if p0 % 16 == 15:
        send('stat',0.5)
# sweep hsbe idx3==BE
for p0 in range(0,256):
    send(f'cmd {p0:02X} BE',0.12)
    if p0 % 32 == 31:
        send('stat',0.5)
time.sleep(5)
send('stat',1)
stop.set(); time.sleep(1); ser.close(); print('DONE')
