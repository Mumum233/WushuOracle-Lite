import unittest
from unittest.mock import patch
import handrules, live, scouting


class BattleHints(unittest.TestCase):
 def test_duplicate_then_reread(self):
  c=live.Context()
  c.owned={'壮大','分支','变形'}
  c.choice['壮大']='C'
  cards=[(n,'C') for n in ('2','7','K','9')]
  deck=[(1,'4','',False),(1,'10','',False)]+[(2,n,'',False) for n in '2 6 7 7 9 9 9 J K'.split()]+[(2,'2','多彩',False)]
  c.deck=deck
  c.stopped=[False,True,True,True]
  def evaluate():
   with patch.object(handrules,'hand',return_value=cards):
    return c.evaluate(None,28,33,[10,26,21],[False]*3,75,False,'普通',[5,9,0,21])
  tip,line,info=evaluate()
  self.assertEqual(tip,'请打开自己的牌库')
  self.assertIn('对手 42',line)
  self.assertIn('梅花2有普通和多彩',info)
  for idx,expected in [(2,'5/7'),(11,'5/8')]:
   held=(idx,4,6,10)
   c.deck=[(i,n,'' if j in held else t,j in held) for j,(i,n,t,h) in enumerate(deck)]
   self.assertIn(expected,evaluate()[2])

 def test_engine(self):
  tags={'7的执着','7的引力','7的挽歌','7的解放'}
  self.assertEqual(scouting.infer(tags,None,True).text,'纯7已成型 · 7的解放 · 21翻倍')
  for tag in tags:
   self.assertNotIn('已成型',scouting.infer(tags-{tag},[(2,'7','',False)]*10).text)
  self.assertIn('已成型',scouting.infer({'壮大','变形','分支','集群'}).text)
  self.assertNotIn('已成型',scouting.infer({'壮大','变形','分支','复生'}).text)
