import unittest
from copy import deepcopy
from decimal import Decimal
from demo import replay, reconcile, fixtures, totals


class Cases(unittest.TestCase):
    def setUp(self):
        self.data = fixtures()
        self.snapshot = self.data['opening']

    def test_partial_failure_keeps_published_results(self):
        state = {}
        replay(state, 'opening', self.snapshot)
        before = deepcopy(state)
        del self.data['corrected']['Lines2']
        with self.assertRaises(KeyError):
            replay(state, 'corrected', self.data['corrected'])
        self.assertEqual(state, before)

    def test_two_companies_and_correction(self):
        state = {}
        for name, count, absolute in [('opening', 2, 200), ('corrected', 0, 0)]:
            replay(state, name, self.data[name])
            rows = state['rows']
            self.assertEqual([r['company'] for r in rows], ['DE01', 'NL01'])
            self.assertEqual(totals(rows)['EUR'], (count, 0, absolute))
            replay(state, name, {})
            self.assertEqual(rows, state['rows'])

    def test_duplicate_and_conflict(self):
        page = self.snapshot['Lines']['value']
        page.extend(deepcopy(page))
        self.assertEqual(totals(self.load())['EUR'][2], 200)
        page[-1]['amount'] = '99'
        with self.assertRaises(ValueError):
            self.load()

    def load(self):
        state = {}
        replay(state, 'opening', self.snapshot)
        return state['rows']

    def test_credit_and_currency(self):
        h = self.snapshot['Headers']['value'][0]
        l = self.snapshot['Lines']['value'][0]
        for row in [h, l]:
            row.update(amount='-9.17', currency='GBP')
        result = totals(reconcile([h], [l]))
        self.assertEqual(result['GBP'], (0, 0, 0))
        h['currency'] = 'EUR'
        rows = reconcile([h], [l])
        self.assertEqual({r['status'] for r in rows}, {'missing_header','missing_lines'})
        self.assertTrue(all(r['variance'] is None for r in rows))

    def test_invalid_money(self):
        for value in ('NaN', '0.001', 'Infinity'):
            self.snapshot['Lines']['value'][0]['amount'] = value
            with self.assertRaises(ValueError):
                self.load()

    def test_unsafe_or_cyclic_links(self):
        for url in ['https://other.invalid/data/Lines2','/data/Lines']:
            self.snapshot['Lines']['@odata.nextLink'] = url
            with self.assertRaises(ValueError):
                self.load()
