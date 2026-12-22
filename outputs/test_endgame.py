import sys,unittest
from pathlib import Path
import live,endgame,shopguide
from handrules import Context
import numpy as np
class Tests(unittest.TestCase):
 def test_stage(self):
  for hp,rivals,expected in [(10,[0,0,1],'赢可收官'),(3,[0,3,0],'决胜轮'),(3,[4,5,6],'输即出局'),(8,[0,0,9],'单挑'),(8,[3,None,0],''),(8,[3,3,1],'赢可收官')]:
   self.assertEqual(endgame.stage((hp,3),rivals),expected)
 def test_slots(self):
  for row in endgame.ROWS+[endgame.SHOP]:
   for n in range(11):
    im=np.full((720,1280,3),45,np.uint8)
    for x,y in row[:n]:im[y-4:y+5,x-5:x+6]=(10,95,220)
    self.assertEqual(endgame.hearts(im,row),n)
    im[:]=255
    self.assertIsNone(endgame.hearts(im,row))
 def test_positions(self):
  for i,(x,y) in enumerate(((601,541),(602,156),(345,333),(857,333))):
   im=np.zeros((720,1280,3),np.uint8)
   im[y:y+31,x:x+94]=(232,132,36)
   im[y+3:y+29,x+16:x+81]=endgame.stop_icon
   self.assertEqual(endgame.flags(im)[0],[i==j for j in range(4)])
 def test_shop(self):
  for mine,them in [(2,[9,8,7]),(9,[0,0,1]),(3,[0,0,1]),(7,[2,2,4])]:
   live.context=Context()
   live.context.last_table=(0,(mine,3),them)
   for cash in range(10):
    for fee in ('0','1','3'):
     s=dict(hp=mine,owned=[],gold=str(cash),slots='0',fee=fee,items=[[1,'金块增殖','1',False],[2,'数值膨胀','6',False]])
     live.panel.clear()
     r=live.shop(s)
     self.assertTrue(live.context.end_shop)
     self.assertFalse(any(t in r[1] for t in ('攒','锁','金块增殖','存钱')))
     if cash>=6:self.assertIn('数值膨胀',r[1])
 def test_reset(self):
  c=Context()
  c.last_table=(0,(10,3),(0,0,1))
  c.epoch=1
  self.assertFalse(endgame.market(c,{'hp':10}))
  self.assertIn('攒钱',shopguide.refresh(2,'1',False,set(),[],'0'))
if __name__=='__main__':unittest.main()
