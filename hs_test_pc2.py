import serial, time, threading, os
os.environ['PYTHONIOENCODING']='utf-8'
PORT='COM3'; BAUD=115200; LOG='hs_test_pc2.txt'
stop=threading.Event()
rx_count=0
last_rx=time.time()
ser=serial.Serial(PORT,BAUD,timeout=0.1)
time.sleep(2); ser.reset_input_buffer()
def reader():
    global rx_count,last_rx
    with open(LOG,'w',encoding='utf-8',errors='replace') as f:
        while not stop.is_set():
            try:
                n=ser.in_waiting
                if n:
                    data=ser.read(n); ts=time.time(); last_rx=ts
                    txt=data.decode('utf-8',errors='replace')
                    for line in txt.replace('\r\n','\n').replace('\r','\n').split('\n'):
                        if not line: continue
                        s=f"{time.strftime('%H:%M:%S')}.{int((ts%1)*1000):03d} {line}"
                        print(s,flush=True); f.write(s+'\n'); f.flush()
                        if '[RX' in line or 'RX @' in line or 'ACK' in line: rx_count+=1
                else: time.sleep(0.02)
            except Exception as e:
                print('ERR',e,flush=True); time.sleep(0.1)
threading.Thread(target=reader,daemon=True).start()
def send(cmd,wait=0.8):
    print(f">>> {cmd}",flush=True)
    with open(LOG,'a',encoding='utf-8',errors='replace') as f: f.write(f">>> {cmd}\n")
    ser.write((cmd+'\r\n').encode()); ser.flush(); time.sleep(wait)

time.sleep(2)
send('sniff on',0.3); send('ack on',0.3)
print('\n=== ??????: ??????? ??????? ?????? (??? 7), ??????? 2?, ?????? ???????. ? ???? 15 ?????? ===\n',flush=True)
for i in range(15,0,-1):
    print(f'power-cycle window {i}s...',flush=True); time.sleep(1)
print('=== ??? ?????????? ?????? 20? ===',flush=True)
t0=time.time(); seen=rx_count
while time.time()-t0<20:
    if rx_count>seen:
        print(f'=== PANEL ALIVE rx_events={rx_count} ===',flush=True); break
    time.sleep(0.5)
else:
    print('=== NO RX DETECTED, ????????? ??? ????? ===',flush=True)
time.sleep(2)
send('stat',1)
send('rxtest',12)
send('stat',1)
send('keys',3)
send('stat',1)
for cmd in ['hs 0','hs 1','hsbe 0','hsbe 1']:
    send(cmd,2); send('stat',0.5)
# short sweep
for p0 in range(0,16):
    for payload in ([p0,1,0xBE],[p0,1,0xAB],[p0,1,0x32]):
        send('cmd '+' '.join(f'{b:02X}' for b in payload),0.15)
    send('stat',0.3)
for p0 in range(0,16):
    send(f'cmd {p0:02X} BE',0.15)
time.sleep(5); send('stat',1)
print('RX_EVENTS',rx_count,flush=True)
stop.set(); time.sleep(1); ser.close(); print('DONE',flush=True)
