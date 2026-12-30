import unittest, tempfile
from unittest.mock import patch
import agent as a

def order(action='LONG',m=250,sl=99.5,tp=102):
    return dict(action=action,margin=m,stop=sl,target=tp,reason='test')

class Tests(unittest.TestCase):
    def setUp(self):
        self.s=a.fresh()
        a.budget(self.s,0)
    def do(self,d,c='BTC'):
        a.apply(self.s,c,100,0,d)
    def test_wait(self):
        self.do(order('WAIT'))
        self.assertFalse(self.s['positions'])
    def test_two(self):
        self.do(order())
        self.do(order('SHORT',250,100.5,98),'ETH')
        self.assertEqual(len(self.s['positions']),2)
    def test_bounds(self):
        for m in [249,401,float('nan')]:
            with self.assertRaises(ValueError): self.do(order(m=m))
        self.do(order(m=400,sl=99.6))
    def test_combined(self):
        self.do(order(m=350))
        with self.assertRaises(ValueError): self.do(order(m=350),'ETH')
    def test_single(self):
        with self.assertRaises(ValueError): self.do(order(sl=99))
    def test_no_widen(self):
        self.do(order())
        with self.assertRaises(ValueError): self.do(order('UPDATE',sl=99))
    def test_early(self):
        self.do(order())
        a.apply(self.s,'BTC',99.9,300,order('CLOSE'))
        self.assertAlmostEqual(self.s['balance'],994)
    def test_both_levels(self):
        self.do(order())
        a.monitor(self.s,'BTC',[(60,[100,103,99,101,1])])
        self.assertAlmostEqual(self.s['balance'],984)
    def test_gap(self):
        self.do(order())
        a.monitor(self.s,'BTC',[(120,[100,103,99,101,1])])
        self.assertEqual(a.budget(self.s,120),0)
    def test_drawdown(self):
        self.s['peak']=1100
        with self.assertRaises(ValueError): self.do(order())
    def test_cycle(self):
        with tempfile.TemporaryDirectory() as td, patch.object(a,'FILE',a.Path(td)/'s.json'), patch.object(a,'market',side_effect=lambda *args:dict(bars=[(960,[100]*5)])),patch.object(a.time,'time',return_value=970),patch.object(a,'decide',side_effect=[order(),order('WAIT')]) as mock:
            a.cycle(self.s)
            a.cycle(a.json.loads(a.FILE.read_text()))
            self.assertEqual(mock.call_count,2)
    def test_adaptive(self):
        f=dict(sma20=99.7,sma50=99,atr14=.4,volume20=10,ohlcv=[[99,101,98,100,12]]*3)
        market={'BTC':dict.fromkeys(['5m','15m','1h','4h'],f)}
        market['BTC']['price']=100
        ctx=dict(coin='BTC',market=market,positions=self.s['positions'],balance=1000,availableRisk=40)
        self.assertEqual(a.decide(ctx)['action'],'LONG')
        self.do(a.decide(ctx))
        market['BTC']['price']=99.6
        f['ohlcv'][-1]=[100,101,99,99.6,12]
        self.assertEqual(a.decide(ctx)['action'],'CLOSE')
        ctx['positions']={}
        self.assertEqual(a.decide(ctx)['action'],'WAIT')
