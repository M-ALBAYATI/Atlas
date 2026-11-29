"""Unit tests of the rules that must not break silently: python -I tests/test_rules.py

  mask         secrets and personal data in Jira text are kept out of the page (core/tools/jira.py)
  risk merge   a patient-safety score of 10 is never written (core/tools/jira_risk.py, risk.md)
  zorluk merge a scored item that has not changed is not scored again; only 1 2 3 5 8 13 are accepted (core/tools/jira_difficulty.py, zorluk.md)
  publish day  a commit before 06:00 counts for the day before (core/tools/pub_days.py)
  release      only a deployed release counts; its day is Turkish time, before 06:00 the day before (core/tools/pub_releases.py)
  item map     a commit's changed lines are tied to the right file, state and definition (core/tools/jira_map.py)
  test result  an item test's result is computed, never "Geçti" beside a finding in what the item changed; every field Claude wrote is brought
               to the record's type; a write not said to be undone is told; the prompt keeps no section tag (server/atlas_is.py, is-test.md)
  live view    a job's live progress keeps only the kind of a tool call (no address, element text, query or patient number); a screenshot is
               showable only once the job's result names it; phases only go forward (server/atlas_is.py Akis)
  test PDF     a test's PDF is made when asked for, from the run folder that holds that record's report (server/atlas_is.py kosu_bul)
  item refresh an item already in the file keeps its hand-written map; only its Jira fields (status, people) change (core/tools/jira.py)

The tests use made-up texts and items: nothing is read from Jira or a database and no data file is written (load / save are replaced).
Python standard library only.
"""
import contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))     # -I leaves the checkout off sys.path

from core.tools import jira, jira_difficulty as jd, jira_map as jm, jira_risk as jr, pub_days, pub_releases


def run_merge(fn, scores, *a):
    """fn(path of a JSON file holding scores, *a) with its printed summary swallowed; returns what it printed"""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'puan.json')
        with open(p, 'w', encoding='utf-8') as f: json.dump(scores, f, ensure_ascii=False)
        out = io.StringIO()
        with contextlib.redirect_stdout(out): fn(p, *a)
        return out.getvalue()


class Mask(unittest.TestCase):
    def gone(self, text, secret):
        m = jira.mask(text)
        self.assertNotIn(secret, m, m)
        self.assertIn('*', m)

    def test_password_and_token(self):
        self.gone('Test kullanıcısı password: Deneme1234 ile girilir', 'Deneme1234')
        self.gone('parola=Gizli9876;', 'Gizli9876')
        self.gone('"api_key": "abcd1234efgh"', 'abcd1234efgh')
        self.gone('şifre Deneme1234 ile giriş yapılır', 'Deneme1234')
        self.gone('Authorization: Bearer abcDEF123456ghiJKL789', 'abcDEF123456ghiJKL789')
        self.gone('Authorization: Basic dXNlcjpwYXJvbGExMjM0', 'dXNlcjpwYXJvbGExMjM0')

    def test_user_and_password_pair(self):
        self.gone('kullanıcı/şifre: testuser / Deneme1234', 'Deneme1234')

    def test_tckn(self):
        self.gone('TC 12796267451 olan kayıt', '12796267451')                      # passes the TC kimlik no checksum
        self.assertIn('13218611939', jira.mask('sipariş 13218611939 numaralı'))    # 11 digits that fail it: not a TC, kept

    def test_patient_name_and_number(self):
        self.gone('Hasta Adı: Deneme Hasta\nikinci satır', 'Deneme Hasta')
        self.gone('<hastaAdSoyad>Deneme Hasta</hastaAdSoyad>', 'Deneme Hasta')
        self.gone('hasta no: 1234567 için', '1234567')
        self.gone('protokol no 7654321', '7654321')
        self.gone('1234567 nolu hasta açılmıyor', '1234567')

    def test_plain_text_is_kept(self):
        s = 'Epikriz ekranında Kaydet düğmesi 3 saniyede yanıt veriyor, DEMO-2479 ile aynı.'
        self.assertEqual(jira.mask(s), s)


class RiskMerge(unittest.TestCase):
    def merge(self, scores):
        saved = {}
        items = [{'k': 'DEMO-8941'}, {'k': 'DEMO-2426'}, {'k': 'DEMO-8824'}]
        with mock.patch.object(jr, 'load', return_value=({}, {}, {})), mock.patch.object(jr, 'screens', return_value=[]), \
             mock.patch.object(jr, 'links', return_value={}), mock.patch.object(jd, 'items', return_value=items), \
             mock.patch.object(jd, 'hsh', side_effect=lambda x: 'h-' + x['k']), \
             mock.patch.object(jr, 'save', side_effect=lambda J, S, L: saved.update(J=dict(J), S=dict(S))):
            out = run_merge(jr.merge, scores)
        return saved, out

    def test_ten_is_never_written(self):
        saved, out = self.merge({'DEMO-8941': ['H', 'gerekçe', ['kontrol'], 10], 'DEMO-2426': ['K', 'gerekçe', [], 7]})
        self.assertNotIn('DEMO-8941', saved['J'])
        self.assertEqual(saved['J']['DEMO-2426'], ['K', 'gerekçe', [], 'h-DEMO-2426', 7])
        self.assertIn('DEMO-8941', out)                                              # the summary names the refused item

    def test_nine_is_the_highest(self):
        saved, _ = self.merge({'DEMO-8941': ['H', 'gerekçe', [], 9]})
        self.assertEqual(saved['J']['DEMO-8941'][-1], 9)

    def test_unknown_level_and_unknown_item_are_skipped(self):
        saved, _ = self.merge({'DEMO-8941': ['X', 'gerekçe'], 'DEMO-9052': ['K', 'gerekçe'], 'DEMO-8824': ['-']})
        self.assertEqual(saved['J'], {'DEMO-8824': ['-', '', [], 'h-DEMO-8824']})


class DifficultyMerge(unittest.TestCase):
    def merge(self, stored, scores, force=False):
        saved = {}
        items = [{'k': 'DEMO-8941'}, {'k': 'DEMO-2426'}, {'k': 'DEMO-8824'}]
        with mock.patch.object(jd, 'load', return_value=dict(stored)), mock.patch.object(jd, 'items', return_value=items), \
             mock.patch.object(jd, 'hsh', side_effect=lambda x: 'h-' + x['k']), mock.patch.object(jd, 'save', side_effect=lambda z: saved.update(z)):
            out = run_merge(jd.merge, scores, force)
        return saved, out

    def test_scored_unchanged_item_is_kept(self):
        saved, out = self.merge({'DEMO-8941': [5, 'ilk gerekçe', 'h-DEMO-8941']}, {'DEMO-8941': [8, 'ikinci gerekçe'], 'DEMO-2426': [3, 'yeni']})
        self.assertEqual(saved['DEMO-8941'], [5, 'ilk gerekçe', 'h-DEMO-8941'])
        self.assertEqual(saved['DEMO-2426'], [3, 'yeni', 'h-DEMO-2426'])
        self.assertIn('DEMO-8941', out)

    def test_force_writes_over(self):
        saved, _ = self.merge({'DEMO-8941': [5, 'ilk gerekçe', 'h-DEMO-8941']}, {'DEMO-8941': [8, 'ikinci gerekçe']}, True)
        self.assertEqual(saved['DEMO-8941'], [8, 'ikinci gerekçe', 'h-DEMO-8941'])

    def test_changed_item_is_scored_again(self):
        saved, _ = self.merge({'DEMO-8941': [5, 'ilk gerekçe', 'eski-hash']}, {'DEMO-8941': [8, 'ikinci gerekçe']})
        self.assertEqual(saved['DEMO-8941'], [8, 'ikinci gerekçe', 'h-DEMO-8941'])

    def test_only_fibonacci_scores(self):
        saved, _ = self.merge({}, {'DEMO-8941': [4, 'ara değer'], 'DEMO-2426': [13, 'en yüksek'], 'DEMO-8824': [21, 'ölçek dışı'], 'DEMO-9052': [3, 'kapsamda yok']})
        self.assertEqual(saved, {'DEMO-2426': [13, 'en yüksek', 'h-DEMO-2426']})


class PublishDay(unittest.TestCase):
    def test_before_six_is_the_day_before(self):
        self.assertEqual(pub_days.day6('2026-11-04 05'), '2026-11-03')
        self.assertEqual(pub_days.day6('2026-11-04 00'), '2026-11-03')
        self.assertEqual(pub_days.day6('2026-11-01 03'), '2026-10-31')            # over a month end

    def test_six_and_later_is_the_same_day(self):
        self.assertEqual(pub_days.day6('2026-11-04 06'), '2026-11-04')
        self.assertEqual(pub_days.day6('2026-11-04 23'), '2026-11-04')
        self.assertEqual(pub_days.day6('2026-11-04'), '2026-11-04')               # no hour given
        self.assertEqual(pub_days.day6('2026-11-04 05:59'), '2026-11-03')         # with minutes
        self.assertEqual(pub_days.day6('2026-11-04 06:00'), '2026-11-04')


