"""A QR code of a short text, for the two-step key: always version 5, error correction L, mask 0 (ISO/IEC 18004).
That version holds 106 bytes in one block, so there is nothing to choose and nothing to interleave; any reader
takes any mask."""

SIZE = 37
DATA_BYTES, CHECK_BYTES = 108, 26
MAX_BYTES = DATA_BYTES - 2              # the mode and the length take two


def _times(a: int, b: int) -> int:
    """Product in GF(256) with the QR code's polynomial."""
    out = 0
    while b:
        if b & 1:
            out ^= a
        a = (a << 1) ^ (0x11d if a & 0x80 else 0)
        b >>= 1
    return out


def _check_bytes(data: bytes) -> bytes:
    """The Reed-Solomon remainder of data."""
    gen, root = [1], 1
    for _ in range(CHECK_BYTES):
        gen = [a ^ _times(b, root) for a, b in zip(gen + [0], [0] + gen, strict=True)]
        root = _times(root, 2)
    rest = [0] * CHECK_BYTES
    for byte in data:
        factor = byte ^ rest[0]
        rest = [a ^ _times(g, factor) for a, g in zip(rest[1:] + [0], gen[1:], strict=True)]
    return bytes(rest)


def matrix(text: str) -> list[str]:
    """The modules, row by row, '1' dark; without the white margin a reader needs around it."""
    raw = text.encode('utf-8')
    if len(raw) > MAX_BYTES:
        raise ValueError(f'too long for the QR code ({len(raw)} bytes, at most {MAX_BYTES})')
    # byte mode, the length, the text, four zero bits: a whole number of bytes; then the standard's filling
    data = int(f'0100{len(raw):08b}' + ''.join(f'{b:08b}' for b in raw) + '0000', 2).to_bytes(len(raw) + 2, 'big')
    data += (b'\xec\x11' * DATA_BYTES)[:DATA_BYTES - len(data)]
    bits = [int(bit) for byte in data + _check_bytes(data) for bit in f'{byte:08b}']

    dots: list[list[int | None]] = [[None] * SIZE for _ in range(SIZE)]    # None: free for the data
    for top, left in ((0, 0), (0, SIZE - 7), (SIZE - 7, 0)):               # the three finders with their white edge
        for y in range(-1, 8):
            for x in range(-1, 8):
                if 0 <= top + y < SIZE and 0 <= left + x < SIZE:
                    ring = max(abs(y - 3), abs(x - 3))
                    dots[top + y][left + x] = int(ring not in (2, 4))
    for y in range(-2, 3):                                                 # the alignment pattern
        for x in range(-2, 3):
            dots[30 + y][30 + x] = int(max(abs(y), abs(x)) != 1)
    for i in range(8, SIZE - 8):                                           # the timing lines
        dots[6][i] = dots[i][6] = int(i % 2 == 0)
    # the format word (level L, mask 0), twice, and the module that is always dark
    word = 0x77c4
    first = [(8, x) for x in (0, 1, 2, 3, 4, 5, 7, 8)] + [(y, 8) for y in (7, 5, 4, 3, 2, 1, 0)]
    second = [(SIZE - 1 - i, 8) for i in range(7)] + [(8, SIZE - 8 + i) for i in range(8)]
    for places in (first, second):
        for i, (y, x) in enumerate(places):
            dots[y][x] = word >> (14 - i) & 1
    dots[SIZE - 8][8] = 1

    # the data: two columns at a time from the right, up and down in turn, the timing column skipped
    at, upward = 0, True
    for right in (*range(SIZE - 1, 6, -2), 5, 3, 1):
        for y in (range(SIZE - 1, -1, -1) if upward else range(SIZE)):
            for x in (right, right - 1):
                if dots[y][x] is None:
                    bit = bits[at] if at < len(bits) else 0
                    dots[y][x] = bit ^ int((x + y) % 2 == 0)                # mask 0
                    at += 1
        upward = not upward
    return [''.join(str(d) for d in row) for row in dots]
