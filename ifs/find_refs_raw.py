d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
ext_ops={0xF6:'LDAB',0x7B:'STAB',0xB6:'LDAA',0x7A:'STAA',0xFC:'LDD',0xFD:'STD',0xFE:'LDX',0xFF:'STX',0x72:'INC',0x73:'DEC',0x79:'CLR',0xF1:'CMPB',0xB1:'CMPA',0xF0:'SUBB',0xB0:'SUBA',0xFB:'ADDB',0xBB:'ADDA'}
for a in [0x2652,0x2653]:
    hi,lo=(a>>8)&0xFF,a&0xFF
    hits=[]
    for i in range(1,len(d)-2):
        if d[i]==hi and d[i+1]==lo and d[i-1] in ext_ops:
            hits.append((i-1,ext_ops[d[i-1]]))
    print('$%04X: %d hits' % (a,len(hits)))
    for o,nm in hits:
        # map container offset to MCU addr if in page 0 or 5
        print('  cont $%05X %s' % (o,nm))
