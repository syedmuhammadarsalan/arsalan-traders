import unittest
from learning import practice


class Learning(unittest.TestCase):
    def test_credit_sale_and_return(self):
        sale = dict(action='Sale', items=[dict(batch=1, qty=2, price=50000)],
                    paid=100, party=2, discount=0, request='sale')
        result = practice(dict(history=[sale]))
        self.assertEqual(result['batches'][0]['qty'], 8)
        self.assertEqual(result['docs'][0]['total'] - result['docs'][0]['paid'], 90000)
        returned = dict(action='Sale return', line=result['lines'][0]['id'],
                        qty=1, refund=0, restock='yes', note='Demo', request='return')
        result = practice(dict(history=[sale, returned]))
        self.assertEqual(result['batches'][0]['qty'], 9)
        self.assertEqual(sum(d['total'] - d['paid'] for d in result['docs'] if d['party']==2), 40000)
        self.assertEqual(practice(dict(history=[]))['batches'][0]['qty'], 10)

    def test_no_accounts_or_overselling(self):
        for action in ['Staff','Reset','setup','login','Backup']:
            with self.assertRaises(ValueError):
                practice(dict(history=[dict(action=action)]))
        with self.assertRaisesRegex(ValueError, 'Insufficient stock'):
            practice(dict(history=[dict(action='Sale',items=[dict(batch=1, qty=11, price=50000)])]))
