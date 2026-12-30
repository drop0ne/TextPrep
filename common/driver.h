#ifndef TEXTPREP_DRIVER_H
#define TEXTPREP_DRIVER_H
/* Native CLI only. The reusable libraries have no dependency on this file. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static const char usage[] =
    "Usage: textprep [--lower] [--keep-bom]\n"
    "Read LF-delimited UTF-8. Trim and collapse whitespace per record.\n";

typedef int (*processor)(const char *, size_t, unsigned, size_t *);
static int write_record(const void *data, size_t size)
{
    if (size && fwrite(data, 1, size, stdout) != size) return 1;
    return putchar('\n') == EOF ? 1 : 0;
}

static int drive(int argc, char **argv, processor process)
{
    if (argc == 2 && strcmp(argv[1], "--help") == 0) {
        fputs(usage, stdout);
        return 0;
    }
    unsigned flags = 0;
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--lower") && !(flags & 1u)) flags |= 1u;
        else if (!strcmp(argv[i], "--keep-bom") && !(flags & 2u)) flags |= 2u;
        else {
            fputs(usage, stderr);
            return 2;
        }
    }
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) < 0 ||
        _setmode(_fileno(stdout), _O_BINARY) < 0) return 1;
#endif
    const size_t cap = 1048576;
    char *line = (char *)malloc(cap);
    if (!line) {
        fputs("I/O or allocation failure\n", stderr);
        return 1;
    }
    int status = 0;
    size_t n = 0, offset = 0;
    int ch;
    while ((ch = getchar()) != EOF) {
        if (ch == '\n') {
            status = process(line, n, flags, &offset);
            if (status) break;
            n = 0;
        } else if (n == cap) {
            status = 3;
            break;
        } else {
            ((unsigned char *)line)[n++] = (unsigned char)ch;
        }
    }
    if (ferror(stdin)) status = 1;
    if (!status && n) status = process(line, n, flags, &offset);
    free(line);
    if (fflush(stdout) || ferror(stdout)) status = 1;
    if (status == 1) fputs("I/O or allocation failure\n", stderr);
    if (status == 2) fprintf(stderr, "malformed UTF-8 or NUL at byte %zu\n", offset);
    if (status == 3) fputs("record too long\n", stderr);
    return status == 3 ? 2 : status;
}
#endif
