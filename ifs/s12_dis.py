# S12 (CPU12) дизасматор для прошивки панели MMI 3G+.
# Таблица опкодов из S12XCPUV2 RM Table A-1 (s12_opcode_table.json).
# Использование: python s12_dis.py <file> <start_hex> <len_hex> [--base offset_mcu]
import sys, json, re

# ---------- постбайт indexed-режимов CPU12 (S12XCPUV2 Table 3-2) ----------
def decode_xb(b):
    # returns (text, extra_bytes)
    R = ['X','Y','SP','PC']
    if b < 0x20:                                   # rr0nnnnn: 5-bit signed offset
        rr = (b >> 5) & 3
        n = b & 0x1F
        if n & 0x10: n -= 32
        return (f'{n},{R[rr]}', 0)
    if b < 0x40:                                   # rr1pnnnn: inc/dec, p=0 pre / 1 post
        rr = (b >> 6) & 3
        p = (b >> 4) & 1
        nn = b & 0x0F
        n = nn + 1 if nn < 8 else nn - 16
        op = ('-' if p == 0 else '+') if nn else ''
        # синтаксис: n,-r / n,+r (pre)  или  n,r- / n,r+ (post)
        if p == 0:  return (f'{n},-{R[rr]}', 0)
        else:       return (f'{n},{R[rr]}{"-" if n < 0 else "+"}', 0)
    if b >= 0xE0:
        rr = (b >> 3) & 3
        reg = R[rr]
        grp = (b >> 2) & 1
        if grp == 0:                               # 111rr0zs
            z = (b >> 1) & 1
            s = b & 1
            if z == 0 and s == 0: return (f'+off9,{reg}', 1)   # E0/E4/E8/EC... wait: rr в битах 4:3
            if z == 0 and s == 1: return (f'-off9,{reg}', 1)
            if z == 1 and s == 0: return (f'off16,{reg}', 2)
            return (f'[off16,{reg}]', 2)
        else:                                      # 111rr1aa
            aa = b & 3
            if aa == 3: return (f'[D,{reg}]', 0)
            acc = ['A','B','D'][aa]
            return (f'{acc},{reg}', 0)
    return (f'?xb:{b:02X}', 0)

# ---------- загрузка таблицы ----------
tbl = json.load(open(__file__.replace('s12_dis.py','az60a/s12_opcode_table.json'), encoding='utf-8'))

# сгруппируем по последовательности опкод-байтов: префикс 18/1A/19/4?/5?/11...
prefixed = {}   # (prefix, first) -> list of (src, mode, codes)
plain = {}      # first -> list
for key, coding in tbl.items():
    src, mode = key.rsplit('|', 1)
    codes = coding.split()
    # заменить плейсхолдеры на позиционные маркеры: сохраняем как есть
    if codes[0] == '18' and len(codes) > 1:
        k = ('18', codes[1])
        prefixed.setdefault(k, []).append((src, mode, codes[1:]))
    elif codes[0] in ('19','1A','11') and len(codes) > 1:
        if re.match(r'^[0-9A-F]{2}$', codes[1]):
            k = (codes[0], codes[1])
            prefixed.setdefault(k, []).append((src, mode, codes[1:]))
        else:
            plain.setdefault(codes[0], []).append((src, mode, codes[1:]))
    else:
        plain.setdefault(codes[0], []).append((src, mode, codes[1:]))

def render_operand(mode, codes, mem, pc):
    # codes: список опкод/плейсхолдер; возвращает (текст операнда, число доп.байт)
    # разделяем первые байты (уже совпавшие) и операнды
    out = []
    i = 0
    extra = 0
    for c in codes:
        if re.match(r'^[0-9A-F]{2}$', c):
            continue  # это уже часть кода (учтена в match)
        if c in ('ii',):   out.append(f'#$%02X' % mem[pc+extra]); extra += 1
        elif c == 'dd':    out.append('$%02X' % mem[pc+extra]); extra += 1
        elif c in ('jj','kk','hh','ll'):
            v = (mem[pc+extra] << 8) | mem[pc+extra+1]
            if c == 'jj':
                out.append('#$%04X' % v)
            else:
                out.append('$%04X' % v)
            extra += 2; break
        elif c == 'xb':
            b = mem[pc+extra]; txt, sz = decode_xb(b)
            out.append(txt); extra += 1 + sz
            break
        elif c == 'rr':
            rel = mem[pc+extra]
            if rel & 0x80: rel -= 256
            out.append('$%04X' % ((pc+extra+1+rel) & 0xFFFF)); extra += 1
        elif c == 'lb':
            extra += 1; out.append('loop')
        elif c == 'pg':
            out.append('page$%02X' % mem[pc+extra]); extra += 1
        elif c in ('OO','xx','mq','IiiI'):
            out.append(f'[{c}]'); 
        if c in ('ff','ee'):
            # IDX1/IDX2: ff = 8-бит смещение, ee ff = 16-бит
            pass
    # долина после break для ee/ff — обработаем особые случаи при необходимости
    return ((', '.join(out) if out else ''), extra)

