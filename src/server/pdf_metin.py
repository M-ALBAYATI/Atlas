"""The text of a PDF with the standard library alone, page by page and line by line, for the item test (gorsel_mcp pdf_oku).

The server has no internet and no poppler, so Claude's Read cannot open a PDF there (24.11.2026: a printout's content was left
untested, DEMO-4168). This reads what report printouts are made of: FlateDecode streams, object streams, simple fonts
(WinAnsi / MacRoman / Standard with /Differences) and ToUnicode maps (also two-byte codes). Text is placed by its position (text and
page matrices) and set into lines; a wide gap becomes two spaces so table columns stay apart. Images and drawn shapes are left out.

  python -I server/pdf_metin.py <file.pdf>
"""
import re, sys, zlib

WS = b' \t\r\n\f\x00'
DELIM = b'()<>[]{}/%'

# glyph names that are not a single ASCII letter (Adobe Glyph List, the part report fonts use); uniXXXX is read from the name
AGL = {'space': ' ', 'exclam': '!', 'quotedbl': '"', 'numbersign': '#', 'dollar': '$', 'percent': '%', 'ampersand': '&', 'quotesingle': "'",
       'quoteright': '’', 'quoteleft': '‘', 'parenleft': '(', 'parenright': ')', 'asterisk': '*', 'plus': '+', 'comma': ',', 'hyphen': '-',
       'minus': '-', 'period': '.', 'slash': '/', 'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6',
       'seven': '7', 'eight': '8', 'nine': '9', 'colon': ':', 'semicolon': ';', 'less': '<', 'equal': '=', 'greater': '>', 'question': '?',
       'at': '@', 'bracketleft': '[', 'backslash': '\\', 'bracketright': ']', 'asciicircum': '^', 'underscore': '_', 'grave': '`',
       'braceleft': '{', 'bar': '|', 'braceright': '}', 'asciitilde': '~', 'bullet': '•', 'endash': '–', 'emdash': '—', 'ellipsis': '…',
       'quotedblleft': '“', 'quotedblright': '”', 'quotedblbase': '„', 'quotesinglbase': '‚', 'degree': '°', 'section': '§',
       'paragraph': '¶', 'periodcentered': '·', 'multiply': '×', 'divide': '÷', 'plusminus': '±', 'copyright': '©', 'registered': '®',
       'trademark': '™', 'Euro': '€', 'sterling': '£', 'yen': '¥', 'cent': '¢', 'nbspace': ' ', 'uni00A0': ' ', 'mu': 'µ',
       'Gbreve': 'Ğ', 'gbreve': 'ğ', 'Idotaccent': 'İ', 'Idot': 'İ', 'dotlessi': 'ı', 'Scedilla': 'Ş', 'scedilla': 'ş', 'Ccedilla': 'Ç',
       'ccedilla': 'ç', 'Odieresis': 'Ö', 'odieresis': 'ö', 'Udieresis': 'Ü', 'udieresis': 'ü', 'Adieresis': 'Ä', 'adieresis': 'ä',
       'Aacute': 'Á', 'aacute': 'á', 'Agrave': 'À', 'agrave': 'à', 'Acircumflex': 'Â', 'acircumflex': 'â', 'Eacute': 'É', 'eacute': 'é',
       'Egrave': 'È', 'egrave': 'è', 'Ecircumflex': 'Ê', 'ecircumflex': 'ê', 'Iacute': 'Í', 'iacute': 'í', 'Icircumflex': 'Î',
       'icircumflex': 'î', 'Oacute': 'Ó', 'oacute': 'ó', 'Ocircumflex': 'Ô', 'ocircumflex': 'ô', 'Uacute': 'Ú', 'uacute': 'ú',
       'Ucircumflex': 'Û', 'ucircumflex': 'û', 'Ntilde': 'Ñ', 'ntilde': 'ñ', 'germandbls': 'ß', 'fi': 'fi', 'fl': 'fl'}


