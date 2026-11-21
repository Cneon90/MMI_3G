#ifndef STUB_EVP_H
#define STUB_EVP_H
typedef struct { int dummy; } EVP_MD_CTX;
typedef struct { int dummy; } EVP_MD;
#define EVP_md5() ((EVP_MD*)0)
EVP_MD_CTX *EVP_MD_CTX_new(void);
void EVP_MD_CTX_free(EVP_MD_CTX *ctx);
int EVP_DigestInit_ex(EVP_MD_CTX *ctx, const EVP_MD *type, void *e);
int EVP_DigestUpdate(EVP_MD_CTX *ctx, const void *d, unsigned int cnt);
int EVP_DigestFinal_ex(EVP_MD_CTX *ctx, unsigned char *md, unsigned int *s);
#endif
