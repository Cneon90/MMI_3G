d=open('panel_mapped.bin','rb').read()
for name,t in [('C196',0xC196),('C1B1',0xC1B1),('C212',0xC212),('C700',0xC700),('C7AE',0xC7AE),('C300',0xC300),('C571',0xC571)]:
    hi,lo=(t>>8)&0xFF,t&0xFF
    hits=[]
    for i in range(len(d)-4):
        if d[i]==0x16 and d[i+1]==hi and d[i+2]==lo: hits.append(('JSR',i))
        if d[i]==0x06 and d[i+1]==hi and d[i+2]==lo: hits.append(('JMP',i))
        if d[i]==0x4A and d[i+1]==hi and d[i+2]==lo: hits.append(('CALL pg=%02X'%d[i+3],i))
    print(name, hits[:20])
