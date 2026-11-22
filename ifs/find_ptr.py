d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
needle=b'\xDD\xB7'
hits=[i for i in range(len(d)-1) if d[i:i+2]==needle]
print(len(hits))
for h in hits[:20]:
    ctx=d[max(0,h-4):h+6]
    print('  $%05X: %s' % (h,' '.join('%02X'%b for b in ctx)))