class ReleaseDay(unittest.TestCase):
    @staticmethod
    def rel(name, *stages, by='Ad Soyad'):       # stages: (stage status, deployment status, queued at (UTC))
        return {'name': name, 'id': 9, 'createdBy': {'displayName': 'Başka Biri'}, 'environments': [
            {'status': s, 'deploySteps': [{'status': d, 'queuedOn': q, 'requestedFor': {'displayName': by}}] if q else []} for s, d, q in stages]}

    def test_only_a_deployed_release_counts(self):
        V = [self.rel('Release-152', ('notStarted', '', '')), self.rel('Release-601', ('canceled', 'canceled', '2026-10-13T08:17:00Z')),
             self.rel('Release-9', ('partiallySucceeded', 'partiallySucceeded', '2026-11-04T07:10:00Z'))]
        self.assertEqual(pub_releases.rows(V), [['9', '2026-11-04', 'Ad Soyad']])

    def test_day_is_turkish_time_and_before_six_is_the_day_before(self):
        r = lambda q: pub_releases.rows([self.rel('Release-1', ('succeeded', 'succeeded', q))])[0][1]
        self.assertEqual(r('2026-11-11T20:07:41.77Z'), '2026-11-11')              # 23:07 in Turkey
        self.assertEqual(r('2026-11-11T21:30:00Z'), '2026-11-11')                 # 00:30 the next day in Turkey: still the 11th's work
        self.assertEqual(r('2026-11-08T01:09:00Z'), '2026-11-07')                 # 04:09 in Turkey
        self.assertEqual(r('2026-11-08T03:00:00Z'), '2026-11-08')                 # 06:00 in Turkey

    def test_first_deployed_stage_gives_the_day_and_the_person(self):
        V = [self.rel('Release-153', ('succeeded', 'succeeded', '2026-11-12T09:00:00Z'), ('succeeded', 'succeeded', '2026-11-11T20:07:00Z'), ('rejected', 'failed', '2026-11-10T10:00:00Z'))]
        self.assertEqual(pub_releases.rows(V), [['153', '2026-11-11', 'Ad Soyad']])

    def test_a_read_release_replaces_itself_and_keeps_the_others(self):
        L = pub_releases.merge({('', '148'): ['148', '2026-10-19', 'A'], ('', '149'): ['149', '2026-11-01', 'A']}, [['149', '2026-11-02', 'B']], '')
        self.assertEqual(L, {('', '148'): ['148', '2026-10-19', 'A'], ('', '149'): ['149', '2026-11-02', 'B']})
        self.assertEqual(pub_releases.merge({}, [['185', '2026-11-09', 'B']], 'Frontend'), {('Frontend', '185'): ['185', '2026-11-09', 'B', 'Frontend']})
        self.assertEqual(pub_releases.merge({}, [['153', '2026-11-11', 'A', '23:07']], ''), {('', '153'): ['153', '2026-11-11', 'A', '', '23:07']})

    def test_a_release_names_the_commit_it_was_built_from(self):
        r = self.rel('Release-201', ('succeeded', 'succeeded', '2026-11-05T10:00:00Z'))
        r['artifacts'] = [{'definitionReference': {'branch': {'name': 'refs/heads/warehousepublish05112026'}, 'sourceVersion': {'id': '5406a117e5aa'}}}]
        self.assertEqual(pub_releases.deployed([r]), [['201', '2026-11-05', 'Ad Soyad', '5406a117e5aa', 'warehousepublish05112026', '13:00']])
        self.assertEqual(pub_releases.deployed([self.rel('Release-7', ('succeeded', 'succeeded', '2026-11-08T01:09:30Z'))])[0][3:], ['', '', '04:09'])     # the hour as it was: the night after the 7th

    def test_a_release_brings_the_items_and_screens_of_its_own_commits(self):
        log = ('@@DEMO-5189 - Sevk teslim alma düzeltmesi\n\nikinci paragraf, demo-13054 de var\n\nsrc/app/a/list.component.html\nsrc/app/a/a.module.ts\nApi/Service.cs\n'
               '@@Refactor\n\nsrc/app/b/b.component.ts\n')
        hold = lambda f: [f, 'üst ekran'] if f.endswith('list.component.html') or f.endswith('b.component.ts') else None
        self.assertEqual(pub_releases.parse_log(log, 'Repo', hold),
                         {'k': ['DEMO-5189', 'DEMO-8717'], 'f': {k: {'Repo/src/app/a/list.component.html': ['Repo/src/app/a/list.component.html', 'üst ekran']} for k in ('DEMO-5189', 'DEMO-8717')}, 'm': ['Refactor']})
        self.assertEqual(pub_releases.parse_log(log, 'Repo', None), {'k': ['DEMO-5189', 'DEMO-8717'], 'm': ['Refactor']})      # a service: items, and the title of the commit that names none
        self.assertEqual(pub_releases.parse_log('', 'Repo', hold), {'k': []})                                   # nothing new in it

    def test_a_pipeline_found_by_its_name_is_labelled_from_the_name(self):
        f = lambda n: pub_releases.label_of(n, 'INV - PROD - ')
        self.assertEqual(f('INV - PROD - DepoPlus - CD'), 'DepoPlus')
        self.assertEqual(f('INV - PROD - Demo.MM.Service.Core - CD'), 'Core')
        self.assertEqual(f('INV - PROD - Demo.MM.Service.Warehouse- CD'), 'Warehouse')
        self.assertEqual(f('INV - PROD - Demo.MM.Service.Report- CD -'), 'Report')


class ItemMap(unittest.TestCase):
    SHOW = ('\x01aaa\n\ndiff --git a/Web/Views/A/List.cshtml b/Web/Views/A/List.cshtml\nindex 1..2 100644\n--- a/Web/Views/A/List.cshtml\n'
            '+++ b/Web/Views/A/List.cshtml\n@@ -10 +10,2 @@ <div>\n-x\n+y\n+z\n@@ -40,3 +41,0 @@\n-a\n-b\n-c\n'
            'diff --git a/DB/KLINIK.T_YENI.TBL b/DB/KLINIK.T_YENI.TBL\nnew file mode 100644\n--- /dev/null\n+++ b/DB/KLINIK.T_YENI.TBL\n@@ -0,0 +1,3 @@\n+a\n+b\n+c\n'
            'diff --git a/Old.cs b/Old.cs\ndeleted file mode 100644\n--- a/Old.cs\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-a\n-b\n'
            '\x01bbb\n')

    def test_files_states_and_line_ranges(self):
        r = jm.parse_show(self.SHOW)
        self.assertEqual(r['aaa'], [['M', 'Web/Views/A/List.cshtml', [(10, 11), (41, 41)]], ['A', 'DB/KLINIK.T_YENI.TBL', [(1, 3)]], ['D', 'Old.cs', [(0, 0)]]])
        self.assertEqual(r['bbb'], [])                                            # a commit with no file of interest

    def test_changed_line_belongs_to_the_definition_it_sits_in(self):
        defs = [(10, 'web', 'AController', 'Index'), (30, 'web', 'AController', 'Save'), (60, 'web', 'AController', 'Delete')]
        self.assertEqual(jm.changed(defs, [(35, 36)], False), [['web', 'AController', 'Save']])
        self.assertEqual(jm.changed(defs, [(29, 30)], False), [['web', 'AController', 'Index'], ['web', 'AController', 'Save']])   # spans two
        self.assertEqual(jm.changed(defs, [(5, 6)], False), [])                   # above the first definition (usings, fields)
        self.assertEqual(len(jm.changed(defs, [], True)), 3)                      # a new file: all of it


