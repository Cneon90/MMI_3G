d=open('panel_mapped.bin','rb').read()
t=0xDDB7
hi,lo=(t>>8)&0xFF,t&0xFF
for i in range(len(d)-4):
    if d[i]==0x16 and d[i+1]==hi and d[i+2]==lo: print('JSR',hex(i))
    if d[i]==0x4A and d[i+1]==hi and d[i+2]==lo: print('CALL',hex(i),'pg',hex(d[i+3]))
    if d[i]==0x06 and d[i+1]==hi and d[i+2]==lo: print('JMP',hex(i))
    if d[i]==0x07:
        rel=d[i+1]; rel=rel-256 if rel>=128 else rel
        if i+2+rel==t: print('BSR',hex(i))
