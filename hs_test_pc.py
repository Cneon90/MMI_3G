import serial, time, threading, os, queue
os.environ['PYTHONIOENCODING']='utf-8'
PORT='COM3'; BAUD=115200; LOG='hs_test_powercycle.txt'
stop=threading.Event(); q=queue.Queue()
ser=serial.Serial(PORT,BAUD,timeout=0.1)
time.sleep(2); ser.reset_input_buffer()
stats={'rx':0,'ack':0,'stx':0}
def reader():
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
                        print(s, flush=True)
                        f.write(s+'\n'); f.flush()
                        q.put(line)
                        if '[RX' in line or 'RX @' in line: stats['rx']+=1
                        if 'ACK' in line or '7E' in line: stats['ack']+=1
                        if '10 02' in line and '[RX' in line: stats['stx']+=1
                else: time.sleep(0.02)
            except Exception as e:
                print('ERR',e,flush=True); time.sleep(0.1)
threading.Thread(target=reader,daemon=True).start()
def send(cmd,wait=0.8):
    print(f">>> {cmd}",flush=True)
    with open(LOG,'a',encoding='utf-8',errors='replace') as f: f.write(f">>> {cmd}\n")
    ser.write((cmd+'\r\n').encode()); ser.flush(); time.sleep(wait)

time.sleep(3)
send('sniff on',0.3); send('ack on',0.3); send('stat',1)
print('\n=== POWER CYCLE PANEL NOW: ??????? ? ?????? ??????? ?????? ? ??????? 10 ?????? ===\n', flush=True)
for i in range(10,0,-1):
    print(f'waiting {i}s...', flush=True); time.sleep(1)
print('=== continuing ===', flush=True)
time.sleep(3)
send('stat',1)
send('rxtest',12)
send('stat',1)
send('keys',3)
send('stat',1)
# quick targeted tests
for cmd in ['hs 0','hs 1','hsbe 0','hsbe 1']:
    send(cmd,2); send('stat',0.5)
# sweep small first
for p0 in range(0,32):
    send('cmd '+' '.join(f'{b:02X}' for b in [p0,1,0xBE]),0.12)
    send('cmd '+' '.join(f'{b:02X}' for b in [p0,1,0xAB]),0.12)
    send('cmd '+' '.join(f'{b:02X}' for b in [p0,1,0x32]),0.12)
    if p0%8==7: send('stat',0.3)
for p0 in range(0,32):
    send(f'cmd {p0:02X} BE',0.12)
    if p0%8==7: send('stat',0.3)
time.sleep(5)
send('stat',1)
print('STATS',stats,flush=True)
stop.set(); time.sleep(1); ser.close(); print('DONE',flush=True)
