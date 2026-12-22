from pathlib import Path
import unittest,sys
from handrules import Context,Rebirth,simulate
own={'复生','容器扩张','金块增殖','数值膨胀'}
cards=list(zip(['2','4','Q','9'],'CDCS'))
class RebirthTests(unittest.TestCase):
 def test_available(self):
  c=Rebirth()
  for m,n in [(2,1),(6,2),(16,3),(25,4)]:self.assertEqual(c.observe(own,m,25,cards[:n]),'可用')
 def test_spent(self):
  c=Context()
  self.assertEqual(c.rebirth.observe(own,25,25,cards),'可用')
  for expected in ['未知','已用','已用']:
   self.assertEqual(c.rebirth.observe(own,27,27,cards+[('2','S')]),expected)
  c.visit(dict(slots='4',owned=list(own)))
  self.assertEqual(c.rebirth.observe(own,2,27,cards[:1]),'可用')
 def test_uncertain(self):
  for team,m in [(own,24),(own|{'虚张声势'},25)]:
   self.assertEqual(Rebirth().observe(team,m,25,cards),'未知')
  self.assertEqual(Rebirth().observe(own|{'命结'},25,25,cards),'叠加')
  self.assertEqual(Rebirth().observe(set(),25,25,cards),'无')
 def test_risk(self):
  deck=[('SDCH'.index(s),n,'',True) for n,s in cards]+[(0,n,'',False) for n in ['A','2','3','K']]
  for ready,expected in [({'复生'},50),(set(),100)]:
   rows,r,_,_=simulate(25,25,cards,own,deck,'普通',100,{},ready)
   self.assertEqual(r,expected)
  self.assertEqual(simulate(25,25,cards,own,None,'普通',100,{}, {'复生'})[1],-1)
 def test_normal(self):
  self.assertEqual(simulate(25,25,cards,own-{'复生'},None,'普通',100,{},set())[1],100)
if __name__=='__main__':unittest.main()
