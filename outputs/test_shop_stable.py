import sys,unittest
from unittest.mock import patch
import live,planner
from test_decision import deck,store

class StableShelf(unittest.TestCase):
 def setUp(self):
  self.c=live.Context()
  self.c.deck=deck()
  self.a=planner.Advisor(False)
  self.a.enabled=True
  self.calls=[]
  def answer(prompt,ids):
   self.calls.append(prompt)
   self.a.cached[prompt]=2
  self.a.start=answer
  self.clock=10.
  for pm in (patch.object(live,'context',self.c),patch.object(live,'advisor',self.a),
             patch.object(live,'reminder',live.Reminder()),patch.object(live,'shop_clock',lambda:self.clock),
             patch.object(sys,'argv',['live.py','--panel','--coach','--strategy','--build-ui'])):
   pm.start();self.addCleanup(pm.stop)
 def frame(self,drop=False,**kw):
  self.clock+=.1
  live.panel.clear()
  s=store(('分支',1),('红桃牌牌包',1))
  if drop:s['items'].pop()
  s.update(kw)
  return live.market_frame(s)
 def confirmed(self):
  self.frame();self.frame()
  r=self.frame()
  self.assertIn('建议买 2号',r[1])
  return r
 def test_partial(self):
  r=self.confirmed()
  for _ in range(3):
   self.assertEqual(self.frame(True),r)
   self.assertTrue(self.c.review_frame['短暂漏读'])
  self.assertEqual(self.frame(),r)
  self.assertEqual(self.frame(fee='?'),r)
  self.assertEqual(len(self.calls),1)
 def test_expire(self):
  self.confirmed()
  for _ in range(7):r=self.frame(True)
  self.assertNotIn('2号',r[1])
 def test_late_cap(self):
  r=self.confirmed()
  for cap in (22,23,None,23,22,None):
   self.assertEqual(self.frame(cap=cap)[1],r[1])
  self.assertEqual(len(self.calls),1)
 def test_purchase(self):
  self.confirmed()
  self.assertNotIn('2号',self.frame(True,gold='5')[1])
 def test_price_refresh(self):
  self.confirmed()
  self.assertNotIn('建议买 2号',self.frame(items=[[1,'分支','1',False],[2,'红桃牌牌包','3',False]])[1])
  self.assertNotIn('建议买 2号',self.frame(items=[[1,'分支','1',False],[2,'复生','3',False]])[1])
 def test_empty(self):
  self.confirmed()
  self.assertNotIn('2号',self.frame(items=[])[1])
