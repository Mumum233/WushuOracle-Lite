import unittest
from unittest.mock import patch
from handrules import Context


class Chase(unittest.TestCase):
 def test_three_turns(self):
  c=Context()
  c.owned={'分支','壮大','变形','积累'}
  c.choice['壮大']='C'
  c.deck=[(2,n,'',False) for n in '2 4 6 7 9 9 9 10'.split()]+[(2,'2','多彩',False)]+[(2,n,'',True) for n in 'A 7 J'.split()]
  c.stopped=[False,True,False,True]
  def play(ranks,me,cap,base,bonus):
   with patch('handrules.hand',return_value=[(n,'C') for n in ranks]):
    return c.evaluate(None,me,cap,[12,30,21],[False]*3,base,False,'普通',[bonus,8,0,21])
  first=play('AJ79',27,35,38,9)
  self.assertIn('抽牌',first[0])
  self.assertEqual(c.score_now,36)
  c.stopped[2]=True
  second=play('AJ792',29,36,43,10)
  self.assertIn('抽牌',second[0])
  self.assertIn('43～50%',second[2])
  self.assertEqual(c.score_now,39)
  self.assertIn('建议停牌',play('AJ7927',36,37,100,0)[0])
  self.assertEqual(c.score_now,47)
  c.epoch+=1
  play('AJ7927',36,37,100,0)
  self.assertEqual(c.score_now,41)
