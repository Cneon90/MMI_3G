d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
cmds=[0x60,0x64,0x68,0x70,0x71,0x72,0x73]
for i in range(len(d)-1):
    if d[i]==0xC1 and d[i+1] in cmds:
        page=i//0x4000
        ctx=d[max(0,i-4):i+6]
        print('p%d $%05X: %s' % (page,i,' '.join('%02X'%b for b in ctx)))