def disasm_one(mem, pc):
    b = mem[pc]
    cands = None
    cands = None; start = 1
    if b == 0x18 or b in (0x19, 0x1A, 0x11, 0x4A, 0x5A):
        b2 = mem[pc+1] if pc+1 < len(mem) else 0
        cands = prefixed.get((f'{b:02X}', f'{b2:02X}'))
        if cands: start = 2
    if not cands:
        cands = plain.get(f'{b:02X}')
    if not cands:
        return (f'.byte ${b:02X}', 1, None)
    # выбираем кандидата по режиму: пробуем по длине доступных байт
    # приоритет: конкретный размер операнда, определённый по таблице
    best = None
    for src, mode, codes in cands:
        # считаем размер операнда по плейсхолдерам
        size = 0
        for c in codes:
            if re.match(r'^[0-9A-F]{2}$', c): continue
            if c in ('ii','dd','rr','lb','pg'): size += 1
            elif c in ('jj','kk','hh','ll'): size += 2
            elif c == 'xb': size += 2  # постбайт + возможный offset (макс)
            elif c in ('ee','ff'): size += 2
        if best is None or size < best[0]:
            best = (size, src, mode, codes)
    size, src, mode, codes = best
    # базовый размер = start + size (для xb поправим по реальному постбайту ниже)
    op, extra = render_operand(mode, codes, mem, pc+start)
    # если в codes был xb — render уже посчитал extra корректно (от pc+start)
    return (f'{src}  {op}', start + extra, (src, mode))

def disasm(mem, start, count, base=0):
    pc = start
    out = []
    for _ in range(count):
        if pc >= len(mem): break
        text, size, info = disasm_one(mem, pc)
        out.append(f'{pc+base:04X}: ' + ' '.join(f'{b:02X}' for b in mem[pc:pc+size]) + f'  {text}')
        pc += size
    return out

if __name__ == '__main__':
    fn = sys.argv[1]
    start = int(sys.argv[2], 16)
    count = int(sys.argv[3], 10)
    base = int(sys.argv[4], 16) if len(sys.argv) > 4 else 0
    mem = open(fn,'rb').read()
    for line in disasm(mem, start, count, base):
        print(line)

# ---------- рекурсивный обход (follow) ----------
import re as _re
def _branch_target(text, pc, size):
    m = _re.search(r'\$([0-9A-F]{4})', text)
    return int(m.group(1), 16) if m else None

def follow(mem, entries, base=0, maxaddr=None):
    """DFS по коду. Возвращает: ins {addr:(text,size,info)}, calls, branches."""
    if maxaddr is None: maxaddr = len(mem)
    todo = list(entries)
    seen = set()
    ins = {}
    calls = []
    branches = []
    while todo:
        pc = todo.pop()
        while True:
            if pc in seen or pc >= maxaddr: break
            text, size, info = disasm_one(mem, pc)
            seen.add(pc)
            ins[pc] = (text, size, info)
            m = _re.match(r'^([A-Z\.]+)', text)
            mn = m.group(1) if m else ''
            tgt = _branch_target(text, pc, size)
            BR = ('BRA','BRN','BHI','BLS','BCC','BCS','BNE','BEQ','BVC','BVS',
                  'BPL','BMI','BGE','BLT','BGT','BLE','LBRA','LBRN','LBHI','LBLS',
                  'LBCC','LBCS','LBNE','LBEQ','LBVC','LBVS','LBPL','LBMI','LBGE',
                  'LBLT','LBGT','LBLE','DBEQ','DBNE','IBEQ','IBNE','TBEQ','TBNE')
            if mn in ('JSR','BSR','CALL'):
                if tgt is not None:
                    calls.append((pc, tgt)); todo.append(tgt)
            elif mn in BR and tgt is not None:
                branches.append((pc, tgt)); todo.append(tgt)
            if mn in ('RTS','RTI','RTC','WAI','STOP','BGND') or text.startswith('.byte'):
                break
            pc += size
    return ins, calls, branches

def dump_follow(mem, entries, base, out_fn):
    ins, calls, branches = follow(mem, entries, base)
    with open(out_fn, 'w', encoding='utf-8') as f:
        for a in sorted(ins):
            text, size, info = ins[a]
            f.write(f'{a+base:04X}: ' + ' '.join(f'{b:02X}' for b in mem[a:a+size]).ljust(20) + f'  {text}\n')
        f.write('\n--- CALLS ---\n')
        for a,t in sorted(set(calls)): f.write(f'{a+base:04X} -> {t+base:04X}\n')
        f.write('\n--- BRANCHES ---\n')
        for a,t in sorted(set(branches)): f.write(f'{a+base:04X} -> {t+base:04X}\n')
    return len(ins), len(set(calls))
