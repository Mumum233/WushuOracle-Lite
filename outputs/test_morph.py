import unittest,sys
from unittest.mock import patch
import live,planner,adaptive,card_changes,numpy as np
class Morph(unittest.TestCase):
 def setUp(self):
  c=self.c=live.Context()
  c.owned={'变形','分支','壮大','数值膨胀'}
  c.suits.recommended={'变形':'C','分支':'C','壮大':'C'}
  c.deck=[(2,n,'',False) for n in '5 6 6 10 10 K K 3 Q'.split()]+[(0,'A','',False)]
  for pm in (patch.object(live,'context',c),patch.object(live,'advisor',planner.Advisor(False)),patch.object(live,'reminder',live.Reminder()),patch.object(sys,'argv',['live.py','--panel','--coach','--strategy','--build-ui'])):
   pm.start();self.addCleanup(pm.stop)
 def shop(self,fee='0'):
  live.panel.clear()
  s=dict(items=[[1,'肖像牌牌包','1',False],[2,'消费主义','10',False],[3,'随机变化','2',False],[4,'黑桃牌牌包','1',False],[5,'花色变化','2',False]],hp=4,cap=23,fee=fee,slots='4',gold='7',owned=sorted(self.c.owned))
  return live.shop(s)
 def test_shelf(self):
  c=self.c
  with patch.object(live.advisor,'choose',wraps=live.advisor.choose) as choose:
   for f in ['0','0','1','2']:
    self.assertNotIn('花色变化',self.shop(f)[1])
    self.assertNotIn(5,[o[1] for o in choose.call_args.args[0]])
    self.assertEqual(c.morph_steps,1)
    self.assertEqual(adaptive.current(c).count,10)
    self.assertEqual(c.build_deck[-1][0],0)
    self.assertFalse(c.choice)
  c.suit_totals={'S':1,'C':9,'H':0,'D':0}
  self.shop()
  self.assertIn(5,c.review_frame['可买编号'])
 def test_next_round(self):
  c=self.c
  c.deck[0]=(1,'5','',False)
  self.shop()
  self.assertEqual(adaptive.current(c).count,9)
  self.assertIn(5,c.review_frame['可买编号'])
  c.in_shop=False
  self.shop()
  self.assertEqual(adaptive.current(c).count,10)
  self.assertNotIn(5,c.review_frame['可买编号'])
 def test_enchant(self):
  names=('多彩','黄金','王国','回溯')
  with patch.object(card_changes,'quantities',return_value={}):
   for i in range(4):
    with patch.object(card_changes,'options',return_value=(names,i)):
     for suit,expected in [('C','王国给♣A'),('D','多彩给♦A')]:
      action=card_changes.advise(self.c,np.zeros((720,1280,3),np.uint8),[('A',suit),('K','C')],'','同花','梅花',{})
      self.assertIn(expected,action[0])
