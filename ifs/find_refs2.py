d=open('panel_mapped.bin','rb').read()
def find_ext(addr):
    hi,lo=(addr>>8)&0xFF,addr&0xFF
    ext_ops={0xF6:'LDAB',0x7B:'STAB',0xB6:'LDAA',0x7A:'STAA',0xFC:'LDD',0xFD:'STD',0xFE:'LDX',0xFF:'STX',0x72:'INC',0x73:'DEC',0x79:'CLR',0xF1:'CMPB',0xB1:'CMPA',0xF0:'SUBB',0xB0:'SUBA',0xFB:'ADDB',0xBB:'ADDA'}
    hits=[]
    for i in range(1,len(d)-2):
        if d[i]==hi and d[i+1]==lo and d[i-1] in ext_ops:
            hits.append((i-1, ext_ops[d[i-1]]))
    return hits
for a in [0x2551,0x2552,0x2452]:
    print('== $%04X ==' % a)
    for o,nm in find_ext(a): print('  $%04X %s' % (o,nm))
