"""Conformance, error and isolation checks for the three implementations."""
from pathlib import Path
from random import Random
import os
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from textprep import normalize, InvalidText

PROGRAMS = {"C": [ROOT / "build" / "textprep-c"],
            "C++": [ROOT / "build" / "textprep-cpp"],
            "Python": [sys.executable, ROOT / "python" / "textprep_cli.py"]}
MODES = [[], ["--lower"], ["--keep-bom"], ["--lower", "--keep-bom"]]
RUNS = 0


def compile_example(language, header, source, compiler, dialect):
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        shutil.copyfile(ROOT / language / header, dest / header)
        example = f"sample.{language}"
        (dest / example).write_text(source, encoding="ascii")
        command = shlex.split(compiler) + [f"-std={dialect}", "-Wall", "-Wextra", "-Werror",
                                          "-Wconversion", "-Wpedantic", example, "-o", "run"]
        subprocess.run(command, cwd=temp, check=True, timeout=30)
        subprocess.run([dest / "run"], cwd=temp, check=True, timeout=10)


def reference(s, args):
    # Independent oracle based on Python whitespace after excluding U+001C..001F.
    def white(ch):
        return ch.isspace() and not (28 <= ord(ch) <= 31)
    out = []
    for ch in s:
        if white(ch):
            if out and out[-1] != " ":
                out.append(" ")
        elif ch == "\ufeff" and not out and "--keep-bom" not in args:
            continue
        else:
            out.append(ch.lower() if "--lower" in args and ch.isascii() else ch)
    return "".join(out).rstrip(" ")


