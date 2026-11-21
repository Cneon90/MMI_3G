# Финальный экстрактор Audi head unit imagefs (формат из dump_hbcifs).
# attr: size u16, extattr u16, ino u32, mode u32, gid u32, uid u32, mtime u32
# file: offset u32, size u32, path\0   (offset от начала header'а)
# dir:  path\0 ; symlink: sym_off u16, sym_size u16, path\0 ; device: dev,rdev,path
import sys, struct, os

def main():
    data = open(sys.argv[1], 'rb').read()
    outdir = sys.argv[2] if len(sys.argv) > 2 else 'ifs_out'
    os.makedirs(outdir, exist_ok=True)

    # 1) LZO-распаковка (чанки: u16 BE len, 0 = конец)
    sig = bytes.fromhex('eb7eff00')
    o = data.find(sig)
    import lzallright
    startup_size, stored_size = struct.unpack_from('<II', data, o + 32)
    pos = o + startup_size
    uncomp = bytearray()
    while pos + 2 <= len(data):
        ln = (data[pos] << 8) | data[pos + 1]
        pos += 2
        if ln == 0:
            break
        uncomp.extend(lzallright.LZOCompressor.decompress(data[pos:pos + ln]))
        pos += ln
    print('LZO: %d байт -> %d байт' % (pos, len(uncomp)))
    d = bytes(uncomp)

    # 2) imagefs header
    if d[:7] != b'imagefs':
        print('нет магии imagefs!'); return
    dir_offset = struct.unpack_from('<I', d, 16)[0]
    print('dir_offset=%d' % dir_offset)

    # 3) обход записей
    pos = dir_offset
    files, dirs = [], []
    n = 0
    while pos + 24 <= len(d):
        size, extattr = struct.unpack_from('<HH', d, pos)
        if size < 24:
            break
        ino = struct.unpack_from('<I', d, pos + 4)[0]
        mode = struct.unpack_from('<I', d, pos + 8)[0]
        t = mode & 0xF000
        path = b''
        foff = fsize = 0
        if t == 0x8000:  # file
            foff, fsize = struct.unpack_from('<II', d, pos + 24)
            end = d.find(b'\x00', pos + 32, pos + 32 + 4096)
            path = d[pos + 32:end]
            files.append((path.decode('latin1'), foff, fsize, mode, ino))
            pos += size
        elif t == 0x4000:  # dir
            end = d.find(b'\x00', pos + 24, pos + 24 + 4096)
            path = d[pos + 24:end]
            dirs.append(path.decode('latin1'))
            pos += size
        elif t == 0xA000:  # symlink
            end = d.find(b'\x00', pos + 28, pos + 28 + 4096)
            path = d[pos + 28:end]
            pos += size
        else:
            pos += size
        n += 1
        if n > 20000:
            break
    print('записей: %d, файлов: %d, каталогов: %d' % (n, len(files), len(dirs)))

    # 4) извлечение файлов
    manifest = []
    extracted = 0
    for path, foff, fsize, mode, ino in files:
        p = path.lstrip('/') if isinstance(path, str) else path.decode('latin1', 'replace').lstrip('/')
        if not p:
            continue
        p = p.replace('\\', '_').replace(':', '_')
        fp = os.path.join(outdir, p)
        try:
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'wb').write(d[foff:foff + fsize])
            manifest.append('%8d %8d %s' % (fsize, foff, path if isinstance(path, str) else path.decode('latin1', 'replace')))
            extracted += 1
        except Exception as e:
            print('skip', p, e)
    open(os.path.join(outdir, 'MANIFEST.txt'), 'w').write('\n'.join(manifest))
    print('извлечено файлов: %d -> %s' % (extracted, outdir))

if __name__ == '__main__':
    main()
