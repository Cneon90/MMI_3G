import sys
d=open('panel_mapped.bin','rb').read()
targets=[0xCB35,0xCB54,0xCB69,0xCB87,0xCBA9,0xCBC8,0xCBF3,0xCC11,0xCC33,0xCC50]
for t in targets:
    hi,lo=(t>>8)&0xFF,t&0xFF
    # JSR ext: 16 hh ll
    pat1=bytes([0x16,hi,lo])
    # BSR? not for these
    # CALL ext: 4A hh ll pg
    # JMP ext: 06 hh ll
    hits=[]
    for i in range(len(d)-3):
        if d[i]==0x16 and d[i+1]==hi and d[i+2]==lo: hits.append(('JSR',i))
        if d[i]==0x06 and d[i+1]==hi and d[i+2]==lo: hits.append(('JMP',i))
        if d[i]==0x4A and d[i+1]==hi and d[i+2]==lo: hits.append(('CALL pg=%02X'%d[i+3],i))
    print('$%04X: %s' % (t, hits[:30]))
