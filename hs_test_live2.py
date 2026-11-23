import serial, time, threading, os
os.environ['PYTHONIOENCODING']='utf-8'
PORT='COM3'; BAUD=115200; LOG='hs_test_live2.txt'
stop=threading.Event()
ser=serial.Serial(PORT,BAUD,timeout=0.1)
time.sleep(1); ser.reset_input_buffer()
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
                        print(s,flush=True); f.write(s+'\n'); f.flush()
                else: time.sleep(0.02)
            except Exception as e:
                print('ERR',e,flush=True); time.sleep(0.1)
threading.Thread(target=reader,daemon=True).start()
def send(cmd,wait=1.0):
    print(f">>> {cmd}",flush=True)
    with open(LOG,'a',encoding='utf-8',errors='replace') as f: f.write(f">>> {cmd}\n")
    ser.write((cmd+'\r\n').encode()); ser.flush(); time.sleep(wait)

time.sleep(2)
send('sniff on',0.2); send('ack on',0.2); send('stat',1)
# panel should be alive now
send('keys',3)
send('stat',1)
send('hs 0',2)
send('stat',1)
send('hs 1',2)
send('stat',1)
send('hsbe 0',2)
send('stat',1)
send('hsbe 1',2)
send('stat',1)
# try after a short delay - panel might need time
time.sleep(2)
send('hs 0',2)
send('hsbe 0',2)
send('stat',1)
time.sleep(5)
send('stat',1)
stop.set(); time.sleep(1); ser.close(); print('DONE',flush=True)
