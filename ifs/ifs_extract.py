# Python-экстрактор QNX IFS (ifs-root.ifs) — по структурам из dumpifs/startup.h.
# Использование: python -I ifs_extract.py <файл.ifs> <каталог вывода>
import sys, struct, os, re

SIGNATURE = 0x00FF7EEB  # LE: EB 7E FF 00
S_IFMT, S_IFDIR, S_IFREG, S_IFLNK = 0xF000, 0x4000, 0x8000, 0xA000

def align4(x):
    return (x + 3) & ~3

def main():
    data = open(sys.argv[1], 'rb').read()
    outdir = sys.argv[2] if len(sys.argv) > 2 else 'ifs_out'
    sig = struct.pack('<I', SIGNATURE)
    offs = [m.start() for m in re.finditer(re.escape(sig), data)]
    if not offs:
        print('Сигнатура startup_header не найдена — возможно, сжатый образ или другой формат')
        # всё равно вырежем ELF-ы и строки
        offs = []
    o = offs[0] if offs else 0
    (version, flags1, flags2, header_size, machine) = struct.unpack_from('<HHBBH', data, o + 4)
    (startup_vaddr, paddr_bias, image_paddr, ram_paddr, ram_size,
     startup_size, stored_size, imagefs_paddr, imagefs_size) = struct.unpack_from('<9I', data, o + 14)
    info = struct.unpack_from('<48I', data, o + 54)
    comp = (flags1 & 0x1C) >> 2
    print('signature@%d ver=%d flags1=%02X compress=%d machine=%d' % (o, version, flags1, comp, machine))
    print('startup_size=%d stored_size=%d imagefs_paddr=0x%X imagefs_size=%d' % (
        startup_size, stored_size, imagefs_paddr, imagefs_size))
    print('info[0..13]:', ' '.join(hex(x) for x in info[:14]))

    os.makedirs(outdir, exist_ok=True)

    # ищем начало цепочки файловых записей: перебираем info[] как смещения
    def try_chain(start):
        pos = start
        entries = []
        for _ in range(5000):
            if pos + 12 > len(data):
                return None
            mode, uid, gid, mtime = struct.unpack_from('<HHHI', data, pos)
            if (mode & S_IFMT) not in (S_IFDIR, S_IFREG, S_IFLNK):
                return None
            if (mode & 0o7777) > 0o7777 or uid > 1000:
                return None
            if (mode & S_IFMT) == S_IFDIR:
                end = data.find(b'\x00', pos + 12, pos + 12 + 4096)
                if end < 0: return None
                path = data[pos + 12:end].decode('latin1')
                if not path or not all(32 <= ord(ch) < 127 or ch in '/' for ch in path):
                    return None
                entries.append(('dir', path, 0, 0))
                pos = align4(end + 1)
            elif (mode & S_IFMT) == S_IFREG:
                off, size = struct.unpack_from('<II', data, pos + 12)
                end = data.find(b'\x00', pos + 20, pos + 20 + 4096)
                if end < 0: return None
                path = data[pos + 20:end].decode('latin1')
                if not path or not all(32 <= ord(ch) < 127 or ch in '/' for ch in path):
                    return None
                if size > len(data) or (off and off > len(data)):
                    return None
                entries.append(('file', path, off, size))
                pos = align4(end + 1)
            elif (mode & S_IFMT) == S_IFLNK:
                sym_off, sym_size = struct.unpack_from('<HH', data, pos + 12)
                end = data.find(b'\x00', pos + 16, pos + 16 + 4096)
                if end < 0: return None
                path = data[pos + 16:end].decode('latin1')
                entries.append(('link', path, sym_off, sym_size))
                pos = align4(end + 1)
            else:
                pos = align4(pos + 24)
            if len(entries) > 4000:
                break
        return entries if len(entries) > 20 else None

    entries = None
    candidates = [info[i] - image_paddr if info[i] >= image_paddr else info[i] for i in range(len(info))]
    candidates += [startup_size, imagefs_paddr - image_paddr if imagefs_paddr else 0,
                   o + header_size + startup_size]
    for cand in candidates:
        if cand is None or cand <= 0 or cand >= len(data):
            continue
        try:
            entries = try_chain(cand)
        except Exception:
            entries = None
        if entries:
            print('Цепочка записей найдена со смещения %d (%d записей)' % (cand, len(entries)))
            break

    extracted = 0
    if entries:
        for kind, path, off, size in entries:
            p = path.lstrip('/')
            if kind == 'file' and size:
                fp = os.path.join(outdir, p.replace('\\', '_').replace(':', '_'))
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                try:
                    open(fp, 'wb').write(data[off:off + size])
                    extracted += 1
                except Exception as e:
                    print('skip', p, e)
    print('Извлечено файлов: %d' % extracted)

    # Резервный путь: вырезаем все ELF-ы и ищем строки-маркеры по всему образу
    elfs = [m.start() for m in re.finditer(b'\x7fELF', data)]
    elfdir = os.path.join(outdir, '_elfs')
    os.makedirs(elfdir, exist_ok=True)
    for idx, e in enumerate(elfs):
        # размер ELF: берём до следующего ELF или до конца
        nxt = elfs[idx + 1] if idx + 1 < len(elfs) else len(data)
        blob = data[e:nxt]
        try:
            (t, mach, ver, entry, phoff, shoff) = struct.unpack_from('<B9xHHIIII', blob, 0)[:6]
            phnum, shnum = struct.unpack_from('<HH', blob, 44)[1], struct.unpack_from('<HH', blob, 48)[1]
            end = e
            if shoff and shnum:
                end = max(end, e + shoff + shnum * 40)
            if phoff and phnum:
                for p in range(phnum):
                    po = phoff + p * 32
                    if po + 32 <= len(blob):
                        poff, pfilesz = struct.unpack_from('<II', blob, po + 4)[0:2] if False else struct.unpack_from('<II', blob, po + 8)[0:2]
                        end = max(end, e + poff + pfilesz)
            open(os.path.join(elfdir, 'elf_%04d_off%d.bin' % (idx, e)), 'wb').write(data[e:min(end, len(data))])
        except Exception:
            open(os.path.join(elfdir, 'elf_%04d_off%d.bin' % (idx, e)), 'wb').write(blob[:min(200000, len(blob))])
    print('Вырезано ELF-ов: %d' % len(elfs))

    # Строки-маркеры по всему образу
    for marker in (b'SPHKeyPanel', b'KeyPanel', b'E380', b'919 609', b'919609', b'DSIService'):
        hits = [m.start() for m in re.finditer(re.escape(marker), data)]
        print('маркер %s: %d попаданий, смещения: %s' % (marker.decode(), len(hits), hits[:8]))

if __name__ == '__main__':
    main()
