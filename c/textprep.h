#ifndef TEXTPREP_H
#define TEXTPREP_H

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* C11. Inputs and outputs are byte spans, without implicit NUL terminators. */
enum { TP_LOWER = 1, TP_KEEP_BOM = 2, TP_MAX_BYTES = 1048576 };
typedef enum { TP_OK, TP_BAD_ARGUMENT, TP_INVALID_TEXT, TP_LIMIT, TP_NOMEM } tp_status;

static inline int tp_space(uint32_t cp)
{
    return (cp >= 9 && cp <= 13) || cp == 32 || cp == 0x85 || cp == 0xa0 ||
           cp == 0x1680 || (cp >= 0x2000 && cp <= 0x200a) || cp == 0x2028 ||
           cp == 0x2029 || cp == 0x202f || cp == 0x205f || cp == 0x3000;
}

/* Return the UTF-8 byte length of one nonzero scalar, or zero on failure. */
static inline size_t tp_read(const uint8_t *p, size_t n, uint32_t *cp)
{
    uint8_t b = p[0];
    size_t length;
    uint32_t x;
    if (b && b <= 0x7f) {
        *cp = b;
        return 1;
    } else if (b >= 0xc2 && b <= 0xdf) {
        x = b & 31u;
        length = 2;
    } else if (b >= 0xe0 && b <= 0xef) {
        x = b & 15u;
        length = 3;
    } else if (b >= 0xf0 && b <= 0xf4) {
        x = b & 7u;
        length = 4;
    } else {
        return 0;
    }
    if (length > n) return 0;
    for (size_t i = 1; i < length; ++i) {
        if ((p[i] & 0xc0u) != 0x80u) return 0;
        x = (x << 6) | (p[i] & 63u);
    }
    if ((length == 3 && x < 0x800) || (length == 4 && x < 0x10000) ||
        (x >= 0xd800 && x <= 0xdfff) || x > 0x10ffff) return 0;
    *cp = x;
    return length;
}

/* Pass distinct output locations and release a successful buffer with free.
 * error_at may be NULL. TP_INVALID_TEXT identifies the first invalid byte or
 * the start of the first malformed sequence. No output is exposed on error. */
static inline tp_status tp_normalize(const void *data, size_t n, unsigned flags,
                                     uint8_t **out, size_t *length, size_t *error_at)
{
    if (out) *out = NULL;
    if (length) *length = 0;
    if (error_at) *error_at = 0;
    if (!out || !length || (!data && n) || (flags & ~3u)) return TP_BAD_ARGUMENT;
    if (n > TP_MAX_BYTES) return TP_LIMIT;
    if (!n) return TP_OK;

    const uint8_t *bytes = (const uint8_t *)data;
    uint8_t *result = (uint8_t *)malloc(n);
    if (!result) return TP_NOMEM;
    size_t used = 0;
    int pending = 0;
    for (size_t i = 0; i < n;) {
        uint32_t cp;
        size_t width = tp_read(bytes + i, n - i, &cp);
        if (!width) {
            free(result);
            if (error_at) *error_at = i;
            return TP_INVALID_TEXT;
        }
        if (tp_space(cp)) {
            pending = used != 0;
        } else if (used || cp != 0xfeff || (flags & TP_KEEP_BOM)) {
            if (pending) result[used++] = 32;
            pending = 0;
            if ((flags & TP_LOWER) && cp >= 65 && cp <= 90) {
                result[used++] = (uint8_t)(cp + 32);
            } else {
                memcpy(result + used, bytes + i, width);
                used += width;
            }
        }
        i += width;
    }
    *out = result;
    *length = used;
    return TP_OK;
}
#endif
