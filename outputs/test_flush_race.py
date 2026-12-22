import unittest
from unittest.mock import patch
import handrules as h
class Race(unittest.TestCase):
 def setUp(self):
  self.c=c=h.Context()
  c.critical=True
  c.owned={'分支','变形','壮大','数值膨胀'}
  c.stopped=[False,True,False,False]
  c.rival_caps=[31,None,58]
  self.cards=[(n,'C') for n in ['A','K','A','6','10']]
  c.deck=[(2,n,'',False) for n in 'A356']+[(2,'A','王国',False)]+[(2,n,'',True) for n,s in self.cards]
 def play(self,rival=49):
  with patch('handrules.hand',return_value=self.cards):
   return self.c.evaluate(None,38,38,[26,None,rival],[False,True,False],100,False,'普通',[8,0,0,0])
 def test_unknown(self):
  lines=self.play()
  self.assertIn('46',lines[1]);self.assertIn('58',lines[1])
  self.assertIn('抽牌',lines[0]);self.assertIn('100%',lines[2])
  self.assertEqual(self.c.turn_facts['同花追分']['各情形最高'],[49,52])
  self.assertFalse(self.c.choice)
 def test_before(self):
  self.c.rival_caps[-1]=51
  self.assertIn('抽牌',self.play(39)[0])
  self.c.deck=None
  self.assertIn('抽牌',self.play(39)[0])
  self.c.stopped[-1]=True
  self.assertIn('停牌',self.play(39)[0])
 def test_observed(self):
  c=self.c
  for i,(me,cap) in enumerate([(11,34),(21,35),(32,36),(28,37)],1):
   c.growth_choice(c.owned,self.cards[:i],me,cap)
  self.play()
  self.assertEqual(c.turn_facts['壮大推断'],'C')
  self.assertFalse(c.choice)
  self.assertEqual(c.turn_facts['同花追分']['各情形单抽'],[[47,39,41,42]])
  self.assertEqual([v[2:] for v in c.turn_facts['下一抽(牌,结算分或爆,上限,金)']],[(39,1)]*4)
  self.assertEqual(c.turn_facts['同花追分']['最高估分'],52)
 def test_other_suit(self):
  self.c.choice={'壮大':'H'}
  self.play()
  self.assertEqual(self.c.turn_facts['同花追分']['最高估分'],49)
 def test_over(self):
  self.c.stopped[0]=True
  self.assertIn('已停牌',self.play()[0])
 def test_siege(self):
  self.c.rivals=[set(),set(),{'复生','夺城','食腐者'}]
  self.play()
  self.assertIn('夺城可升至62',self.c.detail)
  self.c.stopped[3]=True
  self.play()
  self.assertNotIn('夺城',self.c.detail)
