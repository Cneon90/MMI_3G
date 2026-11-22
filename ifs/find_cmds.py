d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
# page 3 = 0xC000-0xFFFF
for i in range(0xC000,0x10000-1):
    if d[i]==0xC1 and d[i+1] in (0x60,0x64,0x68,0x70,0x71,0x72,0x73,0x12):
        mcu=i-0xC000+0x8000
        ctx=d[max(0,i-4):i+6]
        print('$%04X: C1 %02X  %s' % (mcu,d[i+1],' '.join('%02X'%b for b in ctx)))
