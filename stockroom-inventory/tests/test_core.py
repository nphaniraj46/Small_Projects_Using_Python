import unittest
import tempfile
from concurrent.futures import ThreadPoolExecutor
from core import Inventory, Problem

class CoreTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo=Inventory(folder.name+'/stock.db')
        self.call=lambda *args: self.repo.request('test',*args)[0]
        self.items=self.call('GET','products')
        self.path='products/'+str(self.items[0]['id'])

    def test_seed(self):
        self.assertEqual(len(self.items),6)
        self.assertEqual(sum(r['stock'] for r in self.items),71)

    def test_create_read_update_delete(self):
        p=self.call('POST','products',{'name':'Mouse','sku':'ab'})
        path='products/'+str(p['id'])
        self.assertEqual(self.call('GET',path)['sku'],'AB')
        self.call('PATCH',path,{'name':'Trackpad'})
        self.assertEqual(self.call('GET',path)['name'],'Trackpad')
        self.call('DELETE',path)
        with self.assertRaises(Problem):
            self.call('GET',path)

    def test_duplicate(self):
        with self.assertRaises(Problem):
            self.call('POST','products',{'sku':'kb-101','name':'Test'})

    def test_filters(self):
        self.assertEqual(len(self.call('GET','products',{},dict(status='low'))),2)
        self.assertEqual(len(self.call('GET','products',{},dict(status='available'))),5)
        self.assertEqual(self.call('GET','products',{},dict(q='Kb-'))[0]['stock'],18)

    def test_invalid(self):
        for delta in [True,0,-19,'3',2.5]:
            with self.assertRaises(Problem):
                self.call('POST',self.path+'/stock',{'delta':delta})
        with self.assertRaises(Problem):
            self.call('DELETE',self.path)

    def test_atomic_rollback(self):
        with self.assertRaises(Problem):
            self.call('POST',self.path+'/stock',{'delta':3,'reason':' '})
        self.assertEqual(self.call('GET',self.path)['stock'],18)
        self.assertEqual(self.call('GET','transactions'),[])

    def test_concurrent_stock(self):
        def sell(_):
            try:
                self.call('POST',self.path+'/stock',{'delta':-1})
                return 1
            except Problem as e:
                self.assertEqual(e.status,409)
                return 0
        with ThreadPoolExecutor(6) as pool:
            self.assertEqual(sum(pool.map(sell,range(24))),18)
        self.assertEqual(self.call('GET',self.path)['stock'],0)
        self.assertEqual(len(self.call('GET','transactions')),18)

    def test_reset_and_isolation(self):
        self.call('POST',self.path+'/stock',{'delta':10})
        self.assertEqual(self.repo.request('other','GET','products')[0][0]['stock'],18)
        with self.assertRaises(Problem):
            self.repo.request('other','GET',self.path)
        self.call('POST','reset')
        self.assertEqual(self.call('GET','transactions'),[])
