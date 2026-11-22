d=open('panel_mapped.bin','rb').read()
hits=[]
for i in range(len(d)-5):
    if d[i]==0x18:
        op=d[i+1]
        if op==0x0B and d[i+3]==0x23 and d[i+4]==0x0C: hits.append(('MOVB imm,$230C',i))
        if op==0x0C and d[i+4]==0x23 and d[i+5]==0x0C: hits.append(('MOVB ext,$230C',i))
        if op==0x0C and d[i+2]==0x23 and d[i+3]==0x0C: hits.append(('MOVB $230C,ext',i))
for h in hits[:30]: print(h)