class TestResult(unittest.TestCase):
    """server/atlas_is.py duzelt: the item test's result is computed and every field Claude wrote is brought to the record's type"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is
        cls.A = atlas_is

    def run_(self, b, imgs=('t01_a', 't02_b'), cut=None):
        with tempfile.TemporaryDirectory() as g:
            for n in imgs: open(os.path.join(g, n + '.png'), 'wb').close()
            return self.A.duzelt(b, g, cut)

    def ok(self, **m): return dict({'madde': 'Alan görünür', 'durum': 'gecti', 'gorseller': ['t01_a']}, **m)

    def test_pass_needs_a_screenshot(self):
        self.assertEqual(self.run_({'maddeler': [self.ok()]})['sonuc'], 'GECTI')
        b = self.run_({'maddeler': [self.ok(gorseller=['t09_yok'])]})
        self.assertEqual((b['sonuc'], b['maddeler'][0]['durum'], b['maddeler'][0]['neden']), ('KISMI', 'kismi', 'kanit_yok'))

    def test_finding_in_the_item_keeps_the_result_from_passing(self):
        f = {'onem': 'onemli', 'baslik': 'Görüntüleme kipinde seçim silinebiliyor', 'gorulen': 'Temizle çalışıyor'}
        b = self.run_({'maddeler': [self.ok()], 'bulgular': [f]})               # scope not said: counts as the item's own
        self.assertEqual(b['sonuc'], 'KISMI'); self.assertIn('Kısmi', b['sonuc_notu'])
        self.assertEqual(b['maddeler'][0]['durum'], 'gecti')                    # the expectation itself is not touched
        for g in (dict(f, kapsam='disi'), dict(f, onem='dusuk'), dict(f, kapsam='dışı')):
            b = self.run_({'maddeler': [self.ok()], 'bulgular': [g]})
            self.assertEqual(b['sonuc'], 'GECTI', g); self.assertNotIn('sonuc_notu', b)
        b = self.run_({'maddeler': [self.ok(), self.ok(durum='kaldi')], 'bulgular': [f]})
        self.assertEqual(b['sonuc'], 'KALDI'); self.assertNotIn('sonuc_notu', b)   # a failed expectation stays what it is

    def test_fields_are_brought_to_the_records_types(self):
        b = self.run_({'rol': ['doktor', 'hemsire'], 'ozet': {'a': 'Bir', 'b': 'iki'}, 'istek': 'tek satır',
                       'maddeler': [self.ok(ekran=['Tıbbi Kart'], gorseller='t01_a', kanit={'x': 'görüldü'}), 'metin', {'durum': 'gecti'}],
                       'ekranlar': {'ad': 'Tıbbi Kart', 'not': ['açıldı']}, 'komsular': None, 'gorseller': 'yok',
                       'bulgular': [{'onem': 'Yüksek', 'baslik': 'B1', 'adimlar': ['1. aç', '2. bas']}, 'yalnız metin', {'onem': 'kritik'}, 7],
                       'analisteNotlar': [{'not': 'bakılmalı'}, '', None], 'veri': 'Kayıt eklendi, geri alındı'})
        self.assertEqual((b['rol'], b['ozet'], b['istek']), ('doktor; hemsire', 'Bir · iki', ['tek satır']))
        self.assertEqual(len(b['maddeler']), 1)
        m = b['maddeler'][0]
        self.assertEqual((m['ekran'], m['gorseller'], m['kanit'], m['durum']), ('Tıbbi Kart', ['t01_a'], 'görüldü', 'gecti'))
        self.assertEqual(b['ekranlar'], [{'ad': 'Tıbbi Kart', 'not': 'açıldı', 'durum': 'edilemedi'}])
        self.assertEqual([(f['onem'], f['kapsam'], f['baslik'], f['adimlar']) for f in b['bulgular']],
                         [('onemli', 'madde', 'B1', '1. aç; 2. bas'), ('onemli', 'madde', 'yalnız metin', ''), ('onemli', 'madde', '7', '')])
        self.assertEqual(b['analisteNotlar'], ['3 bulgunun kanıt görseli yok; bulgu ekranda yeniden görülmelidir.', 'bakılmalı'])
        self.assertEqual(b['veri'], ['Kayıt eklendi, geri alındı'])
        text = lambda v: isinstance(v, str)                                     # what codemap_api.run_shape asks of each field
        self.assertTrue(all(text(f[a]) for f in b['bulgular'] for a in ('onem', 'baslik', 'adimlar', 'beklenen', 'gorulen')))
        self.assertTrue(all(text(x) for x in b['istek'] + b['analisteNotlar'] + b['veri'] + [b['rol'], b['ozet']]))
        self.assertNotIn('{', json.dumps([b['ozet'], b['analisteNotlar'], m['kanit']], ensure_ascii=False))   # no repr of an object in a report

    def test_a_finding_keeps_its_screenshots_and_an_expectation_its_record(self):
        f = {'onem': 'dusuk', 'baslik': 'Seçici kırpılıyor', 'gorseller': ['g/t02_b.png', 't09_yok', 't02_b']}
        b = self.run_({'maddeler': [self.ok(kayit=['Depo B', 'belge 0000012345'])], 'bulgular': [f, dict(f, gorseller='t01_a')]})
        self.assertEqual([x['gorseller'] for x in b['bulgular']], [['t02_b'], ['t01_a']])       # only the ones on disk, each once
        self.assertEqual(b['maddeler'][0]['kayit'], 'Depo B; belge 0000012345')
        self.assertFalse(b['analisteNotlar'])
        with tempfile.TemporaryDirectory() as run:
            os.makedirs(os.path.join(run, 'g')); open(os.path.join(run, 'g', 't02_b.png'), 'wb').close(); open(os.path.join(run, 'g', 't01_a.png'), 'wb').close()
            h = open(self.A.rapor('DEMO-8941', b, run, 1), encoding='utf-8').read()
        self.assertIn('Kayıt: Depo B; belge 0000012345', h)
        self.assertIn('<figure><img src="g/t02_b.png"><figcaption>Seçici kırpılıyor</figcaption></figure>', h)

    def test_the_pdf_body_leaves_out_the_working_notes(self):
        """23.11.2026 user's decision: the test PDF goes under the Jira item; UAT writes, notes to the analyst and the rules' check stay out"""
        b = self.run_({'maddeler': [self.ok()], 'veri': ['Ekleme: tanım kaydedildi'], 'analisteNotlar': ['Teyit edilmeli']})
        b['eksik'] = ['Bitirilmeden bırakıldı']
        with tempfile.TemporaryDirectory() as run:
            os.makedirs(os.path.join(run, 'g'))
            h = open(self.A.rapor('DEMO-8941', b, run, 1), encoding='utf-8').read()
        for w in ("UAT'a yapılan yazmalar", 'Analiste notlar', 'Eksik test', 'tanım kaydedildi', 'Teyit edilmeli', 'Bitirilmeden'):
            self.assertNotIn(w, h)

    def test_a_downloaded_pdf_is_read_without_poppler(self):
        """24.11.2026: the server has no poppler, Read cannot open a PDF; pdf_oku reads a turned (landscape) page with Turkish letters"""
        import zlib, pdf_metin, gorsel_mcp
        icerik = (b"0 1 -1 0 595 0 cm BT 1 0 0 1 100 500 Tm /F1 16 Tf (Transfer Haz\375rl\375k Listesi)Tj ET "
                  b"BT 1 0 0 1 100 400 Tm /F1 10 Tf (50000001)Tj ET BT 1 0 0 1 300 400 Tm /F1 10 Tf (\335\376lem)Tj ET")
        z = zlib.compress(icerik)
        nes = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d/Filter/FlateDecode>>stream\n" % len(z) + z + b"\nendstream",
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding<</BaseEncoding/WinAnsiEncoding/Differences[221/Idotaccent 253/dotlessi 254/scedilla]>>>>"]
        pdf = b"%PDF-1.4\n" + b"".join(b"%d 0 obj\n" % (k + 1) + o + b"\nendobj\n" for k, o in enumerate(nes)) + b"trailer<</Root 1 0 R>>\n%%EOF"
        t, n = pdf_metin.metin(pdf)
        self.assertEqual(n, 1)
        self.assertEqual(t.splitlines()[1:], ['Transfer Hazırlık Listesi', '50000001  İşlem'])
        with tempfile.TemporaryDirectory() as d:
            tar, out = os.path.join(d, 'depo'), os.path.join(d, 'kosu', 'g')
            os.makedirs(tar); os.makedirs(out)
            v = object.__new__(gorsel_mcp.Vekil); v.dizin, v.out, v.t0 = tar, out, 0
            with self.assertRaises(RuntimeError): v.cagir('pdf_oku', {})
            open(os.path.join(tar, 'Liste-24-11-2026.pdf'), 'wb').write(pdf)
            r = v.cagir('pdf_oku', {'dosya': 'Liste-24-11-2026.pdf'})
            self.assertIn('Transfer Hazırlık Listesi', r)
            self.assertTrue(os.path.isfile(os.path.join(d, 'kosu', 'pdf', 'Liste-24-11-2026.pdf')))   # the run keeps what was read
            self.assertIn('Transfer Hazırlık', v.cagir('pdf_oku', {}))                                  # no name: the newest
        sv, n, bul, (w, h) = pdf_metin.svg(pdf, 1, ['50000001', 'yok-boyle-bir-metin'])                   # 26.11.2026: the PDF's picture
        self.assertEqual((n, bul, w > h), (1, ['50000001'], True)); self.assertIn('stroke="#e11d2e"', sv); self.assertIn('İşlem', sv)
        with self.assertRaises(ValueError): pdf_metin.svg(pdf, 2, ['x'])
        m = {'madde': 'PDF başlığı doğru', 'durum': 'gecti', 'kanit': 'PDF başlığı Transfer Hazırlık Listesi', 'gorseller': ['t01_ekran']}
        with tempfile.TemporaryDirectory() as g:
            open(os.path.join(g, 't01_ekran.png'), 'w').close()
            self.assertTrue(any('PDF' in e and 'pdf_gorsel' in e for e in self.A.denetle({'maddeler': [m]}, g=g)))
            open(os.path.join(g, 'pdf_liste.png'), 'w').close()
            self.assertFalse(any('pdf_gorsel' in e for e in self.A.denetle({'maddeler': [dict(m, gorseller=['t01_ekran', 'pdf_liste'])]}, g=g)))

    def test_an_account_limit_says_why_the_job_was_not_done(self):
        """24.11.2026 user's decision: a run the Claude account's limit stopped says so, with when it opens in Turkey's time (DEMO-4168)"""
        import codemap_server as S
        out = '{"api_error_status":429,"api_error":"usage_limit_reached","result":"You have hit your weekly limit · resets 12am (UTC)"}'
        w = S.sinir_metni(out, False)
        for p in ('Sunucunun Claude hesabı', 'haftalık', 'iş yapılamadı', "03:00'te açılır", 'kendi Claude girişinizle'):
            self.assertIn(p, w)
        self.assertIn('Kişinin kendi Claude hesabı', S.sinir_metni('You hit your session limit', True))

    def test_a_long_comment_is_cut_at_a_sentence_end(self):
        t = 'Filtrelerin kaydedilmesi test edilmiştir. Sorun gözükmemektedir. (Başka kullanıcıda varsayılan değer geldi.) ' * 4
        k = self.A.yorum_kes(t.strip(), 200)
        self.assertTrue(k.endswith('.') or k.endswith('.)')); self.assertEqual(k.count('('), k.count(')'))
        self.assertEqual(self.A.yorum_kes('a b c (d e f g h i j', 10), 'a b c.')

    def test_a_write_left_as_it_is_gives_no_warning(self):
        """22.11.2026 user's decision: UAT data is dummy, a test's writes need not be undone; no "not undone" note, no undo rule"""
        v = ['Tanım eklendi (ATLAS TEST)', 'Stok hareketi eklendi', 'Kayıt güncellendi; geri alınamadı: düğme yok']
        b = self.run_({'maddeler': [self.ok()], 'veri': v})
        self.assertEqual(b['veri'], v)
        self.assertFalse([n for n in b['analisteNotlar'] if 'geri al' in n])
        H = os.path.dirname(self.A.__file__)
        for f in ('is-test.md', 'test-kurallar.md', 'is-dok.md'):
            t = open(os.path.join(H, f), encoding='utf-8').read()
            for w in ('eski değerine döndür', 'geri alınıp alınmadığı', '`geri` ile geri al', 'geri alma adımını atlama'):
                self.assertNotIn(w, t, f'{f}: {w}')

    def test_no_data_and_not_tried_are_missing(self):
        """24.11.2026: DEMO-4168 left "kesit" with "test verisi yok"; 28.11.2026: the test has no time limit, so a half-tried or untried
        expectation with no real block is always missing (DEMO-1856 was cut at 15 minutes with three of them)"""
        m = {'madde': 'Teslim almadan sonra öneri kesiti aşmaz', 'durum': 'kismi', 'neden': 'veri_yok', 'neden_aciklama': 'Stok artırılamadı',
             'kanit': 'Stok artırılamadı.', 'gorseller': []}
        eks = self.A.denetle({'maddeler': [m]})
        self.assertTrue(any('test verisi yok' in e and 'teslim alma' in e for e in eks), eks)
        t = open(os.path.join(os.path.dirname(self.A.__file__), 'is-test.md'), encoding='utf-8').read()
        for w in ('en çok 5 dakika', 'olmuyorsa bırak', '{{DK}}', 'Süren ', 'kalan süre'): self.assertNotIn(w, t)
        self.assertIn('süre sınırı yoktur', t)
        self.assertNotIn('Kalan süren', self.A.eksik_metni(['x'], '/yok'))
        self.assertGreaterEqual(self.A.EKSIK_TUR, 2)
        m2 = dict(m, durum='edilemedi', neden='sure_doldu', neden_aciklama='Denenmedi')                       # the template's reason left in
        self.assertTrue(any('Bitirilmeden bırakıldı' in e for e in self.A.denetle({'maddeler': [m2]})))
        m3 = dict(m, neden='denenmedi', neden_aciklama='Dakika listesi denenmedi')
        self.assertTrue(any('Bitirilmeden bırakıldı' in e for e in self.A.denetle({'maddeler': [m3]})))
        with tempfile.TemporaryDirectory() as g:
            b = self.A.duzelt({'maddeler': [dict(m3, gorseller=[])]}, g)
            self.assertEqual(b['maddeler'][0]['neden_etiket'], 'Kalan kısmı denenmedi')

    def test_every_tab_of_a_form_is_in_the_result(self):
        hz = {'ekranlar': [{'ad': 'Bronkoskopi Hasta Değerlendirme Formu',
                            'sekmeler': ['1.Bronkoskopi İşlemi Öncesi Hasta Hazırlığı', '2.Son Kontrol (Time Out)', '3.Çıkış Kontrol (Sign Out)']}]}
        m1 = {'madde': 'Kitleme sonrası kullanıcı adı yazar', 'durum': 'kaldi', 'kanit': 'Teslim Ettim ile kitlendi.', 'gorseller': []}
        m2 = {'madde': 'Time Out saat seçimi 1 dk', 'durum': 'gecti', 'kanit': 'Son Kontrol (Time Out) sekmesinde 18:07 seçildi.', 'gorseller': []}
        eks = ' '.join(self.A.denetle({'maddeler': [m1, m2]}, hz))
        self.assertIn('1.Bronkoskopi İşlemi Öncesi Hasta Hazırlığı', eks)
        self.assertIn('3.Çıkış Kontrol (Sign Out)', eks)
        self.assertNotIn('2.Son Kontrol', eks)
        self.assertIn('ilgili plan adımının kanıtına', ' '.join(self.A.denetle({'maddeler': [m1, m2]}, hz, {'adimlar': [{}, {}]})))
        m1 = dict(m1, madde='1.Bronkoskopi İşlemi Öncesi Hasta Hazırlığı: kitleme sonrası kullanıcı adı yazar')
        m3 = {'madde': '3. sekme doldurulur ve kaydedilir', 'durum': 'gecti', 'kanit': 'Sign Out sekmesi kaydedildi.', 'gorseller': []}
        self.assertFalse(any('sekmeleri' in e for e in self.A.denetle({'maddeler': [m1, m2, m3]}, hz)))
        m4 = dict(m1, durum='edilemedi', neden='ortamda_yok', neden_aciklama='Değişiklik görünmüyor')
        self.assertFalse(any('sekmeleri' in e for e in self.A.denetle({'maddeler': [m4]}, hz)))

    def test_every_tab_of_a_saved_form_has_its_own_counted_and_queried_expectation(self):
        hz = {'ekranlar': [{'ad': 'Bronkoskopi Hasta Değerlendirme Formu',
                            'sekmeler': ['1.Bronkoskopi İşlemi Öncesi Hasta Hazırlığı', '2.Son Kontrol (Time Out)', '3.Çıkış Kontrol (Sign Out)']}]}
        veri = ['Ekleme: Hasta 1 Bronkoskopi formu kaydı']
        # DEMO-1856, 28.11.2026: tab 1 only in an evidence text, tab 2 only as the request's time picker, two dictionary queries as "proof"
        m1 = {'madde': 'Teslim Eden kitlenince kişi adı yazar', 'durum': 'kaldi', 'kanit': '1.Bronkoskopi İşlemi Öncesi sekmesinde kitlendi.', 'gorseller': []}
        m2 = {'madde': 'Son Kontrol (Time Out) saat seçimi 1 dk', 'durum': 'gecti', 'kanit': '10:07 seçildi, kaydedildi.', 'gorseller': []}
        m3 = {'madde': '3.Çıkış Kontrol (Sign Out) sekmesi', 'durum': 'gecti', 'kanit': 'Altı soru cevaplandı, kaydedildi.', 'gorseller': []}
        with tempfile.TemporaryDirectory() as d:
            meta = [{'t': 1, 'ne': 'Sign Out kaydı tablo araması', 'sql': "SELECT COUNT(*) FROM all_tab_columns WHERE column_name='X'"},
                    {'t': 2, 'ne': 'Form tablosu var mı', 'sql': "SELECT owner FROM all_objects WHERE object_name='SM_PATIENT_FORMS'"}]
            with open(os.path.join(d, 'vt.jsonl'), 'w', encoding='utf-8') as f: f.write('\n'.join(json.dumps(o) for o in meta))
            eks = self.A.denetle({'maddeler': [m1, m2, m3], 'veri': veri}, hz, vtk=d)
            j = ' '.join(eks)
            self.assertIn('geri okunmadı', j)                     # dictionary queries prove no save
            self.assertIn('kanıt sayılmaz', j)
            self.assertTrue(any('sekmeleri sonuçta yok' in e and '1.Bronkoskopi' in e for e in eks))   # tab 1's name was only in an evidence
            self.assertTrue(any('kaç sorunun' in e and '2.Son Kontrol' in e and '3.Çıkış' not in e for e in eks))
            m1 = dict(m1, madde='1.Bronkoskopi İşlemi Öncesi Hasta Hazırlığı: bütün sorular', kanit='Sekmedeki 17 sorunun 17\'si cevaplandı.')
            m2 = dict(m2, kanit='7 sorunun 7\'si cevaplandı, 10:07 seçildi, kaydedildi.')
            rec = meta + [{'t': 3, 'ne': '1.Bronkoskopi İşlemi Öncesi cevapları', 'sql': 'SELECT KEYNO, DEGER FROM KLINIK.PATIENT_MEDICAL_DETAIL WHERE SIRANO = 954'},
                          {'t': 4, 'ne': '2.Son Kontrol (Time Out) cevapları', 'sql': 'SELECT COUNT(*) FROM KLINIK.PATIENT_MEDICAL_DETAIL WHERE SIRANO = 954'}]
            with open(os.path.join(d, 'vt.jsonl'), 'w', encoding='utf-8') as f: f.write('\n'.join(json.dumps(o) for o in rec))
            eks = self.A.denetle({'maddeler': [m1, m2, m3], 'veri': veri}, hz, vtk=d)
            self.assertEqual([e for e in eks if e.startswith('Şu sekmelerin') or 'sekmeleri sonuçta' in e or 'geri okunmadı' in e], [e for e in eks if 'geri okunmadı' in e and '3.Çıkış' in e])
            self.assertEqual(len([e for e in eks if 'geri okunmadı' in e]), 1)
            self.assertEqual([o['ne'] for o in self.A.vt_kayit(d)], ['1.Bronkoskopi İşlemi Öncesi cevapları', '2.Son Kontrol (Time Out) cevapları'])

    def test_a_saved_record_is_also_updated_checked_and_deleted(self):
        # DEMO-1856, 28.11.2026: the form was filled and saved once; its update, side effects and Sil were never tried
        hz = {'ekranlar': [{'ad': 'Bronkoskopi Formu', 'dosya': 'Views/Nurse/BronchoscopyPatientForm.cshtml', 'kayit_dugmeleri': ['Kaydet', 'Güncelle', 'Sil']}]}
        veri = ['Ekleme: Hasta 1 Bronkoskopi formu kaydı']
        m = lambda t: {'madde': t, 'durum': 'gecti', 'kanit': 'Kaydedildi.', 'gorseller': []}
        M = [m('Time Out saat seçimi 1 dk adımlı')]
        eks = ' '.join(self.A.denetle({'maddeler': M, 'veri': veri}, hz))
        for w in ('"Güncelleme"', '"Bozulma kontrolü"', '"Silme"'): self.assertIn(w, eks)
        M += [m('Güncelleme: 2. sekmede iki cevap değiştirildi'), m('Bozulma kontrolü: öbür sekmeler yerinde'), m('5. Silme: kayıt silindi')]
        self.assertNotIn('beklentisi yok', ' '.join(self.A.denetle({'maddeler': M, 'veri': veri}, hz)))
        self.assertNotIn('beklentisi yok', ' '.join(self.A.denetle({'maddeler': M[:1]}, hz)))                     # nothing saved
        self.assertNotIn('beklentisi yok', ' '.join(self.A.denetle({'maddeler': M[:1], 'veri': veri}, hz, {'adimlar': [{}]})))   # the plan decides
        hz2 = {'ekranlar': [dict(hz['ekranlar'][0], kayit_dugmeleri=['Kaydet'])]}
        eks = ' '.join(self.A.denetle({'maddeler': M[:1], 'veri': veri}, hz2))
        self.assertIn('"Güncelleme"', eks); self.assertNotIn('"Silme"', eks)                                    # no Sil on the screen
        hzs = {'ekranlar': [dict(hz['ekranlar'][0], sekmeler=['1.Hazırlık', '2.Son Kontrol (Time Out)'])]}   # 20:37 run: only Time Out was updated
        Ms = [dict(x, madde=x['madde'].replace('2. sekmede', 'Time Out sekmesinde')) for x in M]
        eks = self.A.denetle({'maddeler': Ms + [m('1.Hazırlık: 5 soru'), m('2.Son Kontrol (Time Out): 7 soru')], 'veri': veri}, hzs)
        self.assertTrue(any(e.startswith('"Güncelleme" beklentisi şu sekmeleri anmıyor: 1.Hazırlık.') for e in eks), eks)
        self.assertTrue(any(e.startswith('"Bozulma kontrolü" beklentisi şu sekmeleri anmıyor: 1.Hazırlık, 2.Son Kontrol') for e in eks), eks)
        hz3 = {'ekranlar': [dict(hz['ekranlar'][0], kayit_dugmeleri=[])]}
        self.assertNotIn('beklentisi yok', ' '.join(self.A.denetle({'maddeler': M[:1], 'veri': ['Veri hazırlama: alerji girildi']}, hz3)))   # a view with no record button
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'vt.jsonl'), 'w', encoding='utf-8') as f:
                f.write(json.dumps({'t': 1, 'ne': 'Bronkoskopi kaydı', 'sql': 'SELECT KEYNO FROM KLINIK.PATIENT_MEDICAL_DETAIL WHERE SIRANO = 1'}))
            self.assertIn('Güncellemeden sonra', ' '.join(self.A.denetle({'maddeler': M, 'veri': veri}, hz, vtk=d)))
            with open(os.path.join(d, 'vt.jsonl'), 'a', encoding='utf-8') as f:
                f.write('\n' + json.dumps({'t': 2, 'ne': 'Güncelleme: 2. sekme cevapları', 'sql': 'SELECT KEYNO, DEGER FROM KLINIK.PATIENT_MEDICAL_DETAIL WHERE SIRANO = 1'}))
            self.assertNotIn('Güncellemeden sonra', ' '.join(self.A.denetle({'maddeler': M, 'veri': veri}, hz, vtk=d)))

    def test_record_buttons_come_from_the_view(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'V'))
            with open(os.path.join(d, 'V', 'F.cshtml'), 'w', encoding='utf-8') as f:
                f.write('<a id="btnCancel">Vazgeç</a><a id="btnDelete" onclick="Del()">Sil</a>\n<a id="btnSave" class="btn">\n Kaydet </a>'
                        '<button type="button">@Resources.UPDATE</button><input type="button" value="Yazdır">')
            c = sqlite3.connect(':memory:')
            c.execute('CREATE TABLE files(id INTEGER PRIMARY KEY, repo TEXT, path TEXT)')
            c.execute('CREATE TABLE res(k TEXT PRIMARY KEY, v TEXT)')
            c.execute('INSERT INTO files(repo, path) VALUES(?, ?)', (d, 'V/F.cshtml'))
            c.execute("INSERT INTO res VALUES('update', 'Güncelle')")
            self.assertEqual(self.A.kayit_dugmeleri(c, 'V/F.cshtml'), ['Kaydet', 'Güncelle', 'Sil'])
            self.assertEqual(self.A.kayit_dugmeleri(c, 'web/f.ts'), [])
            c.close()

    def test_question_keys_of_each_tab_come_from_its_panes(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'V'))
            with open(os.path.join(d, 'V', 'F.cshtml'), 'w', encoding='utf-8') as f:
                f.write('<div id="div1Container" class="tabContainer col-12">@Model.Questions[300065].Text <input name="300066_BB">'
                        '@Model.Questions[300065].Answers</div><div id="div2Container" class="tabContainer">@Model.Questions[300079].Text</div>')
            c = sqlite3.connect(':memory:')
            c.execute('CREATE TABLE files(id INTEGER PRIMARY KEY, repo TEXT, path TEXT)')
            c.execute('INSERT INTO files(repo, path) VALUES(?, ?)', (d, 'V/F.cshtml'))
            self.assertEqual(self.A.sekme_sorulari(c, 'V/F.cshtml', 2), [[300065, 300066], [300079]])
            self.assertEqual(self.A.sekme_sorulari(c, 'V/F.cshtml', 3), [])   # panes and tabs differ: no guess
            c.close()

    def test_tabs_of_a_screen_come_from_its_view(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'Web', 'Views', 'Nurse'))
            with open(os.path.join(d, 'Web', 'Views', 'Nurse', 'Form.cshtml'), 'w', encoding='utf-8') as f:
                f.write('<ul id="t" class="nav nav-tabs">\n<li class="active"><a href="#a">1.Hazırlık</a></li>\n<li><a href="#b">@Resources.TabIki</a></li>\n'
                        '<li><a href="#c">@item.Text</a></li>\n</ul>')
            c = sqlite3.connect(':memory:')
            c.execute('CREATE TABLE files(id INTEGER PRIMARY KEY, repo TEXT, path TEXT)')
            c.execute('CREATE TABLE res(k TEXT PRIMARY KEY, v TEXT)')
            c.execute('INSERT INTO files(repo, path) VALUES(?, ?)', (d, 'Web/Views/Nurse/Form.cshtml'))
            c.execute("INSERT INTO res VALUES('tabiki', '2.Son Kontrol (Time Out)')")
            self.assertEqual(self.A.sekmeler(c, 'Views/Nurse/Form.cshtml'), ['1.Hazırlık', '2.Son Kontrol (Time Out)'])
            self.assertEqual(self.A.sekmeler(c, 'Views/Nurse/Yok.cshtml'), [])
            self.assertEqual(self.A.sekmeler(c, 'web/form.js'), [])
            c.close()

    def test_result_file_with_a_fence_or_a_line_before_it(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'sonuc.json')
            for t, good in (('{"rol": "doktor"}', True), ('```json\n{"rol": "doktor"}\n```', True), ('Sonuç:\n{"rol": "doktor"}', True),
                            ('[1, 2]', False), ('yok', False), ('{"rol": ', False)):
                with open(p, 'w', encoding='utf-8') as f: f.write(t)
                if good: self.assertEqual(self.A.sonuc_oku(p), {'rol': 'doktor'}, t)
                else: self.assertRaises(ValueError, self.A.sonuc_oku, p)

    def test_prompt_keeps_no_section_tag(self):
        t = open(os.path.join(os.path.dirname(self.A.__file__), 'is-test.md'), encoding='utf-8').read()
        for p in ('cm', 'mm', 'ad'):
            for on in ({p, 'vt', 'vtyazyok', 'planyok'}, {p, 'vtyok', 'vtyazyok', 'plan', 'senaryo', 'resim'}, {p, 'vt', 'vtyaz', 'plan'}):
                out = self.A.bolum(t, on)
                self.assertNotRegex(out, r'<!--/?[a-z,]+-->', (p, on))
                self.assertEqual('jira_resimleri' in out, 'resim' in on)


