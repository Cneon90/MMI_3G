d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
targets=[0xCB35,0xCB54,0xCB69,0xCB87,0xCBA9,0xCBC8,0xCBF3,0xCC11,0xCC33]
for t in targets:
    hi,lo=(t>>8)&0xFF,t&0xFF
    hits=[]
    for i in range(len(d)-4):
        if d[i]==0x16 and d[i+1]==hi and d[i+2]==lo: hits.append(('JSR',i))
        if d[i]==0x06 and d[i+1]==hi and d[i+2]==lo: hits.append(('JMP',i))
        if d[i]==0x4A and d[i+1]==hi and d[i+2]==lo: hits.append(('CALL pg=%02X'%d[i+3],i))
        if d[i]==0x07: # BSR - relative, skip
            pass
    if hits: print('$%04X: %s' % (t,hits[:20]))
    else: print('$%04X: none' % t)
