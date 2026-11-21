#ifndef STUB_UCL_H
#define STUB_UCL_H
typedef unsigned char ucl_byte;
typedef ucl_byte * ucl_byte_p;
typedef unsigned int ucl_uint;
typedef void * ucl_void_p;
#define UCL_E_OK 0
int ucl_nrv2b_decompress_8(const ucl_byte_p src, ucl_uint src_len, ucl_byte_p dst, ucl_uint *dst_len, ucl_void_p ignore);
int ucl_nrv2d_decompress_8(const ucl_byte_p src, ucl_uint src_len, ucl_byte_p dst, ucl_uint *dst_len, ucl_void_p ignore);
int ucl_nrv2e_decompress_8(const ucl_byte_p src, ucl_uint src_len, ucl_byte_p dst, ucl_uint *dst_len, ucl_void_p ignore);
#endif
