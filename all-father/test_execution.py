import unittest
from execution import Contract, Engine, Kind, Operation, Procedure, Record

class Tests(unittest.TestCase):

    def setUp(self):
        self.v = Record(Kind.VACANCY, '1', 'ats', 'https://example.org/job', {'active': True, 'board_key': 'ashby:test', 'last_verified_active': '2026-12-22'})
        self.saved = []
        self.called = []

    def engine(self, output, inputs=None):

        def run(i, c):
            self.called.append(i)
            return output
        return Engine({Operation.INVESTIGATE: Procedure((Kind.VACANCY,), Kind.DOSSIER, run)}, lambda _: [self.v] if inputs is None else inputs, lambda c, r: self.saved.append(r))

    def contract(self, **kw):
        args = dict(operation=Operation.INVESTIGATE, task_id=117, input_kind=Kind.VACANCY, output_kind=Kind.DOSSIER, count=1, input_count=1, preserve_ids=True, required_fields=('compensation',))
        args.update(kw)
        return Contract(**args)

    def dossier(self, **facts):
        return Record(Kind.DOSSIER, '1', 'ats', self.v.url, facts)

    def test_success(self):
        r = self.engine([self.dossier(compensation=None, description_evidence='source excerpt')]).execute(self.contract())
        self.assertEqual(r.status, 'complete')
        self.assertEqual(self.called[0][0], self.v)

    def test_wrong_input(self):
        r = self.engine([], [Record(Kind.COMPANY, '1', 'index', 'https://example.org')]).execute(self.contract())
        self.assertEqual(r.status, 'blocked')
        self.assertFalse(self.called)

    def test_wrong_output(self):
        self.assertEqual(self.engine([self.v]).execute(self.contract()).status, 'incomplete')

    def test_missing_description(self):
        self.assertEqual(self.engine([self.dossier(compensation=None)]).execute(self.contract()).status, 'incomplete')

    def test_missing_field(self):
        self.assertEqual(self.engine([self.dossier(description_evidence='x')]).execute(self.contract()).status, 'incomplete')

    def test_count(self):
        self.assertEqual(self.engine([self.dossier(compensation=None, description_evidence='x')]).execute(self.contract(count=2)).status, 'partial')

    def test_source_constraint(self):
        self.assertEqual(self.engine([self.dossier(compensation=None, description_evidence='x')]).execute(self.contract(verified_only=True)).status, 'incomplete')
if __name__ == '__main__':
    unittest.main()
