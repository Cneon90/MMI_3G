# Рекурсивный обход кода HC08 от точки входа (follow branches/jsr/jmp).
# Строит карту достижимого кода с инструкциями в порядке первого достижения.
from capstone import *
import sys

md = Cs(CS_ARCH_M680X, CS_MODE_M680X_HCS08)
md.skipdata = True  # неизвестные байты пропускаем как data

def follow(d, start, base=0, maxaddr=None):
    if maxaddr is None:
        maxaddr = len(d)
    todo = [start]
    seen = set()
    order = []
    branches = []  # (addr, target) переходы
    calls = []
    while todo:
        pc = todo.pop()
        while True:
            if pc in seen or pc < 0 or pc >= maxaddr:
                break
            seen.add(pc)
            # capstone дизасм одной инструкции
            ins = None
            for i in md.disasm(d[pc:pc+8], pc, count=1):
                ins = i
                break
            if ins is None:
                # неизвестный байт — пропускаем как data, помечаем
                order.append((pc, '.byte %02X' % d[pc], 'data?'))
                pc += 1
                seen.add(pc-0) if False else None
                continue
            order.append((ins.address, ins.mnemonic, ins.op_str))
            m, ops = ins.mnemonic, ins.op_str
            if m.startswith('bra') or m in ('bra', 'brn', 'bhi', 'bls', 'bcc', 'bcs', 'bne', 'beq',
                                            'bhcc', 'bhcs', 'bpl', 'bmi', 'bmc', 'bms', 'bih', 'bil'):
                # короткая ветвь: цель = next + rel8
                rel = int(ops.lstrip('$'), 16) if ops.startswith('$') else int(ops, 16)
                tgt = ins.address + 2 + rel
                branches.append((ins.address, tgt))
                todo.append(tgt)
                pc = ins.address + 2
                continue
            elif m == 'jmp' or m == 'jsr':
                if ops.startswith('$'):
                    tgt = int(ops.lstrip('$'), 16)
                    if m == 'jsr':
                        calls.append((ins.address, tgt))
                        todo.append(tgt)
                    else:
                        branches.append((ins.address, tgt))
                        todo.append(tgt)
                # jmp ,x / jsr ,x — косвенные: стоп на этом пути
                pc = ins.address + ins.size
                continue
            elif m == 'rts' or m == 'rti' or m == 'stop' or m == 'wait':
                break
            pc = ins.address + ins.size
    return order, branches, calls

if __name__ == '__main__':
    fn = sys.argv[1] if len(sys.argv) > 1 else 'k0942_ext/B8PA_MMI_FilledAee.bin'
    start = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x4020
    length = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x10000
    d = open(fn, 'rb').read()
    order, branches, calls = follow(d, start, 0, min(length, len(d)))
    print('достижимых инструкций: %d, ветвлений: %d, вызовов: %d' % (len(order), len(branches), len(calls)))
    with open('flow_' + '%04X' % start + '.txt', 'w') as f:
        for a, m, o in order:
            f.write('%04X: %-10s %s\n' % (a, m, o))
        f.write('\n--- ВЕТВЛЕНИЯ ---\n')
        for a, t in sorted(set(branches)):
            f.write('%04X -> %04X\n' % (a, t))
        f.write('\n--- ВЫЗОВЫ ---\n')
        for a, t in sorted(set(calls)):
            f.write('%04X -> %04X\n' % (a, t))
    print('карта -> flow_%04X.txt' % start)
    # первые инструкции
    for a, m, o in order[:40]:
        print('%04X: %-10s %s' % (a, m, o))
