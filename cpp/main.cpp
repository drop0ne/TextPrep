#include <new>
#include "textprep.hpp"
#include "../common/driver.h"

static int process(const char *data, size_t n, unsigned flags, size_t *offset)
{
    try {
        const auto result = textprep::normalize({data, n}, flags & 1u, flags & 2u);
        return write_record(result.data(), result.size());
    } catch (const textprep::InvalidText &e) {
        *offset = e.offset;
        return 2;
    } catch (const std::length_error &) {
        return 3;
    } catch (const std::bad_alloc &) {
        return 1;
    }
}

int main(int argc, char **argv) { return drive(argc, argv, process); }
