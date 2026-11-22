import sys
d=open('panel_mapped.bin','rb').read()
def find_ext(addr):
    hi,lo=(addr>>8)&0xFF,addr&0xFF
    pat=bytes([hi,lo])
    # look for opcodes that take ext 16-bit: common ones
    ext_ops={0xF6:'LDAB',0x7B:'STAB',0xB6:'LDAA',0x7A:'STAA',0xFC:'LDD',0xFD:'STD',0xFE:'LDX',0xFF:'STX',0x72:'INC',0x73:'DEC',0x79:'CLR',0xF1:'CMPB',0xB1:'CMPA',0xF0:'SUBB',0xB0:'SUBA',0xFB:'ADDB',0xBB:'ADDA'}
    hits=[]
    for i in range(1,len(d)-2):
        if d[i]==hi and d[i+1]==lo and d[i-1] in ext_ops:
            hits.append((i-1, ext_ops[d[i-1]]))
    return hits
def find_idx16(addr):
    hi,lo=(addr>>8)&0xFF,addr&0xFF
    # xb bytes for 16-bit offset: E2(X),EA(Y),F2(SP),FA(PC)
    xbs={0xE2:'X',0xEA:'Y',0xF2:'SP',0xFA:'PC'}
    hits=[]
    for i in range(len(d)-3):
        if d[i] in xbs and d[i+1]==hi and d[i+2]==lo:
            hits.append((i, xbs[d[i]]))
    return hits
for a in [0x2652,0x2653,0x2553]:
    print('== ext $%04X ==' % a)
    for o,nm in find_ext(a): print('  $%04X %s $%04X' % (o,nm,a))
    print('== idx16 $%04X ==' % a)
    for o,r in find_idx16(a): print('  $%04X ,%s+$%04X' % (o,r,a))
