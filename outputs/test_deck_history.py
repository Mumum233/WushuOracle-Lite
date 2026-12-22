import unittest
from unittest.mock import patch
import numpy as np
import reminder,session15,handrules,shopguide,card_changes,live

class History(unittest.TestCase):
 def test_shop_reseat_history(self):
  r=reminder.Reminder()
  r.mode='battle'
  r.seat_ids=('01','02','03')
  r.round_number=3
  r.save_deck(0,[[0,'K','',True],[0,'K','黄金',False]],[[1,'Q','',False]])
  self.assertIn('Q弃',session15.deck_records(r)[0]['牌面'])
  for pos in (2,1):
   r.shop();r.shop()
   ids=['02','03']
   ids.insert(pos,'01')
   with patch('profile_reader.read_id',side_effect=ids):r.table(np.zeros((720,1280,3),np.uint8))
   r.seat_ids=tuple(ids)
   rows=session15.deck_records(r)
   self.assertEqual(rows[pos]['来源'],'上次·第3轮')
   self.assertEqual(rows[pos]['牌面'],'♠K K金  ♦Q')
   self.assertIsNone(r.archive[pos]['deck'])
   self.assertEqual(sum(map(bool,rows)),1)
  r.save_deck(1,[[0,'K','',False]],[])
  self.assertEqual(r.change['减少'],['♠K','♦Q'])
  r.__init__()
  self.assertFalse(any(session15.deck_records(r)))
 def test_duplicate_ids(self):
  r=reminder.Reminder()
  r.history['1']=reminder.snapshot([[0,'A','',True]],[],3)
  r.restore(('1','1',None))
  self.assertFalse(any(r.snapshots))
 def test_once(self):
  for n,cap,g in [(3,21,'命结'),(23,23,'复生')]:
   a=handrules.GuardUse()
   cards=[('10','S'),('9','C')]
   for _ in range(2):a.observe({'命结','复生'},19,21,cards,{})
   hand=cards+[('5' if g=='命结' else '4','H')]
   a.observe({'命结','复生'},n,cap,hand,{})
   self.assertFalse(a.spent)
   a.observe({'命结','复生'},n,cap,hand,{})
   self.assertEqual(a.spent,{g})
 def test_no_wild(self):
  own={'命结','复生','虚张声势'}
  self.assertLessEqual(shopguide.offer('附术变化',own,None,{})[0],0)
  c=live.Context()
  c.owned=own
  with patch.object(card_changes,'options',return_value=(['多彩'],0)),patch.object(card_changes,'quantities',return_value={}):
   self.assertEqual(card_changes.advise(c,np.zeros((720,1280,3),np.uint8),[('2','D')],'','爆牌','',{})[0],'放弃多彩')
