"""A small QR code maker (standard library only), so a phone can open the desk's private link by pointing its camera.

matrix(text) -> list of rows of 0/1. Byte mode, error correction level L, versions 1 to 9 (up to 230 characters).
The code is drawn on the person's own computer; the link is never sent to a website to be turned into a picture.
"""
# version: (data codewords, error codewords per block, blocks, alignment pattern centres)
_V = {1: (19, 7, 1, ()), 2: (34, 10, 1, (6, 18)), 3: (55, 15, 1, (6, 22)), 4: (80, 20, 1, (6, 26)), 5: (108, 26, 1, (6, 30)),
      6: (136, 18, 2, (6, 34)), 7: (156, 20, 2, (6, 22, 38)), 8: (194, 24, 2, (6, 24, 42)), 9: (232, 30, 2, (6, 26, 46))}
_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x = _x << 1 ^ (0x11D if _x & 128 else 0)
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return _EXP[_LOG[a] + _LOG[b]] if a and b else 0


def _ec(data, n):
    g = [1]
    for i in range(n):
        g = [(g[k] if k < len(g) else 0) ^ (_mul(g[k - 1], _EXP[i]) if k else 0) for k in range(len(g) + 1)]
    r = list(data) + [0] * n
    for i in range(len(data)):
        f = r[i]
        for k in range(1, n + 1):
            r[i + k] ^= _mul(g[k], f)
    return r[-n:]


def _bch(v, poly, bits):
    d = v << bits
    for i in range(d.bit_length() - 1, bits - 1, -1):
        if d >> i & 1:
            d ^= poly << (i - bits)
    return v << bits | d


def _codewords(raw, v):
    size, n_ec, blocks, _ = _V[v]
    bits = "0100" + format(len(raw), "08b") + "".join(format(b, "08b") for b in raw)
    bits += "0" * min(4, size * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    data += [(0xEC, 0x11)[i % 2] for i in range(size - len(data))]
    w = size // blocks
    parts = [data[i * w:(i + 1) * w] for i in range(blocks)]
    ecs = [_ec(p, n_ec) for p in parts]
    return [p[i] for i in range(w) for p in parts] + [e[i] for i in range(n_ec) for e in ecs]


_MASKS = (lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0, lambda r, c: (r + c) % 3 == 0,
          lambda r, c: (r // 2 + c // 3) % 2 == 0, lambda r, c: r * c % 2 + r * c % 3 == 0,
          lambda r, c: (r * c % 2 + r * c % 3) % 2 == 0, lambda r, c: ((r + c) % 2 + r * c % 3) % 2 == 0)


def _penalty(m):
    n, p = len(m), 0
    for rows in (m, [list(x) for x in zip(*m)]):
        for row in rows:
            run = 1
            for i in range(1, n + 1):
                if i < n and row[i] == row[i - 1]:
                    run += 1
                else:
                    p += run - 2 if run >= 5 else 0
                    run = 1
            s = "".join(map(str, row))
            p += 40 * (s.count("10111010000") + s.count("00001011101"))
    p += 3 * sum(m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1] for r in range(n - 1) for c in range(n - 1))
    return p + 10 * int(abs(sum(map(sum, m)) * 20 / n / n - 10))


def matrix(text):
    raw = text.encode("utf-8")
    v = next((k for k in _V if len(raw) + 2 <= _V[k][0]), None)
    if v is None:
        raise ValueError("too long for a QR code")
    n = 17 + 4 * v
    m, fixed = [[0] * n for _ in range(n)], [[0] * n for _ in range(n)]

    def put(r, c, x):
        m[r][c], fixed[r][c] = int(x), 1
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= r0 + r < n and 0 <= c0 + c < n:
                    d = max(abs(r - 3), abs(c - 3))
                    put(r0 + r, c0 + c, d in (0, 1, 3))
    al = _V[v][3]
    for a in al:
        for b in al:
            if not fixed[a][b]:
                for r in range(-2, 3):
                    for c in range(-2, 3):
                        put(a + r, b + c, max(abs(r), abs(c)) != 1)
    for i in range(8, n - 8):
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    put(n - 8, 8, 1)
    fmt_a = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    fmt_b = [(n - 1 - i, 8) for i in range(7)] + [(8, n - 8 + i) for i in range(8)]
    for r, c in fmt_a + fmt_b:
        fixed[r][c] = 1
    if v >= 7:
        bits = _bch(v, 0x1F25, 12)
        for i in range(18):
            put(i // 3, n - 11 + i % 3, bits >> i & 1)
            put(n - 11 + i % 3, i // 3, bits >> i & 1)
    bits = [b >> i & 1 for b in _codewords(raw, v) for i in range(7, -1, -1)]
    k, up, c = 0, True, n - 1
    while c > 0:
        c -= c == 6
        for r in (range(n - 1, -1, -1) if up else range(n)):
            for cc in (c, c - 1):
                if not fixed[r][cc]:
                    m[r][cc] = bits[k] if k < len(bits) else 0
                    k += 1
        up, c = not up, c - 2
    best = None
    for q, f in enumerate(_MASKS):
        t = [[x ^ (not fixed[r][c] and f(r, c)) for c, x in enumerate(row)] for r, row in enumerate(m)]
        b = _bch(1 << 3 | q, 0x537, 10) ^ 0x5412  # level L is 01
        for i, ((r1, c1), (r2, c2)) in enumerate(zip(fmt_a, fmt_b)):
            t[r1][c1] = t[r2][c2] = b >> (14 - i) & 1
        p = _penalty(t)
        if best is None or p < best[0]:
            best = p, t
    return best[1]
