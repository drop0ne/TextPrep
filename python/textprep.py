"""Conservative single-record preprocessing of UTF-8 bytes."""
MAX_BYTES = 1 << 20
_SPACE = frozenset("\t\n\v\f\r \x85\xa0\u1680\u2028\u2029\u202f\u205f\u3000"
                   + "".join(map(chr, range(0x2000, 0x200B))))


class InvalidText(ValueError):
    def __init__(self, offset: int):
        self.offset = offset
        super().__init__(f"malformed UTF-8 or NUL at byte {offset}")


def normalize(data: bytes, *, lower: bool = False, keep_bom: bool = False) -> bytes:
    """Trim and collapse Unicode whitespace, optionally lowercase ASCII A to Z."""
    if not isinstance(data, bytes) or type(lower) is not bool or type(keep_bom) is not bool:
        raise TypeError("expected bytes and boolean options")
    if len(data) > MAX_BYTES:
        raise ValueError("record too long")
    nul = data.find(b"\0")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidText(min(nul, exc.start) if nul >= 0 else exc.start) from None
    if nul >= 0:
        raise InvalidText(nul)

    out = bytearray()
    pending = False
    for ch in text:
        if ch in _SPACE:
            pending = bool(out)
            continue
        if not out and ch == "\ufeff" and not keep_bom:
            continue
        if pending:
            out.append(32)
            pending = False
        cp = ord(ch)
        if cp < 128:
            out.append(cp + 32 if lower and 65 <= cp <= 90 else cp)
        else:
            out.extend(ch.encode("utf-8"))
    return bytes(out)
