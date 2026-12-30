"""Filter LF-delimited records from standard input."""
import sys
from textprep import MAX_BYTES, normalize

USAGE = ("Usage: textprep [--lower] [--keep-bom]\n"
         "Read LF-delimited UTF-8. Trim and collapse whitespace per record.")


def main(args):
    if args == ["--help"]:
        print(USAGE)
        return 0
    if len(set(args)) != len(args) or set(args) - {"--lower", "--keep-bom"}:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        while raw := sys.stdin.buffer.readline(MAX_BYTES + 1):
            result = normalize(raw.removesuffix(b"\n"), lower="--lower" in args,
                               keep_bom="--keep-bom" in args)
            sys.stdout.buffer.write(result + b"\n")
        sys.stdout.buffer.flush()
        return 0
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    except (OSError, MemoryError):
        print("I/O or allocation failure", file=sys.stderr)
        try:
            sys.stdout.buffer.close()
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
