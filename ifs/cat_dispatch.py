d=open('panel_mapped.bin','rb').read()
pat=b'\x4A\x8C\x33\xF8\xC1'
hits=[]
for i in range(len(d)-5):
    if d[i:i+5]==pat: hits.append(i)
for h in hits:
    cmd=d[h+5]
    # find start of function - scan back for RTC/RTS/JMP
    start=h
    for j in range(h,-1,-1):
        if d[j] in (0x0A,0x0B,0x3D) and j < h-4: start=j+1; break
    ctx=d[max(0,h-8):h+12]
    print('$%04X cmd=%02X start~$%04X: %s' % (h,cmd,start,' '.join('%02X'%b for b in ctx)))
