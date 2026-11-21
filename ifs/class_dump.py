# Парсер Java .class: дампим constant pool + методы (для анализа DSI KeyPanel)
import sys, struct

def parse_class(fn):
    d = open(fn, 'rb').read()
    if d[:4] != b'\xca\xfe\xba\xbe':
        print('не класс'); return
    minor, major = struct.unpack_from('>HH', d, 4)
    n = struct.unpack_from('>H', d, 8)[0]
    pos = 10
    pool = [None]
    i = 1
    while i < n:
        tag = d[pos]
        if tag == 1:  # UTF8
            ln = struct.unpack_from('>H', d, pos+1)[0]
            s = d[pos+3:pos+3+ln].decode('utf-8', 'replace')
            pool.append(('Utf8', s)); pos += 3 + ln
        elif tag in (3, 4):  # Integer/Float
            v = struct.unpack_from('>I', d, pos+1)[0]
            pool.append(('Num', '0x%08X' % v)); pos += 5
        elif tag in (5, 6):  # Long/Double (занимают 2 слота)
            v = struct.unpack_from('>Q', d, pos+1)[0]
            pool.append(('Long', '0x%016X' % v)); pool.append(None); i += 1; pos += 9
        elif tag == 7:  # Class
            ni = struct.unpack_from('>H', d, pos+1)[0]
            pool.append(('Class', ni)); pos += 3
        elif tag == 8:  # String
            ni = struct.unpack_from('>H', d, pos+1)[0]
            pool.append(('Str', ni)); pos += 3
        elif tag in (9, 10, 11):  # Field/Method/Interface ref
            c, nt = struct.unpack_from('>HH', d, pos+1)
            pool.append(('Ref', c, nt)); pos += 5
        elif tag == 12:  # NameAndType
            ni, di = struct.unpack_from('>HH', d, pos+1)
            pool.append(('NT', ni, di)); pos += 5
        elif tag in (15, 16, 17, 18, 19, 20):
            # MethodHandle(3), ModuleType(16)?? sizes vary
            if tag == 15:
                pool.append(('MH',)); pos += 3
            elif tag == 16:
                pool.append(('MT',)); pos += 3
            else:
                ni = struct.unpack_from('>H', d, pos+1)[0]
                pool.append(('CST2', ni)); pos += 3
        else:
            print('неизвестный тег %d @%d' % (tag, pos)); return
        i += 1
    def utf8(idx):
        e = pool[idx]
        return e[1] if e and e[0] == 'Utf8' else '?'
    def cls(idx):
        e = pool[idx]
        return utf8(e[1]) if e and e[0] == 'Class' else '?'
    # access/this/super
    acc, this_c, super_c = struct.unpack_from('>HHH', d, pos)
    pos += 6
    print('=== %s (major %d) ===' % (cls(this_c), major))
    # interfaces
    ni_cnt = struct.unpack_from('>H', d, pos)[0]; pos += 2
    for _ in range(ni_cnt):
        ic = struct.unpack_from('>H', d, pos)[0]; pos += 2
        print('  implements: %s' % cls(ic))
    # fields
    nf = struct.unpack_from('>H', d, pos)[0]; pos += 2
    for _ in range(nf):
        fa, name_i, desc_i, na = struct.unpack_from('>HHHH', d, pos); pos += 8
        print('  FIELD %s : %s' % (utf8(name_i), utf8(desc_i)))
        pos += na * 2
        for _ in range(na):
            an, alen = struct.unpack_from('>HH', d, pos); pos += 6 + alen
    # methods
    nm = struct.unpack_from('>H', d, pos)[0]; pos += 2
    for _ in range(nm):
        ma, name_i, desc_i, na = struct.unpack_from('>HHHH', d, pos); pos += 8
        print('  METHOD %s%s' % (utf8(name_i), utf8(desc_i)))
        pos += na * 2
        for _ in range(na):
            an, alen = struct.unpack_from('>HH', d, pos)
            attr = utf8(struct.unpack_from('>H', d, pos+2)[0])
            if attr == 'Code':
                clen = struct.unpack_from('>I', d, pos+4)[0]
                code = d[pos+10:pos+10+clen]
                # дамп констант в байткоде: ldc (0x12) / ldc_w (0x13) / sipush
                consts = []
                c = 0
                while c < len(code):
                    op = code[c]
                    if op == 0x12 and c+1 < len(code):  # ldc
                        idx = code[c+1]
                        e = pool[idx] if idx < len(pool) else None
                        if e and e[0] in ('Num', 'Long'):
                            consts.append(e[1])
                        c += 2
                    elif op == 0x13 and c+2 < len(code):  # ldc_w
                        idx = struct.unpack_from('>H', code, c+1)[0]
                        e = pool[idx] if idx < len(pool) else None
                        if e and e[0] in ('Num', 'Long'):
                            consts.append(e[1])
                        c += 3
                    elif op == 0x11 and c+2 < len(code):  # sipush
                        consts.append(str(struct.unpack_from('>h', code, c+1)[0]))
                        c += 3
                    elif op in (0x10,):  # bipush
                        consts.append(str(struct.unpack_from('>b', code, c+1)[0]))
                        c += 2
                    elif 0x84 <= op <= 0x87:  # iinc
                        c += 4
                    elif op in (0xC6, 0xC7, 0x99, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E, 0x9F, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6):
                        c += 2
                    elif op in (0xC8, 0xC9, 0xA7, 0xA8, 0xAA, 0xAB):
                        c += 4
                    elif op == 0xC4:  # wide
                        c += 4
                    else:
                        c += 1
                if consts:
                    print('    consts: %s' % ', '.join(consts[:24]))
            pos += 6 + alen
    print()

if __name__ == '__main__':
    import os
    for root, dirs, files in os.walk('classes'):
        for f in sorted(files):
            if f.endswith('.class'):
                try:
                    parse_class(os.path.join(root, f))
                except Exception as e:
                    print('ERR', f, e)