def glyph(n):
    if n in AGL: return AGL[n]
    if len(n) == 1: return n
    m = re.fullmatch(r'uni([0-9A-Fa-f]{4})+', n)
    if m: return ''.join(chr(int(n[i:i + 4], 16)) for i in range(3, len(n), 4))
    m = re.fullmatch(r'u([0-9A-Fa-f]{4,6})', n)
    if m: return chr(int(m.group(1), 16))
    return ''


class Ref(tuple): pass
class Name(str): pass
class Op(str): pass


def parse(b, i=0):
    """one PDF object from b at i: (value, next index). Names are Name, strings bytes, references Ref, content operators Op"""
    n = len(b)
    while i < n:
        if b[i] in WS: i += 1
        elif b[i] == 37:                                         # % comment
            while i < n and b[i] not in b'\r\n': i += 1
        else: break
    if i >= n: return None, n
    c = b[i]
    if b.startswith(b'<<', i):
        d, i = {}, i + 2
        while True:
            while i < n and b[i] in WS: i += 1
            if i >= n or b.startswith(b'>>', i): return d, i + 2
            k, i = parse(b, i)
            v, i = parse(b, i)
            if isinstance(k, Name): d[str(k)] = v
    if c == 91:                                                  # [
        a, i = [], i + 1
        while True:
            while i < n and b[i] in WS: i += 1
            if i >= n or b[i] == 93: return a, i + 1
            v, i = parse(b, i)
            if isinstance(v, Op) and v == 'R' and len(a) >= 2: a[-2:] = [Ref((a[-2], a[-1]))]
            else: a.append(v)
    if c == 47:                                                  # /name
        j = i + 1
        while j < n and b[j] not in WS and b[j] not in DELIM: j += 1
        return Name(re.sub(rb'#([0-9A-Fa-f]{2})', lambda m: bytes([int(m.group(1), 16)]), b[i + 1:j]).decode('latin-1')), j
    if c == 40:                                                  # (literal string)
        out, depth, j = bytearray(), 1, i + 1
        while j < n:
            ch = b[j]
            if ch == 92:
                j += 1
                if j >= n: break
                e = b[j]
                if e in b'01234567':
                    k = j
                    while k < j + 3 and k < n and b[k] in b'01234567': k += 1
                    out.append(int(b[j:k], 8) & 255); j = k; continue
                if e == 13 and j + 1 < n and b[j + 1] == 10: j += 2; continue
                if e in b'\r\n': j += 1; continue
                out.append({110: 10, 114: 13, 116: 9, 98: 8, 102: 12}.get(e, e))
            elif ch == 40: depth += 1; out.append(ch)
            elif ch == 41:
                depth -= 1
                if not depth: return bytes(out), j + 1
                out.append(ch)
            else: out.append(ch)
            j += 1
        return bytes(out), j
    if c == 60:                                                  # <hex string>
        j = b.find(b'>', i)
        if j < 0: j = n
        h = re.sub(rb'[^0-9A-Fa-f]', b'', b[i + 1:j])
        if len(h) % 2: h += b'0'
        return bytes.fromhex(h.decode()), j + 1
    j = i
    while j < n and b[j] not in WS and b[j] not in DELIM: j += 1
    if j == i: return None, i + 1                                # a stray delimiter
    t = b[i:j]
    if re.fullmatch(rb'[+-]?(\d+\.?\d*|\.\d+)', t):
        v = float(t)
        k = j                                                    # n g R
        m = re.match(rb'\s+(\d+)\s+R(?![^\s/\[\]<>()%])', b[j:j + 24])
        if m and v.is_integer() and v >= 0 and b'.' not in t: return Ref((int(v), int(m.group(1)))), j + m.end()
        return v, k
    s = t.decode('latin-1')
    return {'true': True, 'false': False, 'null': None}.get(s, Op(s)), j


