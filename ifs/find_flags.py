d=open('panel_mapped.bin','rb').read()
for a,name in [(0x27E8,'27E8'),(0x27E7,'27E7'),(0x27E9,'27E9')]:
    hi,lo=(a>>8)&0xFF,a&0xFF
    hits=[]
    for i in range(1,len(d)-2):
        if d[i]==hi and d[i+1]==lo and d[i-1] in (0xF6,0xB6,0x7B,0x7A,0x79,0x72,0x73,0xF1):
            hits.append((i-1,d[i-1]))
    ops={0xF6:'LDAB',0xB6:'LDAA',0x7B:'STAB',0x7A:'STAA',0x79:'CLR',0x72:'INC',0x73:'DEC',0xF1:'CMPB'}
    print(name)
    for o,op in hits: print('  $%04X %s'%(o,ops.get(op,'%02X'%op)))
