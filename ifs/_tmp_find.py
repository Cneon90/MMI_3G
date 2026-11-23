d=open('panel_mapped.bin','rb').read()
for val,name in [(0x60,'60'),(0x68,'68'),(0x70,'70')]:
    pat=bytes([0xC1,val])
    hits=[i for i in range(len(d)-1) if d[i:i+2]==pat]
    print('==',name,'hits',len(hits))
    for h in hits[:15]:
        ctx=d[max(0,h-8):h+10]
        print(' %04X: '%h + ' '.join('%02X'%b for b in ctx))
