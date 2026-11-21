#include "stub/openssl/evp.h"
static EVP_MD_CTX g_ctx;
EVP_MD_CTX *EVP_MD_CTX_new(void) { return &g_ctx; }
void EVP_MD_CTX_free(EVP_MD_CTX *ctx) { (void)ctx; }
int EVP_DigestInit_ex(EVP_MD_CTX *ctx, const EVP_MD *type, void *e) { (void)ctx;(void)type;(void)e; return 1; }
int EVP_DigestUpdate(EVP_MD_CTX *ctx, const void *d, unsigned int c) { (void)ctx;(void)d;(void)c; return 1; }
int EVP_DigestFinal_ex(EVP_MD_CTX *ctx, unsigned char *md, unsigned int *s) { (void)ctx;(void)md;(void)s; return 1; }
