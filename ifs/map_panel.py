# Build a 64K CPU12 address image from the panel update container.
# Mapping (confirmed by reset vector $4020 -> container 0x14020):
#   container page 5 (0x14000-0x17FFF) -> MCU $4000-$7FFF  (fixed)
#   container page 0 (0x00000-0x03FFF) -> MCU $C000-$FFFF  (fixed)
#   container page 1..4                 -> MCU $8000-$BFFF  (paged window, PPAGE F9/FA/F8/FB)
# Vector table is relocated by IVBR to $7F00 (entries at $7F10..$7FFF).
import sys

def build(container_path, window_page=1):
    d = open(container_path, 'rb').read()
    img = bytearray(b'\x3F' * 0x10000)
    img[0x4000:0x8000] = d[0x14000:0x18000]
    img[0xC000:0x10000] = d[0x00000:0x04000]
    if 1 <= window_page <= 4:
        img[0x8000:0xC000] = d[window_page*0x4000:(window_page+1)*0x4000]
    return img

if __name__ == '__main__':
    fn = sys.argv[1] if len(sys.argv) > 1 else r'k0942_ext\B8PA_MMI_FilledAee.bin'
    page = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    out = sys.argv[3] if len(sys.argv) > 3 else 'panel_mapped.bin'
    open(out, 'wb').write(build(fn, page))
    print('wrote', out, 'window page', page)
