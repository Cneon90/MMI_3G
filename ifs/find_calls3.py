d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
for name,t in [('C196',0xC196),('C212',0xC212),('C700',0xC700),('C7AE',0xC7AE),('C300',0xC300)]:
    hi,lo=(t>>8)&0xFF,t&0xFF
    hits=[]
    for i in range(len(d)-4):
        if d[i]==0x16 and d[i+1]==hi and d[i+2]==lo: hits.append(('JSR',i))
        if d[i]==0x4A and d[i+1]==hi and d[i+2]==lo: hits.append(('CALL pg=%02X'%d[i+3],i))
    print(name, hits[:20])
