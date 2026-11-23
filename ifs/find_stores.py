d=open('panel_mapped.bin','rb').read()
store_ops={0x7B:'STAB',0x7A:'STAA',0x79:'CLR',0x72:'INC',0x73:'DEC'}
for i in range(1,len(d)-2):
    op=d[i-1]
    if op in store_ops and d[i]==0x23 and 0x0C<=d[i+1]<=0x4F:
        addr=0x2300+d[i+1]
        if addr==0x230C or (0x230E<=addr<=0x234B):
            print('$%04X %s $%04X'%(i-1,store_ops[op],addr))