class Tests(unittest.TestCase):
    def check(self, data, expected, flags=(), error=None):
        global RUNS
        for lang, app in PROGRAMS.items():
            RUNS += 1
            p = subprocess.run([*app, *flags], input=data, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, 0 if not error else 2, (lang, flags, p.stderr))
            self.assertEqual(len(p.stdout), len(expected), lang)
            self.assertTrue(p.stdout == expected, (lang, flags, p.stdout[:70]))
            if error:
                self.assertIn(error, p.stderr)
            else:
                self.assertEqual(p.stderr, b"")

    def test_known_records(self):
        self.check(b"", b"")
        self.check(b"\n \t\n    ", b"\n\n\n")
        self.check(b"\xef\xbb\xbfA\tB\r\n C", b"A B\nC\n")
        self.check("\ufeff \ufeffA\ufeffB  A\u0301 É".encode(),
                   "a\ufeffb a\u0301 É\n".encode(), ["--lower"])
        self.check(" \ufeff \ufeffX \n".encode(), "\ufeff \ufeffx\n".encode(),
                   ["--keep-bom", "--lower"])
        self.check(b"Hello \x1c\x1d\x1e\x1f world", b"Hello \x1c\x1d\x1e\x1f world\n")
        self.check("\u200B \u200d\u2060⛵".encode(), "\u200B \u200d\u2060⛵\n".encode())
        self.check(b"", b"", ["--unknown"], b"Usage")
        self.check(b"", b"", ["--lower", "--lower"], b"Usage")

    def test_errors(self):
        bad = [b"\x00", b"\x00\x80", b"\x80", b"\xc0\xaf", b"\xe0\x80\x80",
               b"\xf0\x8f\xbf\xbf", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xf5",
               b"\xff", b"\xc2", b"\xe2\x82", b"\xf0\x9f\x92", b"\xe2(\xa1", b"\xe2\x00"]
        for fragment in bad:
            self.check(b" ok \n" + "é ".encode() + fragment + b"\nignored", b"ok\n",
                       error=b"malformed UTF-8 or NUL at byte 3")
        self.check(b" A" + b" " * ((1 << 20) - 2) + b"\n", b"A\n")
        self.check(b" " * (1 << 20) + b"X\n", b"", error=b"record too long")

    def test_equivalence_and_idempotence(self):
        rng = Random(195)
        chars = " \t\r\v\u202f\u3000\ufeffAaZz😀e\u0301Αßİ中\u200d\x1f"
        rows = ["".join(rng.choices(chars, k=rng.randrange(100))) for _ in range(2000)]
        raw = ("\n".join(rows) + "\n").encode()
        for flags in MODES:
            expected = ("\n".join(reference(s, flags) for s in rows) + "\n").encode()
            self.check(raw, expected, flags)
            self.check(expected, expected, flags)

    def test_unicode_scalars(self):
        # All legal nonzero Unicode scalars except LF (record delimiter).
        # Split records so no input exceeds the documented record cap.
        raw, expected = bytearray(), bytearray()
        for base in range(0, 0x110000, 0x20000):
            line = "".join(chr(n) for n in range(base, min(0x110000, base + 0x20000))
                           if n not in (0, 10) and not 0xd800 <= n <= 0xdfff)
            raw.extend(line.encode() + b"\n")
            expected.extend(reference(line, ["--lower"]).encode() + b"\n")
        self.check(bytes(raw), bytes(expected), ["--lower"])

    def test_isolated_apis(self):
        self.assertEqual(normalize(b" \tA\n B ", lower=True), b"a b")
        with self.assertRaises(TypeError):
            normalize("bad")
        with self.assertRaises(TypeError):
            normalize(b"bad", lower=1)
        with self.assertRaises(InvalidText) as cm:
            normalize(b"abc\x00\xff")
        self.assertEqual(cm.exception.offset, 3)
        compile_example("c", "textprep.h", r'''
#include "textprep.h"
#include <assert.h>
int main(void) {
    uint8_t *data = NULL;
    size_t n = 0, at = 0;
    assert(tp_normalize(" A\tB ", 5, TP_LOWER, &data, &n, NULL) == TP_OK);
    assert(n == 3 && !memcmp(data, "a b", 3));
    free(data);
    assert(tp_normalize(NULL, 0, 0, &data, &n, NULL) == TP_OK && !data && !n);
    assert(tp_normalize("ab\0", 3, 0, &data, &n, &at) == TP_INVALID_TEXT);
    assert(at == 2 && !data && !n);
    assert(tp_normalize(NULL, 1, 0, &data, &n, &at) == TP_BAD_ARGUMENT);
    assert(tp_normalize("", 0, 4, &data, &n, &at) == TP_BAD_ARGUMENT);
    assert(tp_normalize("", 0, 0, NULL, NULL, &at) == TP_BAD_ARGUMENT);
    return 0;
}
''', os.getenv("CC", "cc"), "c11")
        compile_example("cpp", "textprep.hpp", r'''
#include "textprep.hpp"
#include <cassert>
int main() {
    assert(textprep::normalize(" A\tB ", true) == "a b");
    try { textprep::normalize(std::string_view("ab\0",3)); }
    catch (const textprep::InvalidText &e) { return e.offset == 2 ? 0 : 1; }
    return 1;
}
''', os.getenv("CXX", "c++"), "c++17")


def bench():
    count = 40000
    data = ("\ufeff  TÉXT  \t demo 東京 😀  " + "Z" * 30 + " \r\n").encode() * count
    print(f"Records={count} bytes={len(data)}, median of three runs")
    for label, cmd in PROGRAMS.items():
        times = []
        for _ in range(3):
            start = time.perf_counter()
            subprocess.run(cmd + ["--lower"], input=data, stdout=subprocess.DEVNULL,
                           check=True, timeout=45)
            times.append(time.perf_counter() - start)
        t = statistics.median(times)
        print(f"{label} {t:.4f} s {count/t:.0f} records/s {len(data)/2**20/t:.2f} MiB/s")


if __name__ == "__main__":
    if sys.argv[1:] == ["--bench"]:
        bench()
    else:
        runner = unittest.main(verbosity=2, exit=False)
        print(f"CLI invocations: {RUNS}")
        sys.exit(not runner.result.wasSuccessful())
