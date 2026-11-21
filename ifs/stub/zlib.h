#ifndef STUB_ZLIB_H
#define STUB_ZLIB_H
typedef struct { int unused; } gzFile_stub;
#define gzFile gzFile_stub
#define gzread(f, b, n) (0)
#define gzdopen(fd, m) ((gzFile_stub){0})
#define gzclose(f) (0)
#define gzerror(f, e) (0)
#endif
