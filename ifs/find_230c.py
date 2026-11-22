d=open('panel_mapped.bin','rb').read()
for pat,name in [(bytes([0x7B,0x23,0x0C]),'STAB $230C'),(bytes([0x7A,0x23,0x0C]),'STAA $230C'),(bytes([0x79,0x23,0x0C]),'CLR $230C')]:
    hits=[i for i in range(len(d)-2) if d[i:i+3]==pat]
    print(name, hits)
# also look for MOVB to $230C indexed - 18 0A/0B/0C/0D patterns are complex
# search for writes to $230C+offset: STAB $230C,Y is 6B EA 23 0C
for pat,name in [(bytes([0x6B,0xEA,0x23,0x0C]),'STAB $230C,Y'),(bytes([0x69,0xEA,0x23,0x0C]),'CLR $230C,Y')]:
    hits=[i for i in range(len(d)-3) if d[i:i+4]==pat]
    print(name, hits[:30])
