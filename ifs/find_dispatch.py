d=open('panel_mapped.bin','rb').read()
pat=b'\x4A\x8C\x33\xF8\xC1'
hits=[]
for i in range(len(d)-5):
    if d[i:i+5]==pat: hits.append(i)
print(len(hits))
for h in hits[:40]:
    ctx=d[max(0,h-6):h+10]
    print('$%04X: %s' % (h,' '.join('%02X'%b for b in ctx)))