class LiveProgress(unittest.TestCase):
    """server/atlas_is.py Akis: what the page's live view of a running job is given"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is, types
        cls.A, cls.ns = atlas_is, types.SimpleNamespace

    def akis(self, d, kind='test', plan=None):
        self.A.srv = self.ns(STATE=os.path.join(d, 'state'), log=lambda m: None)
        run = os.path.join(d, 'state', 'testler', 'DEMO-8941', '20261121-101500'); g = os.path.join(run, 'g'); os.makedirs(g)
        return self.A.Akis('DEMO-8941', kind, run, g, 0, plan), run, g

    def call(self, name, **a): return {'type': 'assistant', 'message': {'id': name + str(sorted(a.items())), 'content': [{'type': 'tool_use', 'name': name, 'input': a}]}}

    def test_an_event_is_only_the_kind_of_the_call(self):
        T = self.A.olay_turu
        self.assertEqual(T('mcp__tarayici_doktor__browser_navigate', {'url': 'https://x/ehr/medicalcard?patientId=10000001'}), ('git', 'doktor', ''))
        self.assertEqual(T('mcp__tarayici_hemsire__browser_click', {'element': 'Ayşe Aydın satırı', 'ref': 'e3'}), ('tikla', 'hemsire', ''))
        self.assertEqual(T('mcp__tarayici_doktor__hasta_sec', {'hasta': '12345678'}), ('hasta_oku', 'doktor', ''))
        self.assertEqual(T('mcp__tarayici_doktor__hasta_sec', {'hasta': 'test'}), ('hasta_test', 'doktor', ''))
        self.assertEqual(T('mcp__veritabani__sorgu', {'sql': 'select 1 from x where hasta = 1'}), ('sorgu', '', ''))
        self.assertEqual(T('mcp__tarayici_doktor__gorsel_al', {'ad': 't01_simge'}), ('gorsel', 'doktor', 't01_simge'))
        self.assertEqual(T('mcp__tarayici_doktor__gorsel_al', {'ad': 'Ayşe Aydın'}), ('gorsel', 'doktor', ''))      # not a screenshot name: dropped
        self.assertIsNone(T('Read', {'file_path': '/etc/passwd'})); self.assertIsNone(T('Grep', {'pattern': 'x'}))
        with tempfile.TemporaryDirectory() as d:
            ak, run, g = self.akis(d)
            ak.asama('istek')
            for e in (self.call('mcp__tarayici_doktor__browser_navigate', url='https://x/?patientId=10000001'), self.call('mcp__tarayici_doktor__browser_click', element='Ayşe Aydın'),
                      self.call('mcp__tarayici_doktor__browser_click', element='Kaydet', ref='e1'), self.call('mcp__veritabani__sorgu', sql='select 10000001')):
                ak.olay(e)
            ak.yaz(True)
            text = open(ak.f, encoding='utf-8').read()
        for s in ('10000001', 'Ayşe', 'Kaydet', 'select', 'https'): self.assertNotIn(s, text)
        self.assertEqual([o[1:] for o in ak.d['olaylar']], [['git', 'doktor', '', 1], ['tikla', 'doktor', '', 2], ['sorgu', '', '', 1]])   # the same kind in a row is counted
        self.assertEqual(ak.d['tur'], 4)

    def test_a_screenshot_is_showable_once_the_result_names_it(self):
        from time import time_ns
        with tempfile.TemporaryDirectory() as d:
            ak, run, g = self.akis(d, plan={'adimlar': [{'is': 'Kart açılır', 'beklenen': 'Simge görünür'}]})
            self.assertEqual([(a['madde'], a['durum'], a['kaynak']) for a in ak.d['adimlar']], [('Kart açılır → Simge görünür', 'bekliyor', 'plan')])
            ak.asama('istek')
            for n in ('t01_a.png', 't02_b.png', 'not.txt', '..png'): open(os.path.join(g, n), 'wb').close()
            ak.olay({'type': 'user'})
            self.assertEqual([(x['dosya'], x.get('ok')) for x in ak.d['gorseller']], [('t01_a.png', None), ('t02_b.png', None)])
            self.assertEqual(ak.d['asama'], 'istek')
            res = os.path.join(run, 'sonuc.json'); tick = [time_ns()]

            def write(text):
                with open(res, 'w', encoding='utf-8') as f: f.write(text)
                tick[0] += 10**9; os.utime(res, ns=(tick[0], tick[0]))                             # a later change time each write
            write(json.dumps({'maddeler': [{'madde': 'Simge görünür', 'durum': 'edilemedi', 'neden': 'sure_doldu'}, {'madde': 'İpucu yazar', 'durum': 'edilemedi', 'neden': 'sure_doldu'}]}))
            ak.olay({'type': 'user'})
            self.assertEqual(([a['durum'] for a in ak.d['adimlar']], ak.d['asama']), (['bekliyor', 'bekliyor'], 'adimlar'))
            write('{"maddeler": [')                                                             # half written: the last good state stays
            ak.olay({'type': 'user'})
            self.assertEqual([a['durum'] for a in ak.d['adimlar']], ['bekliyor', 'bekliyor'])
            write(json.dumps({'maddeler': [{'madde': 'Simge görünür', 'durum': 'gecti', 'gorseller': ['g/t01_a.png']}, {'madde': 'İpucu yazar', 'durum': 'edilemedi', 'neden': 'veri_yok'}]}))
            ak.olay({'type': 'user'})
            self.assertEqual([(x['dosya'], x.get('ok')) for x in ak.d['gorseller']], [('t01_a.png', 1), ('t02_b.png', None)])
            self.assertEqual([(a['durum'], a.get('neden'), 't' in a) for a in ak.d['adimlar']], [('gecti', None, True), ('edilemedi', 'Test verisi yok', True)])
            self.assertEqual(ak.d['asama'], 'kapanis')
            ak.asama('adimlar'); ak.asama('hazirlik')                                             # never back
            self.assertEqual(ak.d['asama'], 'kapanis')
            ak.asama('rapor'); ak.bitir('bitti', 'KISMI', self.A.duzelt(self.A.sonuc_oku(res), g))
            end = json.load(open(ak.f, encoding='utf-8'))
        self.assertEqual((end['son'], end['sonuc'], [n for n, _ in end['gecis']]), ('bitti', 'KISMI', ['istek', 'adimlar', 'kapanis', 'rapor']))
        self.assertEqual([x.get('ok') for x in end['gorseller']], [1, 1])                         # the report takes every t.. picture: all showable at the end


class ReadyComment(unittest.TestCase):
    """server/atlas_is.py jira_yorum, codemap_api.py wiki_text: the short comment Yazılımcıya geri gönder brings ready (yorum-dili.md)"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is, codemap_api
        cls.A, cls.C = atlas_is, codemap_api

    def draft(self, F, veri=(), p='cm', hasta='10000002', imgs=('t04_tani', 't05_ikon')):
        with tempfile.TemporaryDirectory() as g:
            for n in imgs: open(os.path.join(g, n + '.png'), 'wb').close()
            return self.A.jira_yorum({'bulgular': F, 'veri': list(veri)}, p, hasta, None, g)

    def test_one_finding_is_one_line_and_a_question(self):
        d = self.draft([{'kapsam': 'madde', 'yorum': 'Tanıyı ekleyip yazdırdım, çıktıda tanı gelmiyor', 'gorseller': ['t04_tani']}])
        self.assertEqual(d['metin'], 'UAT - test hastası 10000002\nTanıyı ekleyip yazdırdım, çıktıda tanı gelmiyor. Kontrol edebilir misin?\n[Görsel 1]')
        self.assertEqual(d['gorseller'], [{'n': 1, 'ad': 't04_tani', 'dosya': 't04_tani.png'}])

    def test_several_findings_are_bulleted_with_their_pictures(self):
        d = self.draft([{'kapsam': 'madde', 'yorum': '**Beklenen:** ikon gelmeli', 'gorseller': ['t05_ikon']},
                        {'kapsam': 'disi', 'yorum': 'Başka ekranda kayma var.'},
                        {'kapsam': 'madde', 'gorulen': 'Kaydet hata veriyor. Ayrıntı uzun.', 'gorseller': ['t09_yok']}], p='mm', hasta='')
        self.assertEqual(d['metin'], 'UAT\n• ikon gelmeli.\n[Görsel 1]\n• Kaydet hata veriyor.\nKontrol edebilir misin?')

    def test_no_draft_without_a_finding_in_the_item(self):
        self.assertIsNone(self.draft([]))
        self.assertIsNone(self.draft([{'kapsam': 'disi', 'yorum': 'Kayma var.'}]))

    def test_a_read_only_patient_and_sql_stay_out(self):
        d = self.draft([{'kapsam': 'madde', 'yorum': '41234567 hastasında ikon gelmiyor.'},
                        {'kapsam': 'madde', 'yorum': 'select * from t where a=1', 'baslik': 'Liste boş geliyor'}],
                       veri=['Salt okunur açılan hasta: 41234567; kayıt yapılmadı'])
        self.assertNotIn('41234567', d['metin'])
        self.assertNotIn('select', d['metin'].lower())
        self.assertIn('• Liste boş geliyor.', d['metin'])

    def test_wiki_text(self):
        w = self.C.wiki_text('UAT\n1. [Kaydet] *bas*\n[Görsel 1]\n[Görsel 2]\n- satır @ali veli', {'ali veli': ['a1', 'Ali Veli']}, {1: 'K-1.png', 3: 'K-3.png'})
        self.assertEqual(w, 'UAT\n1. \\[Kaydet\\] \\*bas\\*\n!K-1.png|thumbnail!\n\\- satır [~accountid:a1]\n!K-3.png|thumbnail!')


