"""Proof that a code change did not change the output: record every command's output with one checkout, then compare two records.

  python -I tests/golden.py record <out dir> [<codemap dir>]   runs build --full, the query commands and map into <out dir>
  python -I tests/golden.py compare <old out dir> <new out dir>

<codemap dir> is the folder holding codemap.py (default: this checkout). To compare old and new code, record with a checkout of the old
commit (git worktree add <dir> <commit>) and with the new one, against the same repos. Each record builds its own graph database in
<out dir> and runs with PYTHONHASHSEED=0, so set ordering is the same every time; the map's build time is left out of the comparison.
"""
import difflib, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CMDS = [
    ['build', '--full'], ['stats'], ['find', 'Diabet'], ['find', 'T_STOK_KART', '--kind', 'table'],
    ['up', 'GETIR_DIABET_RAPOR_BILGILERI'], ['down', 'NurseController.Assessments', '--tables'], ['down', 'NurseController.Assessments', '--cm-only'],
    ['callers', 'PKG_EHR_BASE_HEMSIRE.GETIR_DIABET_RAPOR_BILGILERI'], ['callees', 'NurseController.Assessments'],
    ['table', 'ADMISSION_REQUEST', '--writes'], ['table', 'ADMISSION_REQUEST', '--reads'], ['rel', 'ADMISSION_REQUEST'],
    ['path', 'NurseController.Assessments', 'GETIR_DIABET_RAPOR_BILGILERI'],
    ['screen', '--list'], ['screen', 'Doktor', '--grep', 'Epikriz'], ['screen', 'Doktor'],
    ['nav', '--list'], ['nav', 'Doktor', '--depth', '3', '--service', 'Ortopedi'], ['nav', 'Doktor', '--cond', '--depth', '3'],
    ['nav', 'MM', '--cond', '--depth', '4'], ['table', 'STK_DEPO.T_STOK_KART', '--writes'],
    ['down', 'DepoPlus.Web:TransferController.CreateTransfer', '--tables'],
    ['screen', 'DepoPlus.Web/Views/StockCard/Partials/_StockCardManagement.cshtml'],
    ['up', 'PREPARE_101', '--all'], ['table', 'ENABIZ.E_NABIZ_DIAGNOSIS_103', '--writes'],
    ['up', 'CMAdmin.WebApi:NurseController.GetAllNurseDiagnosis'],
    ['nav', 'E-Nabız', '--cond', '--depth', '3'], ['nav', 'CM Admin', '--cond', '--depth', '3'], ['nav', 'Hemşire', '--depth', '2'],
    ['screen', 'Hemşire', '--grep', 'Hemşire'],
]


def record(out, code=HERE):
    out, code = os.path.abspath(out), os.path.abspath(code)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    env = dict(os.environ, PYTHONHASHSEED='0', PYTHONIOENCODING='utf-8', CODEMAP_DB=os.path.join(out, 'codemap.db'))
    noise = [(re.compile(r'\d+\.\d+s'), 'Ns'), (re.compile(r'built: [\d\- :]+'), 'built: T'), (re.compile(re.escape(out)), 'OUT'),
             (re.compile(re.escape(code)), 'CODE'), (re.compile(r'(?m)^db: .*?   built'), 'db: X   built'),
             (re.compile(r'paths relative to: .*'), 'paths relative to: X')]
    for i, c in enumerate(CMDS + [['map', '--out', os.path.join(out, 'map.html')]]):
        # no -I here: it would ignore PYTHONHASHSEED
        p = subprocess.run([sys.executable, os.path.join(code, 'codemap.py')] + c, cwd=out, env=env, capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        t = f'exit {p.returncode}\n{p.stdout}\n--- stderr\n{p.stderr}'
        for r, s in noise: t = r.sub(s, t)
        name = f'{i:02d}_' + re.sub(r'[^\w.-]+', '_', ' '.join(c[:4]))[:60] + '.txt'
        open(os.path.join(out, name), 'w', encoding='utf-8').write(t)
        print(f'{p.returncode} {name}')


def compare(a, b):
    same, diff = 0, 0
    for f in sorted(os.listdir(a)):
        if not (f.endswith('.txt') or f == 'map.html'): continue
        if not os.path.exists(os.path.join(b, f)): print('missing:', f); diff += 1; continue
        ta, tb = (open(os.path.join(d, f), encoding='utf-8').read() for d in (a, b))
        if f == 'map.html': ta, tb = (re.sub(r'"built":"[^"]*"', '', t) for t in (ta, tb))
        if ta == tb: same += 1; continue
        diff += 1
        if f == 'map.html':
            i = next((i for i, (x, y) in enumerate(zip(ta, tb)) if x != y), min(len(ta), len(tb)))
            print(f'map.html differs at {i}:\n  old: {ta[max(0, i - 100):i + 100]!r}\n  new: {tb[max(0, i - 100):i + 100]!r}')
        else:
            print(''.join(list(difflib.unified_diff(ta.splitlines(True), tb.splitlines(True), f'old/{f}', f'new/{f}', n=0))[:20]))
    print(f'same {same}, different {diff}')
    return diff


if __name__ == '__main__':
    if sys.argv[1:2] == ['record']: record(*sys.argv[2:4])
    elif sys.argv[1:2] == ['compare']: sys.exit(1 if compare(*sys.argv[2:4]) else 0)
    else: print(__doc__)
