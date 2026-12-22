import unittest
from unittest.mock import patch
import live,planner
from handrules import Context
class Review(unittest.TestCase):
 def setUp(self):
  self.c=c=Context()
  c.owned={'集群','分支','容器扩张','变形'}
  c.deck=[(3,n,'',False) for n in '5 A 5 K A 3 6 10 Q Q K'.split()]+[(3,'Q','回溯',False)]
 def play(self,b=6,r=75):
  with patch('handrules.hand',return_value=[(n,'H') for n in '5A5K']):
   return self.c.evaluate(None,31,34,[21,19,24],[False,False,True],r,False,'普通',[b,0,1,0])
 def test_high_ace(self):
  self.assertIn('停牌',self.play()[0])
  self.assertIn('31+6+集群6=43',self.play()[2])
  self.assertEqual(self.c.turn_facts['风险范围'],(0,75))
 def test_downgrade(self):
  self.assertIn('停牌',self.play(r=0)[0])
 def test_settled(self):
  self.c.stopped=[True]*4
  for b in [6,12,12]:
   self.play(b)
   self.assertEqual(self.c.score_now,43)
 def test_tie(self):
  c=Context()
  c.deck=[(3,'Q','',False),(1,'Q','',False)]+[(0,n,'',False) for n in 'A2345678']
  with patch('handrules.hand',return_value=[('Q','H'),('Q','D')]):
   def turn():return c.evaluate(None,20,21,[21,18,14],[False]*3,88,False,'普通',[0]*4)[0]
   self.assertIn('停牌',turn())
   c.stopped=[False,True,False,False]
   self.assertIn('抽牌',turn())
 def test_finish(self):
  with patch.object(live,'context',self.c),patch.object(live,'advisor',planner.Advisor(False)),patch.object(live,'reminder',live.Reminder()):
   self.c.owned=set()
   self.c.last_table=(0,(8,3),(2,8,7))
   r=live.shop(dict(owned=[],gold='6',slots='0',fee='2',hp=8,items=[[1,'数值膨胀','6',False],[2,'金块增殖','1',False]]))
   self.assertTrue(self.c.end_shop)
   self.assertIn('数值膨胀',r[1])