class NeighboursAndReplay(unittest.TestCase):
    """server/atlas_is.py komsu_tamamla (the neighbours' smoke test, own table) and tekrar_kareler (the replay's frames: showable only)"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is
        cls.A = atlas_is

    def test_every_given_neighbour_is_listed_once(self):
        b = {'komsular': [{'ad': 'takip tedavi', 'durum': 'gecti', 'not': '', 'gorsel': 't09_a'}],
             'ekranlar': [{'ad': 'Hasta Ara', 'durum': 'gecti', 'not': ''}, {'ad': 'takip tedavi (komşu ekran)', 'durum': 'gecti', 'not': ''}]}
        self.A.komsu_tamamla(b, {'komsular': [{'ad': 'Takip Tedavi', 'yol': 'Tıbbi Kart › Takip Tedavi'}, {'ad': 'Epikriz', 'yol': 'Raporlar › Epikriz'}]})
        self.assertEqual([(e['ad'], e['durum'], e['yol']) for e in b['komsular']],
                         [('takip tedavi', 'gecti', 'Tıbbi Kart › Takip Tedavi'), ('Epikriz', 'edilemedi', 'Raporlar › Epikriz')])
        self.assertEqual([e['ad'] for e in b['ekranlar']], ['Hasta Ara', 'takip tedavi (komşu ekran)', 'Epikriz (komşu ekran)'])

    def test_a_neighbours_screenshot_must_be_on_disk(self):
        with tempfile.TemporaryDirectory() as g:
            open(os.path.join(g, 't09_a.png'), 'wb').close()
            b = self.A.duzelt({'maddeler': [], 'komsular': [{'ad': 'X', 'durum': 'kismi', 'gorsel': 't09_a'}, {'ad': 'Y', 'durum': 'gecti', 'gorsel': 't10_yok'}]}, g)
        self.assertEqual([(e['durum'], e['gorsel']) for e in b['komsular']], [('kaldi', 't09_a'), ('gecti', '')])

    def test_replay_frames(self):
        with tempfile.TemporaryDirectory() as g:
            for n in ('t01_a', 't02_b', 't03_c', 't08_kendi'): open(os.path.join(g, n + '.png'), 'wb').close()
            b = {'maddeler': [{'madde': 'İkon görünür → mor ikon', 'durum': 'gecti', 'gorseller': ['t01_a', 't02_b']},
                              {'madde': 'Liste', 'durum': 'kaldi', 'gorseller': ['t01_a']}, {'madde': 'Yok', 'durum': 'gecti', 'gorseller': ['t09_yok']}],
                 'bulgular': [{'baslik': 'Liste boş', 'gorseller': ['t03_c']}]}
            K = self.A.tekrar_kareler(b, g)
        self.assertEqual([(os.path.basename(p), t) for p, t in K], [('t01_a.png', '1/2  İkon görünür · Geçti'), ('t03_c.png', '2/2  Hata: Liste boş')])


class PdfOnDemand(unittest.TestCase):
    """server/atlas_is.py kosu_bul: which run folder a finished test's PDF is printed from"""

    def test_the_run_is_found_by_its_record_and_needs_its_report(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is, types
        with tempfile.TemporaryDirectory() as d:
            atlas_is.srv = types.SimpleNamespace(TEST_RUNS=d, log=lambda m: None)
            def run(name, rid=None, report=True):
                p = os.path.join(d, 'DEMO-8941', name); os.makedirs(p)
                if rid: json.dump({'id': rid}, open(os.path.join(p, 'kayit.json'), 'w', encoding='utf-8'))
                if report: open(os.path.join(p, 'rapor.html'), 'w').close()
                return p
            run('20261120-090000')                                                             # a run from before: no record id kept
            a = run('20261121-090000', '20261121-090400-aaaa')
            b = run('20261121-100000', '20261121-100500-bbbb')
            run('20261121-110000', '20261121-110300-cccc', report=False)                       # its report is gone
            F = atlas_is.kosu_bul
            self.assertEqual(F('DEMO-8941', '20261121-090400-aaaa'), (a, '20261121-090400-aaaa'))
            self.assertEqual(F('DEMO-8941'), (b, '20261121-100500-bbbb'))                         # no id: the newest run that has its report
            self.assertEqual(F('DEMO-8941', '20261121-110300-cccc'), (None, None))
            self.assertEqual(F('DEMO-8941', '20261120-000000-dddd'), (None, None))
            self.assertEqual(F('DEMO-2426'), (None, None))


class EmptyFrameSnapshot(unittest.TestCase):
    """28.11.2026, DEMO-1856 on the server: the form's fancybox iframe came empty in the snapshot and the test gave up; gorsel_mcp takes it again"""

    def test_an_empty_iframe_is_snapshotted_again_then_told(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import gorsel_mcp as G
        bos, dolu = '- generic:\n  - iframe [ref=e40]\n', '- generic:\n  - iframe [ref=e40]\n    - button "Kaydet" [ref=f1e12]\n'
        class P:
            def __init__(s, L): s.L, s.n = L, 0
            def call(s, name, a): s.n += 1; return s.L.pop(0) if s.L else bos
        v = G.Vekil.__new__(G.Vekil); v.ilet, v.oge, v.video, v.adlar = [{'name': 'browser_snapshot'}], 'ref', None, []
        with mock.patch.object(G, 'IFRAME_BEKLE', 0):
            v.pw = P([bos, bos, dolu]); r = v._cagir('browser_snapshot', {})
            self.assertEqual((('f1e12' in r), v.pw.n), (True, 3))
            v.pw = P([bos] * 6); r = v._cagir('browser_snapshot', {})
            self.assertEqual(('iç çerçevenin' in r, v.pw.n), (True, 1 + G.IFRAME_DENE))
            v.pw = P(['- generic [ref=e1]\n']); v._cagir('browser_snapshot', {})
            self.assertEqual(v.pw.n, 1)                                            # no iframe: taken once


class FindingNotSure(unittest.TestCase):
    """28.11.2026 (user's wish): a finding the test is not sure belongs to the item is "belirsiz" (yellow, Kısmi); the analyst marks it as not the
    item's in Akış (POST test-bulgu) and the run's result is worked out again"""

    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is, codemap_api
        self.A, self.C = atlas_is, codemap_api

    def test_the_scope_and_the_result_of_the_test(self):
        self.assertEqual([self.A.kapsam_of(v) for v in ('Belirsiz', 'emin değil', 'dışı', 'madde', None)], ['belirsiz', 'belirsiz', 'disi', 'madde', 'madde'])
        with tempfile.TemporaryDirectory() as g:
            open(os.path.join(g, 't01_a.png'), 'w').close()
            m = {'madde': 'Kaydet', 'durum': 'gecti', 'kanit': 'Kaydedildi.', 'gorseller': ['t01_a']}
            b = self.A.duzelt({'maddeler': [m], 'bulgular': [{'baslik': 'Konsolda destroy hatası', 'kapsam': 'belirsiz', 'onem': 'dusuk'}]}, g)
            self.assertEqual((b['sonuc'], b['bulgular'][0]['kapsam']), ('KISMI', 'belirsiz'))
            self.assertIn('maddeyle ilgisi belirsiz', b['sonuc_notu'])
            b = self.A.duzelt({'maddeler': [dict(m)], 'bulgular': [{'baslik': 'Renk', 'kapsam': 'disi'}]}, g)
            self.assertEqual(b['sonuc'], 'GECTI')

    def test_the_analyst_marks_it_and_the_result_is_worked_out_again(self):
        C = self.C
        self.assertEqual(C.run_shape({'sonuc': 'KISMI', 'ortam': 'UAT', 'baslatan': 'Atlas', 'ozet': 'Özet', 'bulgular': [{'onem': 'dusuk', 'baslik': 'a', 'kapsam': 'belirsiz'}, {'onem': 'dusuk', 'baslik': 'b', 'kapsam': 'madde'}]})['findings'][0]['kapsam'], 'belirsiz')
        run = {'id': 'r1', 'result': 'KISMI', 'items': [['Kaydet', 'gecti', 'ok']],
               'findings': [{'onem': 'dusuk', 'baslik': 'Konsol', 'kapsam': 'belirsiz'}, {'onem': 'onemli', 'baslik': 'Renk', 'kapsam': 'disi'}]}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(C, 'TESTS_DIR', d), mock.patch.object(C, 'TESTS_JS', os.path.join(d, 'jira_tests.js')), \
                mock.patch.object(C, 'jira_auth', lambda a: a), mock.patch.object(C, 'jira_me', lambda a: {'ad': 'Analist Bir', 'id': a}), \
                mock.patch.object(C, 'atlas_testers', lambda a: {'ok'}), mock.patch.object(C, 'comment_writers', lambda a: set()), \
                mock.patch.object(C, 'rebuild_soon', lambda: None), mock.patch.object(C, 'log', lambda m: None), \
                mock.patch.object(C, 'HAFIZA_DIR', os.path.join(d, 'state', 'bulgu-hafiza')):
            run['screens'] = [['Bronkoskopi Formu', 'gecti', '']]
            C.write_json(C.rec_path('DEMO-8941'), {'key': 'DEMO-8941', 'app': 'cm', 'runs': [run]})
            j = C.finding_ok('DEMO-8941', {'run': 'r1', 'i': 0, 'ok': True}, 'ok')
            self.assertEqual((j['result'], j['findings'][0]['ok']['ad']), ('GECTI', 'Analist Bir'))
            # the memory (user's wish, 28.11.2026): the next test of the same screen is told this one is not the item's
            import types
            old = self.A.srv
            try:
                self.A.srv = types.SimpleNamespace(STATE=os.path.join(d, 'state'))
                self.assertEqual([x['baslik'] for x in self.A.ilgisiz_bulgular('cm', ['bronkoskopi formu'])], ['Konsol'])
                self.assertEqual(self.A.ilgisiz_bulgular('cm', ['Başka Ekran']), [])
                C.finding_ok('DEMO-8941', {'run': 'r1', 'i': 0, 'ok': False}, 'ok')
                self.assertEqual(self.A.ilgisiz_bulgular('cm', ['Bronkoskopi Formu']), [])   # Geri al takes it out
                C.finding_ok('DEMO-8941', {'run': 'r1', 'i': 0, 'ok': True}, 'ok')
            finally: self.A.srv = old
            rec = C.read_rec('DEMO-8941')['runs'][0]
            self.assertEqual(rec['result'], 'GECTI')                                          # kept: the page shows it after a reload
            self.assertIn('"ok":{"ad":"Analist Bir"', open(os.path.join(d, 'jira_tests.js'), encoding='utf-8').read())
            self.assertEqual(C.finding_ok('DEMO-8941', {'run': 'r1', 'i': 0, 'ok': False}, 'ok')['result'], 'KISMI')   # Geri al
            with self.assertRaises(C.Bad): C.finding_ok('DEMO-8941', {'run': 'r1', 'i': 1, 'ok': True}, 'ok')        # only a "belirsiz" one
            with self.assertRaises(C.Bad): C.finding_ok('DEMO-8941', {'run': 'r1', 'i': 0, 'ok': True}, 'baska')     # not an Atlas tester
            with self.assertRaises(C.Bad): C.finding_ok('DEMO-8941', {'run': 'yok', 'i': 0, 'ok': True}, 'ok')
        self.assertEqual(C.run_result({'items': [['a', 'gecti', '']], 'findings': [{'kapsam': 'belirsiz', 'ok': {'ad': 'x'}}, {'onem': 'onemli'}]}), 'KISMI')   # a finding in the item stays
        self.assertEqual(C.run_result({'items': [['a', 'kaldi', '']], 'findings': []}), 'KALDI')
        self.assertEqual(C.run_result({'items': [['a', 'gecti', '']], 'missing': ['x']}), 'KISMI')


class BindingRules(unittest.TestCase):
    """server/test-kurallar.md and atlas_is.denetle (22.11.2026): the rules go first in the prompt, what can be checked is checked"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import atlas_is, types
        cls.A = atlas_is
        atlas_is.srv = types.SimpleNamespace(HERE=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'), log=lambda m: None)

    def test_the_rules_file_is_short_and_leaves_no_tag(self):
        t, d = self.A.kurallar('test'), self.A.kurallar('dok')
        self.assertTrue(t.startswith('## Zorunlu kurallar') and d.startswith('## Zorunlu kurallar'))
        self.assertNotIn('<!--', t + d)
        import re
        n = re.findall(r'^(\d+)\. ', t, re.M)
        self.assertLessEqual(len(n), 20)
        self.assertIn('Ortak ayar', t); self.assertNotIn('Ortak ayar', d)              # a test-only rule stays out of the documentation's prompt
        self.assertIn('Kişi verisini', d)

    def test_a_run_like_demo_13128_is_found_missing(self):
        with tempfile.TemporaryDirectory() as g:
            for n in ('t01_a', 't02_b'): open(os.path.join(g, n + '.png'), 'w').close()
            b = {'maddeler': [
                {'madde': 'Ayar listede görünür', 'durum': 'gecti', 'kanit': 'görüldü', 'gorseller': ['t01_a']},
                {'madde': 'Anahtar kapalıyken görünmez', 'durum': 'edilemedi', 'kanit': 'Anahtarı kapatmak ortak UAT ayarını değiştirip diğer kullanıcıları etkileyeceği için denenmedi.',
                 'neden': 'kural_geregi', 'neden_aciklama': 'ortak ayardır'},
                {'madde': 'Güncelle ile satır güncellenir', 'durum': 'kismi', 'kanit': 'Düzenle açıldı; Güncelle denenmedi.', 'gorseller': ['t02_b'],
                 'neden': 'denenmedi', 'neden_aciklama': 'denenmedi'}],
                'bulgular': [], 'analisteNotlar': ["Seçimden sonra 'callback tanımlı değil' yazısı çıktı; teyit gerekebilir."],
                'komsular': []}
            E = self.A.denetle(b, {'komsular': [{'ad': 'Tanı Listesi'}]}, None, g)
            j = ' | '.join(E)
            self.assertIn('ortak ayar', j)
            self.assertIn('Bitirilmeden bırakıldı: 2, 3.', j)
            self.assertIn('Komşu ekran "Tanı Listesi"', j)
            self.assertIn('kural 10', j)
            self.assertNotIn('2. beklenti: görsel yok', j)                               # "edilemedi" needs no screenshot

    def test_other_patients_are_free_and_every_picture_is_looked_at(self):
        """22.11.2026 user's decisions: UAT patients are not real; no read-only mode, no crop, every picture read, no early give-up"""
        t = self.A.kurallar('test')
        self.assertNotIn('başka hastaya yazma için', t); self.assertIn('Read ile açıp', t)
        H = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server')
        for f in ('is-test.md', 'is-dok.md'):
            s = open(os.path.join(H, f), encoding='utf-8').read()
            for w in ('hasta_sec', 'salt okunur aç', 'satıra kırp', 'ona kırpılır', 'listeyi kırp', 'bölüme kırp', 'yalnız şüphe varsa', '3-6 dakika', 'üç farklı denemeden'):
                self.assertNotIn(w, s, f'{f}: {w}')
        with tempfile.TemporaryDirectory() as g:
            b = {'maddeler': [{'madde': 'Simge görünür', 'durum': 'edilemedi', 'kanit': 'Veri başka hastada vardı; başka hasta açılamaz.',
                               'neden': 'kural_geregi', 'neden_aciklama': 'başka hasta'}], 'bulgular': [], 'komsular': []}
            self.assertIn('"başka hasta" diye atlandı', ' '.join(self.A.denetle(b, None, None, g)))
        k = {'sonuc': 'KALDI', 'maddeler': [{'madde': 'X', 'durum': 'kaldi', 'kanit': '1234567 numaralı hastada görünmedi'}], 'veri': ['Açılan hasta: 1234567'], 'bulgular': []}
        self.assertNotIn('1234567', self.A.jira_yorum(k, 'cm', '999', lambda x: x, '/yok')['metin'])          # another patient's number stays starred
        k = {'sonuc': 'KISMI', 'maddeler': [{'madde': 'X', 'durum': 'gecti', 'kanit': 'görüldü'}], 'bulgular': []}   # Kısmi only from the rules' check
        self.assertEqual(self.A.jira_yorum(k, 'cm', '999', lambda x: x, '/yok')['metin'], 'UAT de test edilmiştir. Sorun gözükmemektedir.')

    def test_the_browser_guard_frees_patients_only_in_a_test_job(self):
        import shutil, subprocess
        node = shutil.which('node')
        if not node: self.skipTest('node yok')
        e = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server', 'tarayici', 'engel.cjs').replace('\\', '/')
        js = (f"const {{karar}}=require('{e}');const H=['111'];const S='https://x/cm/Form/SaveForm',G='https://x/cm/P/I?patientId=222';"
              "console.log([karar('GET',G,'',H,{},false),karar('GET',G,'',H,{},true),karar('POST',S,'patientId=222',H,{},false),"
              "karar('POST',S,'patientId=222',H,{},true),karar('POST',S,'patientId=111',H,{},true),karar('POST',S,'a=1',H,{},true),"
              "karar('POST','https://x/medula/SendX','patientId=111',H,{},true)].join(','))")
        out = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=30).stdout.strip()
        self.assertEqual(out, 'baska-hasta,,baska-hasta-yazma,kaydet-hasta,kaydet-test-hastasi,yazma,dis-sistem')

    def test_a_cm_test_saves_a_setting_in_every_role(self):
        """22.11.2026 user's decision: in a CM test a save with no patient number (filter, personal setting) passes in the doctor and nurse
        browsers too, logged as yazma-test-isi; the documentation and guide jobs write no yazma-acik file, so it stays cut there"""
        import shutil, subprocess, types
        with tempfile.TemporaryDirectory() as d:
            old = self.A.srv
            self.A.srv = types.SimpleNamespace(GORSEL=d, log=lambda m: None, HERE=old.HERE)
            try:
                F = self.A.yazma_ac('DEMO-8941', 'cm', {'doktor': 1, 'hemsire': 2, 'yetkili': 3})
                self.assertEqual(sorted(os.path.basename(os.path.dirname(f)) for f in F), ['doktor', 'hemsire', 'yetkili'])
                self.assertEqual(self.A.yazma_ac('DEMO-8941', 'en', {'doktor': 1}), [])
            finally: self.A.srv = old
            node = shutil.which('node')
            if not node: self.skipTest('node yok')
            e = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server', 'tarayici', 'engel.cjs').replace('\\', '/')
            js = (f"const g=require('{e}');const S='https://x/cm/Kitchen/SaveKitchenFilter';"
                  f"console.log([g.karar('POST',S,'{{}}',['111'],{{}},true),g.karar('POST','https://x/medula/SendX','{{}}',['111'],{{}},true),"
                  f"g.testYazmaAcik('{d.replace(chr(92), '/')}/doktor'),g.testYazmaAcik('{d.replace(chr(92), '/')}/yok')].join(','))")
            out = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=30).stdout.strip()
            self.assertEqual(out, 'yazma,dis-sistem,true,false')      # 'yazma' + the role's yazma-acik file → passes as yazma-test-isi

    def test_a_job_picture_is_never_cut_but_a_guide_picture_is(self):
        import struct, zlib
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server'))
        import gorsel_mcp as G
        def png(W, H):
            ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
            return b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress((b'\x00' + b'\x00\x00\x00' * W) * H)) + ch(b'IEND', b'')
        class PW:
            def __init__(s, d): s.d, s.log = d, []
            def rpc(s, *a): return {'result': {'tools': [{'name': 'browser_evaluate', 'inputSchema': {'properties': {'ref': {}}}}]}}
            def call(s, name, a):
                f = a.get('function', '')
                if name == 'browser_take_screenshot': open(os.path.join(s.d, a['filename']), 'wb').write(png(1600, 900)); return 'ok'
                if f == G.OLC:                                       # four filters on one row and a message below them
                    s.log.append('OLC'); return G.OK + ' ' + {'e1': '30 120 220 150', 'e2': '340 120 480 150', 'e3': '590 122 700 148', 'e4': '40 210 900 236', 'e5': '60 195 1540 465'}[a['ref']]
                s.log.append('KIRP' if f == G.KIRP else 'KUTU' if 'position:fixed' in f else 'NUMARA' if 'const no' in f else 'x')
                return G.OK + (' 26 100 1548 57' if f == G.KIRP else ' 1')
        for adlar, bek, iz in (([], (1600, 900), 'OLC'), (['t01_x'], (1548, 57), 'KIRP')):
            with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as o:
                pw = PW(d); v = G.Vekil(pw, d, o, adlar)
                v.cagir('gorsel_al', {'ad': 't01_x', 'ref': 'e1'})
                self.assertEqual(struct.unpack('>II', open(os.path.join(o, 't01_x.png'), 'rb').read()[16:24]), bek)
                self.assertEqual(pw.log[0], iz)
                self.assertNotIn('hasta_sec', [t['name'] for t in v.araclar()])
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as o:   # 22.11.2026: one box per row, no numbers
            pw = PW(d); v = G.Vekil(pw, d, o, [])
            r = v.cagir('gorsel_al', {'ad': 't02_x', 'ogeler': [{'ref': f'e{i}', 'no': i} for i in (1, 2, 3, 4)]})
            self.assertEqual(pw.log.count('KUTU'), 2); self.assertNotIn('NUMARA', pw.log); self.assertIn('2 kırmızı kutu', r)
            with self.assertRaises(RuntimeError): v.cagir('gorsel_al', {'ad': 't03_x'})   # 24.11.2026: no picture without its box
            v.cagir('gorsel_numarala', {'ogeler': [{'ref': 'e4', 'no': 1}]})
            v.cagir('gorsel_al', {'ad': 't03_x'})                                          # the boxes drawn just before count
            v.cagir('gorsel_temizle', {})
            with self.assertRaises(RuntimeError): v.cagir('gorsel_al', {'ad': 't04_x'})
            with self.assertRaises(RuntimeError): v.cagir('gorsel_al', {'ad': 't05_x', 'ref': 'e5'})   # the whole table: points at nothing
        self.assertEqual(G.satirlar([(30, 120, 220, 150), (340, 120, 480, 150), (40, 210, 900, 236)]), [(30, 120, 480, 150), (40, 210, 900, 236)])

    def test_a_complete_run_passes_and_the_plan_count_is_checked(self):
        with tempfile.TemporaryDirectory() as g:
            for n in ('t01_a', 't02_b', 't03_k'): open(os.path.join(g, n + '.png'), 'w').close()
            b = {'maddeler': [{'madde': 'A', 'durum': 'gecti', 'kanit': 'görüldü', 'gorseller': ['t01_a']},
                              {'madde': 'B', 'durum': 'kaldi', 'kanit': 'farklı', 'gorseller': ['t02_b']}],
                 'bulgular': [{'baslik': 'Metin farklı', 'kapsam': 'madde', 'yorum': 'Uyarı metni farklı geliyor.'}],
                 'analisteNotlar': ['Hata yok.'], 'komsular': [{'ad': 'Liste', 'durum': 'gecti', 'gorsel': 't03_k'}]}
            self.assertEqual(self.A.denetle(b, {'komsular': [{'ad': 'Liste'}]}, {'adimlar': [{}, {}]}, g), [])
            E = self.A.denetle(b, None, {'adimlar': [{}, {}, {}]}, g)
            self.assertEqual(len(E), 1); self.assertIn('Planda 3 adım var, sonuçta 2 beklenti var', E[0])
            b['bulgular'][0]['yorum'] = ''
            self.assertIn('kural 12', ' '.join(self.A.denetle(b, None, None, g)))
            self.assertEqual(self.A.denetle({'maddeler': []}), ['Sonuçta beklenti yok (kural 3).'])

    def test_every_result_gets_the_analysts_comment(self):
        """in the CM test analyst's way of writing (22.11.2026): plain sentences, no heading line, no "kısmi", no numbered list, no tool words"""
        with tempfile.TemporaryDirectory() as g:
            for n in ('t01_a', 't02_b'): open(os.path.join(g, n + '.png'), 'w').close()
            M = lambda *d: [{'madde': f'Beklenti {i}', 'durum': s, 'gorseller': ['t01_a'] if s == 'gecti' else [], 'kanit': 'görüldü',
                             'neden': 'tarayici_kesti' if s != 'gecti' else None} for i, s in enumerate(d, 1)]
            y = self.A.jira_yorum({'sonuc': 'GECTI', 'maddeler': M('gecti', 'gecti'), 'bulgular': []}, 'cm', '123456', None, g)
            self.assertEqual((y['tur'], y['metin']), ('gecti', 'UAT de test edilmiştir. Sorun gözükmemektedir.\n[Görsel 1]'))
            y = self.A.jira_yorum({'sonuc': 'KISMI', 'maddeler': M('gecti', 'kismi'), 'bulgular': []}, 'mm', '', None, g)
            self.assertEqual((y['tur'], y['metin']), ('kismi', 'Beklenti 2 hariç UAT de test edilmiştir. Sorun gözükmemektedir. (UAT de bu ekran açılamadı.)\n[Görsel 1]'))
            L = M('gecti', 'kismi'); L[1]['madde'] = 'Veri hazırlama: talep detayı ekranında açık bir sevkiyat talebi oluşturulur → Talep kaydedilir'
            y = self.A.jira_yorum({'sonuc': 'KISMI', 'maddeler': L, 'bulgular': []}, 'mm', '', None, g)
            self.assertEqual(y['metin'], 'UAT de test edilen kısımlarda sorun gözükmemektedir. Bazı kısımlar denenemedi (UAT de bu ekran açılamadı).\n[Görsel 1]')
            y = self.A.jira_yorum({'sonuc': 'KISMI', 'maddeler': M('kismi', 'edilemedi'), 'bulgular': []}, 'cm', '', None, g)
            self.assertEqual((y['tur'], y['metin']), ('edilemedi', 'UAT de test edilemedi (UAT de bu ekran açılamadı).'))
            own = 'Anahtarın kapalı hali hariç test edilmiştir. Sorun gözükmemektedir. (Kapalı haline UAT de bakılamadı.)'
            y = self.A.jira_yorum({'sonuc': 'KISMI', 'maddeler': M('gecti', 'kismi'), 'bulgular': [], 'jira_yorum': own}, 'cm', '', None, g)
            self.assertEqual(y['metin'], own + '\n[Görsel 1]')                              # the test Claude's own sentence first
            for st, d in (('GECTI', ('gecti',)), ('KISMI', ('gecti', 'kismi', 'edilemedi'))):
                y = self.A.jira_yorum({'sonuc': st, 'maddeler': M(*d), 'bulgular': []}, 'cm', '1', None, g)
                for w in ('kısmi', 'Kısmi', '1. ', 'tarayıcı', 'istek kesildi', 'test hastası'): self.assertNotIn(w, y['metin'])
            k = [{'madde': 'Uyarı çıkar', 'durum': 'kaldi', 'kanit': 'Kaydedince uyarı gelmiyor', 'gorseller': ['t02_b']}]
            y = self.A.jira_yorum({'sonuc': 'KALDI', 'maddeler': k, 'bulgular': []}, 'cm', '', None, g)
            self.assertEqual((y['tur'], y['metin']), ('hata', 'UAT\nKaydedince uyarı gelmiyor.\n[Görsel 1]\nKontrol edebilir misin?'))
            self.assertIsNone(self.A.jira_yorum({'sonuc': 'GECTI', 'maddeler': [], 'bulgular': []}, 'cm', '', None, g))

    def test_a_real_block_is_not_left_early(self):
        b = {'maddeler': [{'madde': 'A', 'durum': 'edilemedi', 'kanit': 'Değişiklik UAT ta yok.', 'neden': 'ortamda_yok', 'neden_aciklama': 'commit yok'}]}
        self.assertEqual(self.A.denetle(b), [])


