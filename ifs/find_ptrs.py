d=open('panel_mapped.bin','rb').read()
for needle in [b'\xCB\xF3',b'\xCC\x11',b'\xCC\x33',b'\xCB\xA9',b'\xCB\x69']:
    hits=[]
    for i in range(len(d)-1):
        if d[i:i+2]==needle: hits.append(i)
    print('%s: %d hits' % (needle.hex(), len(hits)))
    for h in hits[:15]:
        ctx=d[max(0,h-4):h+6]
        print('  $%04X: %s' % (h,' '.join('%02X'%b for b in ctx)))
