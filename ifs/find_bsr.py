d=open('panel_mapped.bin','rb').read()
def find_bsr(target, start, end):
    hits=[]
    for pc in range(start,end):
        if d[pc]==0x07:
            rel=d[pc+1]
            if rel>=128: rel-=256
            if pc+2+rel == target: hits.append(pc)
    return hits
for name,t in [('C196',0xC196),('C212',0xC212),('C700',0xC700),('C7AE',0xC7AE),('C300',0xC300),('C571',0xC571)]:
    print(name, find_bsr(t,0,0x10000))
