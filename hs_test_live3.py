import serial, time, threading, os
os.environ['PYTHONIOENCODING']='utf-8'
PORT='COM3'; BAUD=115200; LOG='hs_test_live3.txt'
stop=threading.Event()
rx_events=0
ser=serial.Serial()
ser.port=PORT; ser.baudrate=BAUD; ser.timeout=0.1
ser.dtr=False; ser.rtscts=False
ser.open()
try: ser.setDTR(False)
except: pass
time.sleep(1); ser.reset_input_buffer()
def reader():
    global rx_events
    with open(LOG,'w',encoding='utf-8',errors='replace') as f:
        while not stop.is_set():
            try:
                n=ser.in_waiting
                if n:
                    data=ser.read(n); ts=time.time()
                    txt=data.decode('utf-8',errors='replace')
                    for line in txt.replace('\r\n','\n').replace('\r','\n').split('\n'):
                        if not line: continue
                        s=f"{time.strftime('%H:%M:%S')}.{int((ts%1)*1000):03d} {line}"
                        print(s,flush=True); f.write(s+'\n'); f.flush()
                        low=line.lower()
                        if '[rx' in low or 'rx @' in low or 'ack' in low: rx_events+=1
                else: time.sleep(0.02)
            except Exception as e:
                print('ERR',e,flush=True); time.sleep(0.1)
threading.Thread(target=reader,daemon=True).start()
def send(cmd,wait=1.0):
    print(f">>> {cmd}",flush=True)
    with open(LOG,'a',encoding='utf-8',errors='replace') as f: f.write(f">>> {cmd}\n")
    ser.write((cmd+'\r\n').encode()); ser.flush(); time.sleep(wait)

print('\n=== ?????? POWER-CYCLE ??????: ???? 2?, ???. ??? 30? ?? RX ===\n',flush=True)
t0=time.time(); baseline=rx_events
while time.time()-t0<30:
    if rx_events>baseline:
        print(f'=== PANEL ALIVE rx={rx_events} ===',flush=True)
        break
    time.sleep(0.3)
else:
    print('=== NO RX after 30s, ????????? ===',flush=True)

time.sleep(2)
send('sniff on',0.2); send('ack on',0.2); send('stat',1)
send('rxtest',12)
send('keys',3)
send('stat',1)
for cmd in ['hs 0','hs 1','hsbe 0','hsbe 1']:
    send(cmd,2.5); send('stat',0.5)
time.sleep(3)
send('stat',1)
print(f'SUMMARY rx_events={rx_events}',flush=True)
stop.set(); time.sleep(1); ser.close(); print('DONE',flush=True)
