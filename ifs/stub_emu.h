#ifndef STUB_EMU_H
#define STUB_EMU_H

#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdarg>
#include <string>
#include <ostream>
#include <iostream>
#include <sstream>
#include <iomanip>
#include <vector>
#include <algorithm>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int8_t s8;
typedef int16_t s16;
typedef int32_t s32;
typedef uint32_t offs_t;

#define s8(x) ((s8)(x))
#define s16(x) ((s16)(x))
#define s32(x) ((s32)(x))

#define BIT(x, b, w) (((x) >> (b)) & ((1U << (w)) - 1))

#define SUPPORTED 0x80000000
#define STEP_OUT 0x40000000
#define STEP_OVER 0x20000000
#define STEP_COND 0x10000000
#define PAGED 0x00000004

inline void stream_format(std::ostream &stream, const char *fmt, ...) {
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    stream << buf;
}

namespace util {

inline void stream_format(std::ostream &stream, const char *fmt, ...) {
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    stream << buf;
}

class disasm_interface {
public:
    class data_buffer {
    public:
        virtual u8 r8(offs_t addr) const = 0;
        virtual u16 r16(offs_t addr) const = 0;
        virtual u32 r32(offs_t addr) const = 0;
        virtual ~data_buffer() {}
    };
    virtual u32 opcode_alignment() const = 0;
    virtual u32 interface_flags() const = 0;
    virtual u32 page_address_bits() const = 0;
    virtual offs_t disassemble(std::ostream &stream, offs_t pc, const data_buffer &opcodes, const data_buffer &params) = 0;
    virtual ~disasm_interface() {}
};

} // namespace util

#endif // STUB_EMU_H
