#include "textprep.h"
#include "../common/driver.h"

static int process(const char *data, size_t n, unsigned flags, size_t *offset)
{
    uint8_t *result = NULL;
    size_t length = 0;
    tp_status status = tp_normalize(data, n, flags, &result, &length, offset);
    if (status == TP_INVALID_TEXT) return 2;
    if (status == TP_LIMIT) return 3;
    if (status != TP_OK) return 1;
    int failed = write_record(result, length);
    free(result);
    return failed;
}

int main(int argc, char **argv) { return drive(argc, argv, process); }
