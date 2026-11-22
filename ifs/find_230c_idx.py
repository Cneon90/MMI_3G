d=open('panel_mapped.bin','rb').read()
for xb,reg in [(0xE2,'X'),(0xEA,'Y'),(0xF2,'SP'),(0xFA,'PC')]:
    for i in range(len(d)-3):
        if d[i]==xb and d[i+1]==0x23 and d[i+2]==0x0C:
            ctx=d[max(0,i-4):i+6]
            print('$%04X %s: %s' % (i,reg,' '.join('%02X'%b for b in ctx)))