class ItemRefresh(unittest.TestCase):
    """an item already in jira_items.js (a hand-written map) takes its Jira fields (status, people) from Jira; nothing else of it changes"""
    FILE = (r"""const JIRA={scope:"Aralık 2026",items:[
{app:'cm',key:'DEMO-8941',anl:{"ne": "status:'Done' yazan bir not", "test": ["a, b", "{x}"]},
 status:'Test',module:'CM / Hekim',publish:'Aralık 2026',dev:['Ayşe Aydın'],analyst:['Ali Veli'],test:'Henüz test edilmedi',
 note:'Notta status:"Done", {süslü} ve [köşeli] var, bir de \'tırnak\'',
 commits:[['CM','abc1234','2026-10-21','Ayşe','DEMO-8941 - iş']],
 scripts:[]},
{app:"cm",key:"DEMO-2426",title:"Başka",status:"Done",publish:"Aralık 2026",dev:["Can"],note:"Haritası henüz çıkarılmadı"}
]};
""")
    NEW = {'status': 'UAT', 'wt': 0, 'publish': 'Aralık 2026', 'dev': ['Ayşe Aydın'], 'analyst': ['Ali Veli'], 'test': 'Henüz test edilmedi',
           'assignee': 'Ayşe Aydın'}

    def test_only_the_item_own_fields_are_seen(self):
        b = self.FILE.split('\n{app:')[1]
        fs, end = jira.item_fields('{app:' + b)
        self.assertEqual(set(fs), {'app', 'key', 'anl', 'status', 'module', 'publish', 'dev', 'analyst', 'test', 'note', 'commits', 'scripts'})
        self.assertGreater(end, 0)

    def test_status_changes_and_the_hand_written_map_stays(self):
        new, n = jira.refresh_items(self.FILE, {'DEMO-8941': self.NEW})
        self.assertEqual(n, 1)
        want = self.FILE.replace("status:'Test'", 'status:"UAT"').replace("scripts:[]}", 'scripts:[],assignee:"Ayşe Aydın"}')
        self.assertEqual(new, want)                      # same values (scope, people) keep their quotes; the empty wt is not added

    def test_unchanged_or_unknown_item_is_left_alone(self):
        same = {'DEMO-2426': {'status': 'Done', 'publish': 'Aralık 2026', 'dev': ['Can']}, 'DEMO-4508': self.NEW}
        self.assertEqual(jira.refresh_items(self.FILE, same), (self.FILE, 0))

    def item(self, body):
        """one hand-written item in a file of its own, refreshed with a new status and assignee (the item has no assignee yet)"""
        f = 'const JIRA={scope:"Aralık 2026",items:[\n' + body + '\n]};\n'
        return f, jira.refresh_items(f, {'DEMO-8941': {'status': 'UAT', 'assignee': 'Ayşe Aydın', 'wt': 0}})

    def test_a_trailing_comma_does_not_become_two(self):
        for body, want in (("{app:'cm',key:'DEMO-8941',status:'Test',scripts:[],}", '{app:\'cm\',key:\'DEMO-8941\',status:"UAT",scripts:[],assignee:"Ayşe Aydın"}'),
                           ("{app:'cm',key:'DEMO-8941',status:'Test',\n  scripts:[],\n}", '{app:\'cm\',key:\'DEMO-8941\',status:"UAT",\n  scripts:[],\nassignee:"Ayşe Aydın"}')):
            f, (new, n) = self.item(body)
            self.assertEqual((new, n), (f.replace(body, want), 1))

    def test_template_text_is_stepped_over(self):
        body = "{app:'cm',key:'DEMO-8941',note:`ara, status:'X' son`,status:'Test',scripts:[]}"
        f, (new, n) = self.item(body)
        self.assertEqual((new, n), (f.replace("status:'Test',scripts:[]}", 'status:"UAT",scripts:[],assignee:"Ayşe Aydın"}'), 1))

    def test_an_item_with_unknown_text_is_not_touched(self):
        f, got = self.item("{app:'cm',key:'DEMO-8941',status:'Test',scripts:[], // Ayşe'nin notu\n}")
        self.assertEqual(got, (f, 0))

    def test_the_space_around_a_value_stays(self):
        f, (new, n) = self.item("{app:'cm',key:'DEMO-8941',assignee:'Ali',\n status: 'Test' ,scripts:[]}")
        self.assertEqual((new, n), (f.replace("'Ali'", '"Ayşe Aydın"').replace("'Test'", '"UAT"'), 1))

    def pull(self, body, history):
        """jira.pull on a file of hand-written items, Jira answered by a stand-in: the search gives the items' new status, the history question
        (who tested, did it reach Test) gives `history` or fails when it is an exception"""
        issues = [{'key': 'DEMO-8941', 'fields': {'status': {'name': 'Done'}, 'customfield_12330': [], 'customfield_12363': [], 'assignee': None}},
                  {'key': 'DEMO-2426', 'fields': {'status': {'name': 'In Progress'}, 'customfield_12330': [], 'customfield_12363': [], 'assignee': None}}]
        def get(u):
            if 'myself' in u: return {'displayName': 'x'}
            if 'search/jql' in u: return {'issues': issues, 'isLast': True}
            if isinstance(history, Exception): raise history
            return history
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'jira_items.js')
            open(p, 'w', encoding='utf-8').write('const JIRA={scope:"Aralık 2026",items:[\n' + body + '\n]};\n')
            with mock.patch.dict(os.environ, {'JIRA_USER': 'u', 'JIRA_TOKEN': 't'}), mock.patch.object(jira, 'DATA', p), \
                    mock.patch.object(jira, 'get', get), mock.patch.object(jira, 'attachments', lambda: None), contextlib.redirect_stdout(io.StringIO()):
                jira.pull('Aralık 2026')
            return open(p, encoding='utf-8').read()

    def test_a_failed_history_question_keeps_the_tester_and_the_mark(self):
        """23.11.2026: Jira not answering (a time-out) is not "nobody tested it": the hand-written tester and wt stay; the status still changes"""
        body = ("{app:'cm',key:'DEMO-8941',status:'UAT',publish:'Aralık 2026',dev:['Can'],test:'Ayşe',scripts:[]},\n"
                "{app:'cm',key:'DEMO-2426',status:'Fail Test',wt:1,publish:'Aralık 2026',dev:['Can'],scripts:[]}")
        out = self.pull(body, TimeoutError('zaman aşımı'))
        self.assertIn("status:\"Done\",publish:'Aralık 2026',dev:['Can'],test:'Ayşe'", out)
        self.assertIn("status:\"In Progress\",wt:1,", out)
        out = self.pull(body, {'values': []})                      # Jira answered: nobody moved it out of UAT, it never reached Test
        self.assertIn('test:"Henüz test edilmedi"', out)
        self.assertIn('wt:0', out)

    def test_was_test_changes_the_mark_in_place(self):
        """--was-test: a wt already in the item (wt:0, or ',wt:1}' added at its end by a refresh) is changed in place, never added twice"""
        body = ("{app:'cm',key:'DEMO-8941',status:'In Progress',wt:0,publish:'Aralık 2026',scripts:[]},\n"
                "{app:'cm',key:'DEMO-2426',status:'In Progress',publish:'Aralık 2026',scripts:[]},\n"
                "{app:'cm',key:'DEMO-8824',status:'In Progress',publish:'Aralık 2026',scripts:[],wt:1}")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'jira_items.js')
            open(p, 'w', encoding='utf-8').write('const JIRA={scope:"Aralık 2026",items:[\n' + body + '\n]};\n')
            with mock.patch.object(jira, 'DATA', p), mock.patch.object(jira, 'was_test', lambda k: True), contextlib.redirect_stdout(io.StringIO()):
                jira.mark_was_test('Aralık 2026')
            out = open(p, encoding='utf-8').read()
        self.assertEqual(out, 'const JIRA={scope:"Aralık 2026",items:[\n' + body.replace('wt:0', 'wt:1').replace(
            "key:'DEMO-2426',status:'In Progress'", "key:'DEMO-2426',status:'In Progress',wt:1") + '\n]};\n')


