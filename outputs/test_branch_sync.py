import unittest
from unittest.mock import patch
from handrules import Context


class BranchSync(unittest.TestCase):
 def setUp(self):
  self.c=c=Context()
  c.owned={'分支','壮大','变形','积累'}
  c.deck=[(2,n,'',False) for n in 'AJ7927246999']

 def play(self,ranks,points,bonus):
  with patch('handrules.hand',return_value=[(n,'C') for n in ranks]):
   self.c.evaluate(None,points,31+len(ranks),[12,30,21],[False]*3,-1,False,'普通',[bonus,8,0,21])
  return self.c.score_now

 def test_next_round(self):
  c=self.c
  for i,(points,bonus,expected) in enumerate([(11,6,17),(21,7,28),(28,8,36),(27,0,36),(29,10,39),(36,0,47)],1):
   self.assertEqual(self.play('AJ7927'[:i],points,bonus),expected)
  self.assertEqual(c.suits.for_build(c)['分支'],'C')
  self.assertNotIn('分支',c.choice)
  c.visit(dict(owned=list(c.owned),slots='4'))
  c.deck=[(2,n,'',False) for n in 'AJ792724']+[(1,'4','',False)]*4
  self.assertEqual(self.play('A',11,0),15)
  c.choice['分支']='D'
  self.assertEqual(self.play('A',11,0),13)
  c.visit(dict(owned=[],slots='0'))
  c.visit(dict(owned=[],slots='0'))
  self.assertIsNone(c.suits.branch_suit(c))

 def test_repeat_and_tie(self):
  c=self.c
  for _ in range(4):self.play('A',11,6)
  self.assertIsNone(c.suits.branch_suit(c))
  c.deck=c.deck[:6]+[(1,'4','',False)]*6
  self.play('A',11,3)
  self.play('AJ',21,4)
  self.assertIsNone(c.suits.branch_suit(c))

 def test_fade(self):
  c=self.c
  c.owned.remove('分支')
  for mark in ('C','C',None):c.suits.selection(c.owned,'红桃',mark,set())
  c.visit(dict(owned=list(c.owned|{'分支'}),slots='4'))
  self.assertEqual(c.choice['分支'],'C')
