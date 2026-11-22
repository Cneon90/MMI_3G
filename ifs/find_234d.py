d=open('panel_mapped.bin','rb').read()
for pat,name in [(bytes([0x1C,0x23,0x4D,0x08]),'BSET $234D,#$08'),(bytes([0x1D,0x23,0x4D,0x08]),'BCLR $234D,#$08')]:
    hits=[i for i in range(len(d)-3) if d[i:i+4]==pat]
    print(name, ['%04X'%h for h in hits])
