# Извлечение классов DSI/keypanel из lsd.jxe (ZIP-контейнер J9)
import zipfile, struct, os, re, io

d = open('ifs_out/mnt/ifs-root/lsd/lsd.jxe', 'rb').read()
eocds = [m.start() for m in re.finditer(b'PK\x05\x06', d)]
print('EOCD:', len(eocds))
os.makedirs('jxe_classes', exist_ok=True)
best = None
for e in eocds:
    try:
        (sig, disk, cd_disk, n_disk, n_total, cd_size, cd_off, clen) = struct.unpack_from('<IHHHHIIH', d, e)
        zstart = e - cd_size - cd_off
        if zstart < 0 or n_total < 100:
            continue
        blob = d[zstart:e + 22 + clen]
        z = zipfile.ZipFile(io.BytesIO(blob))
        names = z.namelist()
        print('zip @%X: %d файлов' % (zstart, len(names)))
        best = (z, names)
        break
    except Exception as ex:
        print('skip EOCD %X: %s' % (e, str(ex)[:60]))

if best:
    z, names = best
    kp = [n for n in names if 'eypanel' in n.lower() or ('dsi' in n.lower() and n.endswith('.class'))]
    print('keypanel/dsi классов: %d' % len(kp))
    for n in kp[:50]:
        print('  ', n)
    for n in names:
        ln = n.lower()
        if 'keypanel' in ln or ('org/dsi/ifc' in ln and ln.endswith('.class')):
            try:
                z.extract(n, 'jxe_classes')
            except Exception as ex:
                print('skip', n, str(ex)[:60])
    print('готово, извлечено в jxe_classes/')
else:
    print('валидный ZIP не найден')
