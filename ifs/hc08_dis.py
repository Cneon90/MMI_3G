# HC08/HCS08 дизасм обёртка для анализа прошивки панели MMI (B8PA_MMI).
# Использование:
#   python -I hc08_dis.py B8PA_MMI_FilledAee.bin <адрес> [длина]
# Ключевые точки (векторы @0x17FDE+34): RESET=$4020, SCI1RX=$413B,
# SWI=$4255, RES(FFEE)=$44B3, default=$40A6.
# Обработчик SCI1RX — диспетчер состояния (jmp ,x по таблице) — вести вручную.
from capstone import *
import sys

md = Cs(CS_ARCH_M680X, CS_MODE_M680X_HCS08)

VECTORS = {
    'RTI': 0xFFDE, 'SWI': 0xFFE0, 'UNFOUND': 0xFFE2, 'IRQ': 0xFFE4,
    'CGI': 0xFFE6, 'TBM': 0xFFE8, 'ADC': 0xFFEA, 'KBI': 0xFFEC,
    'RES1': 0xFFEE, 'SCI1TX': 0xFFF0, 'SCI1RX': 0xFFF2, 'RES2': 0xFFF4,
    'SCI2TX': 0xFFF6, 'SCI2RX': 0xFFF8, 'TIM1O': 0xFFFA, 'TIM1C': 0xFFFC,
    'RESET': 0xFFFE,
}

def vectors(d):
    base = 0x18000 - 34
    out = {}
    for i, (name, addr) in enumerate(VECTORS.items()):
        v = int.from_bytes(d[base + i*2: base + i*2 + 2], 'big')
        out[name] = v
        print('$%04X %-8s -> $%04X%s' % (addr, name, v, ' <<<' if v != 0x40A6 else ''))
    return out

if __name__ == '__main__':
    fn = sys.argv[1] if len(sys.argv) > 1 else 'B8PA_MMI_FilledAee.bin'
    addr = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x4020
    length = int(sys.argv[3], 16) if len(sys.argv) > 3 else 200
    d = open(fn, 'rb').read()
    if len(sys.argv) > 2 and sys.argv[2].lower() == 'vectors':
        vectors(d)
        sys.exit(0)
    for i in md.disasm(d[addr:addr + length], addr):
        print('%04X: %-10s %s' % (i.address, i.mnemonic, i.op_str))
