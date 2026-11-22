d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
for i in range(len(d)-2):
    if d[i]==0xF6 and d[i+1]==0x23 and d[i+2]==0x0E: 
        # map to MCU
        page=i//0x4000
        off=i%0x4000
        print('LDAB $230E cont $%05X page%d'%(i,page))
    if d[i]==0xF6 and d[i+1]==0x23 and d[i+2]==0x0F:
        page=i//0x4000
        print('LDAB $230F cont $%05X page%d'%(i,page))
