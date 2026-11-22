d=open('k0942_ext/B8PA_MMI_FilledAee.bin','rb').read()
# search page 3: container 0xC000-0xFFFF
for i in range(0xC000, min(0x10000,len(d))-2):
    if d[i]==0xF6 and d[i+1]==0x23 and d[i+2]==0x0E: print('LDAB $230E cont $%05X MCU $%04X'%(i, i-0xC000+0x8000))
    if d[i]==0xF6 and d[i+1]==0x23 and d[i+2]==0x0F: print('LDAB $230F cont $%05X MCU $%04X'%(i, i-0xC000+0x8000))
