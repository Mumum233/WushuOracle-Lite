import sys, unittest
from unittest.mock import patch
import live


class BranchLock(unittest.TestCase):
 def visit(self,gold=1,slots=2,locked=None,critical=False,extra=()):
  live.panel.clear()
  c=live.context=live.Context()
  live.reminder=live.Reminder()
  c.owned={'变形','壮大',*extra}
  c.suits.recommended={'变形':'C','壮大':'C'}
  c.suit_totals=dict(S=1,D=2,C=6,H=1)
  c.build_deck=[('SDCH'.index(x[0]),x[1:],'',False) for x in 'S2 SK D4 D9 D10 C6 C7 C9 CJ H2'.split()]
  c.in_shop=True
  shelf=[('金块增殖',6),('集群',6),('分支',6),('梅花牌牌包',1),('花色变化',2)]
  with patch.object(sys,'argv',['live.py','--panel','--build-ui']),patch.object(live.advisor,'choose',return_value=(4,'测试')) as model:
   result=live.shop(dict(items=[(i,n,str(p),i==locked) for i,(n,p) in enumerate(shelf,1)],
     owned=list(c.owned),slots=str(slots),gold=str(gold),fee='1',hp=1 if critical else 7))
   if c.review_frame.get('锁定建议编号'):model.assert_not_called()
   return result

 def test_snapshot(self):
  result=self.visit()
  self.assertEqual(result[1:3],['优先锁定 3号 分支 6金','梅花6张，上限和额外分各+3'])
  self.assertIn('还差5金',live.context.shopinfo[2])
  self.assertIsNone(live.context.review_frame['优选编号'])
  self.assertIn('优先锁定',self.visit(gold=0)[1])
  self.assertTrue(self.visit(locked=3)[1].startswith('已锁 3号'))

 def test_exclusions(self):
  for kw in [dict(gold=6),dict(gold='?'),dict(slots=4),dict(slots='?'),dict(critical=True),
             dict(extra=['孤注一掷']),dict(extra=['分支']),dict(locked=2)]:
   with self.subTest(**kw):
    self.assertNotIn('优先锁定',self.visit(**kw)[1])
    self.assertIsNone(live.context.review_frame.get('锁定建议编号'))
