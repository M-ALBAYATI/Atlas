"""JS check before `map`: python -I codemap.py check

Every script file the page includes (the /*@web:...js*/ marks of web/shell.html) must pass `node --check`; then the page's script blocks are
put together as `map` does (without the data) and checked again, because a name declared in two files only fails there. One syntax error
leaves the whole page blank, so this runs after every JS change; the server's end-of-day Claude runs it after writing the data files.
Exit code: 0 clean, 1 an error was found, 2 node is not installed.
"""
import os, re, shutil, subprocess, sys, tempfile

from core.config import SHELL_HTML, page_file

MARK = re.compile(r'/\*@web:([\w./-]+)\*/')


def node_check(node, path):
    """'' when the file parses, else node's message: where, the source line (cut: a data line can be megabytes) and the error"""
    r = subprocess.run([node, '--check', path], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode == 0: return ''
    return '\n'.join(l[:200] for l in (r.stderr or r.stdout).strip().splitlines() if l.strip() and not l.lstrip().startswith('at '))[:1200]


def page_scripts(tpl):
    """the <script> blocks of the page as `map` writes it: every mark replaced by its file, the data left as null"""
    html = MARK.sub(lambda m: open(page_file(m.group(1)), encoding='utf-8').read(), tpl)
    return [m.group(1) for m in re.finditer(r'<script(?:\s[^>]*)?>(.*?)</script>', html, re.S) if m.group(1).strip()]


def main(argv):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'): s.reconfigure(encoding='utf-8', errors='replace')
    node = shutil.which('node')
    if not node: print('check: node bulunamadı, JS kontrolü yapılamadı', file=sys.stderr); return 2
    tpl = open(SHELL_HTML, encoding='utf-8').read()
    files, bad = [p for p in MARK.findall(tpl) if p.endswith('.js')], []
    for rel in files:
        p = page_file(rel)
        if not os.path.exists(p): bad.append(f'{rel}: dosya yok'); continue
        e = node_check(node, p)
        if e: bad.append(f'{rel}:\n{e}')
    if not bad:        # every file parses on its own: now together, as they sit in the page
        with tempfile.TemporaryDirectory() as d:
            for i, s in enumerate(page_scripts(tpl), 1):
                p = os.path.join(d, f'sayfa-betik-{i}.js')
                with open(p, 'w', encoding='utf-8') as f: f.write(s)
                e = node_check(node, p)
                if e: bad.append(f'sayfadaki {i}. betik bloğu (dosyalar birleşince):\n{e}')
    if bad:
        print('\n\n'.join(bad), file=sys.stderr)
        print(f'check: {len(bad)} hata; sayfa bu haliyle boş açılır', file=sys.stderr)
        return 1
    print(f'check: {len(files)} JS dosyası ve sayfa betikleri temiz')
    return 0
