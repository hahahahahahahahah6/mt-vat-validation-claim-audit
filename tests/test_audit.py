import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from mt_vat_validation_claim_audit.audit import NEGATIVE_ID, POSITIVE_ID, audit_path, main

ROOT = Path(__file__).resolve().parents[1]

def write(root, name, text):
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')

class AuditTests(unittest.TestCase):
    def test_self_audit(self):
        self.assertEqual(audit_path(ROOT)[0], [])

    def test_subjects_and_fences(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, 'README.md', 'Validates VAT.\nValidates VAT number.\nValidates Maltese VAT.\nMalta VAT validation is supported.\nValidates mt.vat numbers.\n```\nValidates Maltese VAT\n```\n')
            findings, _ = audit_path(tmp)
            self.assertEqual([f['line'] for f in findings], [3, 4, 5])
            self.assertTrue(all(f['id'] == POSITIVE_ID for f in findings))

    def test_evidence_calls_and_severity(self):
        examples = ['from stdnum.mt import vat\nvat.validate("x")', 'import stdnum.mt.vat as v\nv.is_valid("x")', 'from stdnum.mt.vat import validate as check\ncheck("x")', 'from stdnum import mt as m\nm.vat.validate("x")', 'import stdnum.mt.vat\nstdnum.mt.vat.is_valid("x")']
        for source in examples:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                write(tmp, 'README.md', 'No Malta VAT validation is provided.\n')
                write(tmp, 'tests/test_x.py', source)
                findings, _ = audit_path(tmp)
                self.assertEqual([(f['id'], f['severity']) for f in findings], [(NEGATIVE_ID, 'medium')])
                write(tmp, 'app.py', source)
                self.assertEqual(audit_path(tmp)[0][0]['severity'], 'high')

    def test_non_evidence(self):
        sources = ['from stdnum.mt.vat import validate', 'from stdnum.mt import vat\nvat.compact("x")\nvat.checksum("x")', 'def validate_mt_vat(x): return True']
        sources += [f'from stdnum.{module} import validate\nvalidate("x")' for module in ('mk.edb', 'me.pib', 'luhn', 'vatin')]
        for source in sources:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                write(tmp, 'README.md', 'Validates Maltese VAT numbers.\n')
                write(tmp, 'app.py', source)
                self.assertEqual([f['id'] for f in audit_path(tmp)[0]], [POSITIVE_ID])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, 'README.md', 'Malta VAT validation is supported.\n')
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(['audit', tmp, '--json', '--verbose']), 1)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload['findings'][0]['id'], POSITIVE_ID)
            self.assertIn('scanned', payload)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(['audit', tmp, '--ignore', POSITIVE_ID]), 0)
                with self.assertRaises(SystemExit) as ctx:
                    main(['--version'])
                self.assertEqual(ctx.exception.code, 0)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(['audit', str(Path(tmp) / 'missing')]), 2)
                self.assertEqual(main([]), 2)

class StdnumFactsTests(unittest.TestCase):
    def test_live_facts(self):
        try:
            from stdnum.mt import vat
            from stdnum.exceptions import InvalidChecksum, InvalidFormat, InvalidLength
        except ImportError:
            self.skipTest('python-stdnum not installed')
        for name in ('compact', 'checksum', 'validate', 'is_valid'):
            self.assertTrue(hasattr(vat, name), name)
        for name in ('format', 'calc_check_digit', 'calc_check_digits', 'info', 'split', 'mask', 'get_type', 'convert', 'to_vat'):
            self.assertFalse(hasattr(vat, name), name)
        self.assertEqual(vat.validate('MT 1167-9112'), '11679112')
        self.assertTrue(vat.is_valid('mt 1167-9112'))
        self.assertFalse(vat.is_valid('11679113'))
        self.assertEqual(vat.compact(' mt １１６７-９１１２ '), '11679112')
        self.assertEqual(vat.compact('MTMT 11-67'), 'MT1167')
        for value in ('11_67', '11.67', '11\t67'):
            self.assertEqual(vat.compact(value), value)
        for value, expected in (('', 0), ('11679112', 0), ('11679113', 1), ('116791129', 0)):
            self.assertEqual(vat.checksum(value), expected)
        with self.assertRaises(ValueError):
            vat.checksum('x')
        for value in ('', 'abc', '1167_9112', '1167.9112', '1167\t9112', 'MTMT11679112', '01679112', '00000000'):
            with self.subTest(value=value), self.assertRaises(InvalidFormat):
                vat.validate(value)
        for value in ('1167911', '116791122'):
            with self.subTest(value=value), self.assertRaises(InvalidLength):
                vat.validate(value)
        with self.assertRaises(InvalidChecksum):
            vat.validate('1167-9113')
        weights = (3, 4, 6, 7, 8, 9, 10, 1)
        self.assertEqual(sum(int(d) * w for d, w in zip('11679112', weights)) % 37, 0)

if __name__ == '__main__':
    unittest.main()
