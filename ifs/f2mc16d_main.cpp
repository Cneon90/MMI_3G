// standalone F2MC-16 дизасм: обёртка над MAME-дизасматором
#include "stub_emu.h"
#include "f2mc16d.h"
#include <cstdio>

class file_buffer : public util::disasm_interface::data_buffer {
public:
    file_buffer(const u8 *base, size_t size) : m_base(base), m_size(size) {}
    virtual u8 r8(offs_t addr) const { return (addr < m_size) ? m_base[addr] : 0; }
    virtual u16 r16(offs_t addr) const { return (u16)(r8(addr) | (r8(addr+1) << 8)); }
    virtual u32 r32(offs_t addr) const { return (u32)(r16(addr) | ((u32)r16(addr+2) << 16)); }
private:
    const u8 *m_base;
    size_t m_size;
};

class my_disassembler : public f2mc16_disassembler {
public:
    using f2mc16_disassembler::disassemble;
};

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: f2mc16dasm <file> <start_hex> <length>\n");
        return 1;
    }
    FILE *fp = fopen(argv[1], "rb");
    if (!fp) { fprintf(stderr, "open failed\n"); return 1; }
    fseek(fp, 0, SEEK_END);
    long fsize = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    u8 *data = new u8[fsize];
    if (fread(data, 1, fsize, fp) != (size_t)fsize) { fprintf(stderr, "read failed\n"); return 1; }
    fclose(fp);

    u32 start = (u32)strtoul(argv[2], NULL, 16);
    u32 length = (u32)strtoul(argv[3], NULL, 16);

    file_buffer buf(data, (size_t)fsize);
    file_buffer params(data, (size_t)fsize);  // заглушка параметров
    my_disassembler dasm;

    u32 pc = start;
    while (pc < start + length && pc < (u32)fsize) {
        std::ostringstream line;
        u32 result = dasm.disassemble(line, pc, buf, params);
        printf("%06X: %s\n", pc, line.str().c_str());
        pc += result & ~(SUPPORTED | STEP_OUT | STEP_OVER | STEP_COND);
        if ((result & ~(SUPPORTED | STEP_OUT | STEP_OVER | STEP_COND)) == 0) pc += 1;
    }
    delete[] data;
    return 0;
}