class GuardNames(unittest.TestCase):
    """engel.cjs: an action whose first word is a write verb is a write, except the names whose source was read and found to be a read
    (OKUMA_AD, by full name; 23.11.2026: not every name ending in Search, that let SetDefaultSearch through)"""
    def test_only_the_checked_name_is_a_read(self):
        import shutil, subprocess
        node = shutil.which('node')
        if not node: self.skipTest('node yok')
        e = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'server', 'tarayici', 'engel.cjs').replace('\\', '/')
        names = ['Ehr/completeRecipeSearch', 'api/EhrAPI/CompleteRecipeSearch', 'Ehr/SetDefaultSearch', 'Ehr/AddFavoriteSearch',
                 'Ehr/completeRecipeSearchSave', 'Ehr/AddDiagnosis', 'Ehr/Address', 'Ehr/SaveSearch']
        js = (f"const {{karar}}=require('{e}');const N={json.dumps(names)};"
              "console.log(N.map((n)=>karar('POST','https://x/cm/'+n,'a=1',['111'],{},false)||'gecer').join(','),"
              "karar('POST','https://x/cm/Ehr/AddDiagnosis','a=1',['111'],{yazma:'^(save)'},false)||'gecer')")
        out = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=30).stdout.strip()
        self.assertEqual(out, 'gecer,gecer,yazma,yazma,yazma,yazma,gecer,yazma gecer')   # a rule given by ATLAS_ENGEL_YAZMA is applied as it is


if __name__ == '__main__':
    unittest.main(verbosity=2, warnings="ignore")