def inflate(data, parms):
    try: out = zlib.decompress(data)
    except zlib.error:
        try: out = zlib.decompressobj().decompress(data)
        except zlib.error: return b''
    p = parms if isinstance(parms, dict) else {}
    pred = int(p.get('Predictor', 1) or 1)
    if pred < 10: return out
    cols = int(p.get('Columns', 1) or 1) * int(p.get('Colors', 1) or 1) * int(p.get('BitsPerComponent', 8) or 8) // 8
    bpp = max(1, int(p.get('Colors', 1) or 1) * int(p.get('BitsPerComponent', 8) or 8) // 8)
    rows, prev, i = bytearray(), bytearray(cols), 0
    while i + cols < len(out) + 1 and i < len(out):
        f, row = out[i], bytearray(out[i + 1:i + 1 + cols]); i += 1 + cols
        for x in range(len(row)):
            a = row[x - bpp] if x >= bpp else 0
            up = prev[x] if x < len(prev) else 0
            c = prev[x - bpp] if x >= bpp and x - bpp < len(prev) else 0
            if f == 1: row[x] = (row[x] + a) & 255
            elif f == 2: row[x] = (row[x] + up) & 255
            elif f == 3: row[x] = (row[x] + (a + up) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(up - c), abs(a - c), abs(a + up - 2 * c)
                row[x] = (row[x] + (a if pa <= pb and pa <= pc else up if pb <= pc else c)) & 255
        rows += row; prev = row
    return bytes(rows)


class Pdf:
    def __init__(self, data):
        self.d, self.obj, self.raw = data, {}, {}
        for m in re.finditer(rb'(?<![0-9])(\d+)\s+(\d+)\s+obj\b', data):
            self.raw[int(m.group(1))] = m.end()                  # the last definition wins (incremental updates)
        for num in list(self.raw):                               # object streams
            v = self.get(num)
            if isinstance(v, tuple) and isinstance(v[0], dict) and v[0].get('Type') == 'ObjStm':
                s, nobj, first = self.stream(v), int(v[0].get('N', 0)), int(v[0].get('First', 0))
                head = re.findall(rb'\d+', s[:first])
                for k in range(0, min(len(head), nobj * 2), 2):
                    o = int(head[k])
                    if o not in self.raw or o in self.obj: self.obj.setdefault(o, parse(s, first + int(head[k + 1]))[0])

    def get(self, num):
        if num in self.obj: return self.obj[num]
        i = self.raw.get(num)
        if i is None: return None
        v, j = parse(self.d, i)
        m = re.match(rb'\s*stream\r?\n', self.d[j:j + 16])
        if isinstance(v, dict) and m:
            s = j + m.end()
            ln = self.r(v.get('Length'))
            e = s + int(ln) if isinstance(ln, (int, float)) and self.d[s + int(ln):s + int(ln) + 12].lstrip().startswith(b'endstream') else self.d.find(b'endstream', s)
            v = (v, self.d[s:e if e >= 0 else len(self.d)])
        self.obj[num] = v
        return v

    def r(self, v):
        n = 0
        while isinstance(v, Ref) and n < 32: v = self.get(v[0]); n += 1
        return v

    def dic(self, v):
        v = self.r(v)
        return v[0] if isinstance(v, tuple) else v if isinstance(v, dict) else {}

    def stream(self, v):
        v = self.r(v)
        if not isinstance(v, tuple): return b''
        d, data = v
        f, p = self.r(d.get('Filter')), self.r(d.get('DecodeParms'))
        fs = f if isinstance(f, list) else [f] if f else []
        ps = p if isinstance(p, list) else [p] * len(fs)
        for k, fl in enumerate(fs):
            if fl in ('FlateDecode', 'Fl'): data = inflate(data, self.r(ps[k]) if k < len(ps) else None)
            elif fl in ('ASCIIHexDecode', 'AHx'): data = bytes.fromhex(re.sub(rb'[^0-9A-Fa-f]', b'', data.split(b'>')[0]).decode() + ('0' if len(re.sub(rb'[^0-9A-Fa-f]', b'', data.split(b'>')[0])) % 2 else ''))
            else: return b''                                     # images and other filters carry no text
        return data

    def pages(self):
        root = None
        for m in re.finditer(rb'/Root\s+(\d+)\s+\d+\s+R', self.d): root = int(m.group(1))
        out = []
        def walk(node, res, depth=0):
            d = self.dic(node)
            if depth > 40: return
            res = d.get('Resources', res)
            if d.get('Type') == 'Pages' or 'Kids' in d:
                for k in self.r(d.get('Kids')) or []: walk(k, res, depth + 1)
            else: out.append((d, res))
        if root is not None: walk(self.dic(Ref((root, 0))).get('Pages'), None)
        if not out:
            for num in sorted(self.raw):
                d = self.dic(Ref((num, 0)))
                if d.get('Type') == 'Page': out.append((d, d.get('Resources')))
        return out


WINANSI = {i: bytes([i]).decode('cp1252', 'replace') for i in range(256)}
MACROMAN = {i: bytes([i]).decode('mac_roman', 'replace') for i in range(256)}


class Font:
    def __init__(self, pdf, ref):
        d = pdf.dic(ref)
        self.two, self.map, self.cmap = False, dict(WINANSI), {}
        enc = pdf.r(d.get('Encoding'))
        if isinstance(enc, dict):
            if enc.get('BaseEncoding') == 'MacRomanEncoding': self.map = dict(MACROMAN)
            code = 0
            for x in pdf.r(enc.get('Differences')) or []:
                if isinstance(x, float): code = int(x)
                elif isinstance(x, Name): self.map[code] = glyph(str(x)) or self.map.get(code, ''); code += 1
        elif enc == 'MacRomanEncoding': self.map = dict(MACROMAN)
        elif isinstance(enc, str) and enc.startswith('Identity'): self.two = True
        if d.get('Subtype') == 'Type0': self.two = True
        tu = d.get('ToUnicode')
        if tu is not None: self.tounicode(pdf.stream(tu))

    def tounicode(self, s):
        hx = lambda h: int(h, 16)
        uni = lambda h: bytes.fromhex(h.decode() if len(h) % 4 == 0 else h.decode().zfill(4)).decode('utf-16-be', 'replace')
        sp = re.search(rb'begincodespacerange\s*<([0-9A-Fa-f]+)>', s)
        if sp: self.two = len(sp.group(1)) > 2
        for blk in re.findall(rb'beginbfchar(.*?)endbfchar', s, re.S):
            for a, b in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>', blk): self.cmap[hx(a)] = uni(b)
        for blk in re.findall(rb'beginbfrange(.*?)endbfrange', s, re.S):
            for a, b, c in re.findall(rb'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])', blk):
                lo, hi = hx(a), hx(b)
                if c.startswith(b'['):
                    for k, h in enumerate(re.findall(rb'<([0-9A-Fa-f]*)>', c)):
                        if lo + k <= hi: self.cmap[lo + k] = uni(h)
                else:
                    base = c[1:-1]
                    v = int(base, 16)
                    for k in range(min(hi - lo + 1, 65536)):
                        self.cmap[lo + k] = uni(format(v + k, '0' + str(len(base)) + 'X').encode())

    def text(self, b):
        if self.two:
            codes = [b[k] << 8 | (b[k + 1] if k + 1 < len(b) else 0) for k in range(0, len(b), 2)]
            return ''.join(self.cmap.get(c, '') for c in codes)
        return ''.join(self.cmap.get(c) if c in self.cmap else self.map.get(c, '') for c in b)


def mul(m, n):
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return [a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F]


def runs(pdf, content, res, fonts, out, ctm0=(1, 0, 0, 1, 0, 0), depth=0):
    """the text runs (x, y, size, text) of one content stream; Form XObjects are followed"""
    rd = pdf.dic(res)
    fd, xo = pdf.dic(rd.get('Font')), pdf.dic(rd.get('XObject'))
    ctm, stack, ops = list(ctm0), [], []
    tm = tlm = [1, 0, 0, 1, 0, 0]
    font, size, lead = None, 10.0, 0.0
    i, n = 0, len(content)

    def show(s):
        nonlocal tm
        if not isinstance(s, bytes) or font is None: return
        t = font.text(s)
        if not t: return
        m = mul(tm, ctm)
        sc = (m[2] ** 2 + m[3] ** 2) ** 0.5 or 1.0
        out.append((m[4], m[5], abs(size) * sc, t, m[0], m[1]))  # the baseline's direction too: a page may be turned (cm, landscape)
        w = len(t) * size * 0.5                                  # widths are not read: an estimate keeps the next run after this one
        tm = [tm[0], tm[1], tm[2], tm[3], tm[4] + w * tm[0], tm[5] + w * tm[1]]

    def font_of(nm):
        key = (id(fd), nm)
        if key not in fonts: fonts[key] = Font(pdf, fd.get(nm)) if fd.get(nm) is not None else None
        return fonts[key]

    while i < n:
        v, i = parse(content, i)
        if v is None and i >= n: break
        if not isinstance(v, Op): ops.append(v); continue
        o, a = str(v), ops; ops = []
        try:
            if o == 'BI':                                         # inline image: skip to EI
                j = content.find(b'EI', i)
                i = j + 2 if j >= 0 else n
            elif o == 'q': stack.append(list(ctm))
            elif o == 'Q': ctm = stack.pop() if stack else ctm
            elif o == 'cm' and len(a) >= 6: ctm = mul([float(x) for x in a[-6:]], ctm)
            elif o == 'BT': tm = tlm = [1, 0, 0, 1, 0, 0]
            elif o == 'Tf' and len(a) >= 2: font, size = font_of(str(a[-2])), float(a[-1])
            elif o == 'TL' and a: lead = float(a[-1])
            elif o in ('Td', 'TD') and len(a) >= 2:
                tx, ty = float(a[-2]), float(a[-1])
                if o == 'TD': lead = -ty
                tlm = [tlm[0], tlm[1], tlm[2], tlm[3], tx * tlm[0] + ty * tlm[2] + tlm[4], tx * tlm[1] + ty * tlm[3] + tlm[5]]; tm = list(tlm)
            elif o == 'Tm' and len(a) >= 6: tlm = [float(x) for x in a[-6:]]; tm = list(tlm)
            elif o == 'T*':
                tlm = [tlm[0], tlm[1], tlm[2], tlm[3], -lead * tlm[2] + tlm[4], -lead * tlm[3] + tlm[5]]; tm = list(tlm)
            elif o == 'Tj' and a: show(a[-1])
            elif o in ("'", '"') and a:
                tlm = [tlm[0], tlm[1], tlm[2], tlm[3], -lead * tlm[2] + tlm[4], -lead * tlm[3] + tlm[5]]; tm = list(tlm); show(a[-1])
            elif o == 'TJ' and a and isinstance(a[-1], list):
                for x in a[-1]:
                    if isinstance(x, bytes): show(x)
                    elif isinstance(x, float):
                        if x < -180 and out: out[-1] = out[-1][:3] + (out[-1][3] + ' ',) + out[-1][4:]
                        tm = [tm[0], tm[1], tm[2], tm[3], tm[4] - x / 1000 * size * tm[0], tm[5] - x / 1000 * size * tm[1]]
            elif o == 'Do' and a and depth < 8:
                x = pdf.r(xo.get(str(a[-1])))
                if isinstance(x, tuple) and x[0].get('Subtype') == 'Form':
                    fm = pdf.r(x[0].get('Matrix')) or [1, 0, 0, 1, 0, 0]
                    runs(pdf, pdf.stream(x), x[0].get('Resources', res), fonts, out, mul([float(k) for k in fm], ctm), depth + 1)
        except (ValueError, TypeError, IndexError, ZeroDivisionError): pass
    return out


def lines(rs):
    """the runs set into lines (top to bottom, left to right along the page's main text direction); a wide gap is two spaces"""
    dx = sum(r[4] * len(r[3]) for r in rs); dy = sum(r[5] * len(r[3]) for r in rs)
    n = (dx * dx + dy * dy) ** 0.5 or 1.0
    dx, dy = (dx / n, dy / n) if n > 1e-9 else (1.0, 0.0)
    rs = [(x * dx + y * dy, -x * dy + y * dx, sz, t) for x, y, sz, t, *_ in rs]
    rows = []
    for x, y, sz, t in sorted(rs, key=lambda r: (-r[1], r[0])):
        if rows and abs(rows[-1][0] - y) <= max(2.0, 0.45 * min(sz, rows[-1][1])): rows[-1][2].append((x, sz, t))
        else: rows.append([y, sz, [(x, sz, t)]])
    out = []
    for _, _, items in rows:
        s, end = '', None
        for x, sz, t in sorted(items, key=lambda r: r[0]):
            if end is not None:
                gap = x - end
                s += '  ' if gap > sz * 1.2 else ' ' if gap > sz * 0.15 and not s.endswith(' ') and not t.startswith(' ') else ''
            s += t
            end = x + len(t) * sz * 0.5
        s = re.sub(r'[ \t]{3,}', '  ', s).rstrip()
        if s.strip(): out.append(s)
    return out


def metin(data, en_cok=12000):
    """the PDF's text: '--- Sayfa N ---' and its lines; (text, page count). A PDF with no text (a scan) says so"""
    pdf = Pdf(data)
    fonts, parca, sayfa = {}, [], pdf.pages()
    for k, (d, res) in enumerate(sayfa, 1):
        c = pdf.r(d.get('Contents'))
        cs = c if isinstance(c, list) else [d.get('Contents')]
        content = b'\n'.join(pdf.stream(x) for x in cs if x is not None)
        parca.append(f'--- Sayfa {k} ---')
        ls = lines(runs(pdf, content, res, fonts, []))
        parca += ls or ['(bu sayfada metin yok: görsel ya da taranmış sayfa olabilir)']
    t = '\n'.join(parca)
    if len(t) > en_cok: t = t[:en_cok].rsplit('\n', 1)[0] + f'\n… (metin {len(t)} karakter; ilk {en_cok} karakteri verildi)'
    return t, len(sayfa)


def cizgiler(pdf, content, depth=0):
    """the stroked and filled lines of one content stream (rectangles and m / l paths), each a list of points in page space"""
    out, ctm, st, ops, path, cur, i = [], [1, 0, 0, 1, 0, 0], [], [], [], [], 0
    P = lambda x, y: (x * ctm[0] + y * ctm[2] + ctm[4], x * ctm[1] + y * ctm[3] + ctm[5])
    while i < len(content):
        v, i = parse(content, i)
        if v is None and i >= len(content): break
        if not isinstance(v, Op): ops.append(v); continue
        o, a = str(v), ops; ops = []
        try:
            if o == 'q': st.append(list(ctm))
            elif o == 'Q': ctm = st.pop() if st else ctm
            elif o == 'cm' and len(a) >= 6: ctm = mul([float(x) for x in a[-6:]], ctm)
            elif o == 'm' and len(a) >= 2:
                if len(cur) > 1: path.append(cur)
                cur = [P(float(a[-2]), float(a[-1]))]
            elif o == 'l' and len(a) >= 2 and cur: cur.append(P(float(a[-2]), float(a[-1])))
            elif o == 'h' and len(cur) > 1: cur.append(cur[0])
            elif o == 're' and len(a) >= 4:
                x, y, w, h = [float(t) for t in a[-4:]]
                path.append([P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h), P(x, y)])
            elif o in ('S', 's', 'f', 'F', 'f*', 'B', 'B*', 'b', 'b*'):
                if len(cur) > 1: path.append(cur)
                out += path; path, cur = [], []
            elif o == 'n': path, cur = [], []
            elif o == 'BI':
                j = content.find(b'EI', i); i = j + 2 if j >= 0 else len(content)
        except (ValueError, TypeError, IndexError): pass
    return out


def svg(data, sayfa=1, isaret=()):
    """one page of the PDF drawn as SVG from its own text and lines, in the text's direction (a turned page reads upright): the
    test's evidence picture of a printout (the server has no PDF renderer). isaret: texts whose lines get a red box.
    Returns (svg, page count, the marks found, (width, height) of the page as read)"""
    pdf = Pdf(data)
    S = pdf.pages()
    if not 1 <= sayfa <= len(S): raise ValueError(f'PDF {len(S)} sayfa; {sayfa}. sayfa yok')
    d, res = S[sayfa - 1]
    c = pdf.r(d.get('Contents'))
    cs = c if isinstance(c, list) else [d.get('Contents')]
    content = b'\n'.join(pdf.stream(x) for x in cs if x is not None)
    rs = runs(pdf, content, res, {}, [])
    dx = sum(r[4] * len(r[3]) for r in rs); dy = sum(r[5] * len(r[3]) for r in rs)
    n = (dx * dx + dy * dy) ** 0.5
    dx, dy = (dx / n, dy / n) if n > 1e-9 else (1.0, 0.0)
    T = lambda x, y: (x * dx + y * dy, -(-x * dy + y * dx))
    L = [[T(*p) for p in q] for q in cizgiler(pdf, content)]
    X = [(*T(r[0], r[1]), r[2], r[3]) for r in rs]
    mb = [float(v) for v in (pdf.r(d.get('MediaBox')) or [0, 0, 595, 842])[:4]]
    kose = [T(mb[0], mb[1]), T(mb[2], mb[1]), T(mb[2], mb[3]), T(mb[0], mb[3])]
    x0, y0 = min(p[0] for p in kose), min(p[1] for p in kose)
    w, h = max(p[0] for p in kose) - x0, max(p[1] for p in kose) - y0
    e = lambda s: s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}" width="100%" height="100%" '
           f'preserveAspectRatio="xMidYMin meet" style="background:#fff"><rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#fff"/>']
    for q in L:
        out.append('<polyline points="' + ' '.join(f'{a:.1f},{b:.1f}' for a, b in q) + '" fill="none" stroke="#444" stroke-width="0.6"/>')
    for x, y, sz, t in X:
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="Helvetica,Arial,sans-serif" font-size="{sz:.1f}" fill="#000">{e(t)}</text>')
    bulunan = []
    for m in [s for s in isaret if s and s.strip()]:
        hit = [(x, y, sz, t) for x, y, sz, t in X if m.strip().casefold() in t.casefold()]
        if not hit: continue
        bulunan.append(m)
        for x, y, sz, t in hit:                                      # the whole line the mark is on: every run on its baseline
            row = [r for r in X if abs(r[1] - y) <= max(2.0, 0.45 * sz)]
            a = min(r[0] for r in row) - 3; b = max(r[0] + len(r[3]) * r[2] * 0.52 for r in row) + 3
            top = min(r[1] - r[2] for r in row) - 3; bot = max(r[1] for r in row) + 4
            out.append(f'<rect x="{a:.1f}" y="{top:.1f}" width="{b - a:.1f}" height="{bot - top:.1f}" fill="none" stroke="#e11d2e" stroke-width="2" rx="2"/>')
    out.append('</svg>')
    return '\n'.join(out), len(S), bulunan, (w, h)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    t, n = metin(open(sys.argv[1], 'rb').read())
    print(f'{n} sayfa'); print(t)
