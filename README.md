# TextPrep 0.1.0

**Copyright © 2026 Jacob Dougherty. All rights reserved.**

This code is public for researchers and testers. For licensing and permissions,
contact [drop0ne@outlook.com](mailto:drop0ne@outlook.com). I’m open to fair,
good-faith proposals. [Read the full notice](LICENSE).

A small, deterministic preprocessing filter for UTF-8 text records. It trims
and collapses Unicode whitespace. Lowercasing ASCII and preserving the initial
byte order mark are optional. Each language runs offline using its standard
library. Version 0.1.0 is the first release of the profile below.

## Quick start

Run from this directory. Python 3.9+ works on its own. Make builds two
native CLIs with C11 and C++17 compilers in a POSIX shell.

~~~sh
make
printf '  Hello\tCAFÉ  \n' | ./build/textprep-c --lower
printf '  Hello\tCAFÉ  \n' | ./build/textprep-cpp --lower
printf '  Hello\tCAFÉ  \n' | python3 python/textprep_cli.py --lower
~~~

Each emits **hello cafÉ** followed by LF. All support **--lower** and
**--keep-bom** in either order. Both options default to off.

## Profile and record contract

1. Validate each record as strict UTF-8 without NUL. Reject malformed
   sequences, overlong encodings, surrogate values and scalars outside the
   Unicode range. Report the zero-based byte offset of NUL or the first byte
   of a malformed sequence, relative to that record.
2. Treat the following fixed Unicode White_Space code points as whitespace.
   The list is hexadecimal and ranges are inclusive.

   0009–000D, 0020, 0085, 00A0, 1680, 2000–200A, 2028, 2029, 202F, 205F, 3000.

3. Discard leading and trailing whitespace. Collapse each internal run to
   one U+0020. By default, discard all U+FEFF characters among the leading
   whitespace before the first content character. Preserve them as content
   with **--keep-bom**. Always preserve U+FEFF after content.
4. With **--lower**, map U+0041 through U+005A to U+0061 through U+007A.
   Preserve every other scalar and its original UTF-8 encoding.

The transformation is idempotent for a fixed option set. It is intentionally
lossy. There is no NFC, NFKC, accent removal, language-specific casing or full
Unicode case folding. Keep the source when exact formatting matters. Do not
apply this profile to structured fields or code when whitespace is meaningful.
In particular, it converts tab delimiters to spaces.

The CLI consumes LF-delimited records such as RecordStream --emit output. It
removes the LF delimiter, normalizes the payload and writes one LF per record,
including empty records and a final unterminated nonempty input. CR before an
LF is part of the payload and is trimmed. Empty input yields no output. The
libraries normalize one supplied payload, so embedded LF counts as whitespace.
The payload cap for both APIs and CLIs is 1,048,576 bytes before preprocessing.
Each record requires linear time and bounded temporary memory. No state survives
between records.

CLI status 0 means success, 1 means an allocation or I/O failure, and 2 means an
invalid option, malformed record or size limit. A rejected record produces no
output of its own. Earlier records may have been written. Check completion before
using an output file, especially when jobs run through a shell pipeline.

## Use one library

Copy the chosen header or Python module alone. No build-time table generation
or other project is needed. The common directory serves the native CLIs only.

| File | Interface | Failure handling |
| --- | --- | --- |
| c/textprep.h | tp_normalize(data, n, flags, &out, &length, &offset) | TP_BAD_ARGUMENT, TP_LIMIT, TP_NOMEM, TP_INVALID_TEXT |
| cpp/textprep.hpp | textprep::normalize(view, lower, keep_bom) returns std::string | std::length_error, std::bad_alloc, textprep::InvalidText with offset |
| python/textprep.py | normalize(data, lower=True, keep_bom=False) returns bytes | TypeError, MemoryError, ValueError, InvalidText with offset |

In C use a byte pointer and explicit byte length, plus distinct output locations.
Flags are zero or the bitwise combination of TP_LOWER and TP_KEEP_BOM. The
offset pointer can be NULL. On TP_OK free the output with free, even for a
zero-length result. The byte buffer has no NUL terminator. Failure clears
output pointer and length. In C++ provide an explicit string_view length for
potential embedded zero bytes. In Python pass bytes and boolean keyword options.
The tests include standalone interface examples and malformed-input handling.

## Verification and measurements

~~~sh
make test
make bench
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 make sanitize
make clean
~~~

Regular and AddressSanitizer/UndefinedBehaviorSanitizer runs passed 105 CLI
invocations each. The sanitizer build targets Linux GCC-compatible native CLIs.
The execution environment uses tracing, so leak detection was disabled. Isolated
API examples are compiled with strict warnings. Fixtures include all 1,112,062
Unicode scalar values other than NUL and LF, explicit NUL rejection and LF record
boundaries, 2,000 seeded random records under four option sets run twice, BOMs,
byte offsets, bad encodings and exact size limits.

On Linux x86-64 with GCC/G++ 14.2 at -O2 and Python 3.12, one local benchmark
measured 36.90 MiB/s for C, 28.57 MiB/s for C++ and 2.28 MiB/s for Python.
These are median wall times converted to input throughput over three CLI runs
with **--lower**, 40,000 synthetic records totaling 2,600,000 bytes, and output
sent to the null device. Re-run on the target system for deployment estimates.
