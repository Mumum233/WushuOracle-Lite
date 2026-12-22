"""Seat attribution and profile safety checks, without screenshots or network."""
from pathlib import Path
import sys,unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
import profile_reader as pr
from reminder import Reminder

class Identity(unittest.TestCase):
    ids=('0981','7654','5678')
    scores=(.939,.950,.604)
    active=[0,0,0]

    def test_same_artwork(self):
        for seat in (0,1):
            self.assertEqual(pr.identify(self.ids[seat],self.ids,self.scores,self.active),seat)

    def test_duplicate_number(self):
        self.assertIsNone(pr.identify('0981',('0981','0981','5678'),self.scores,self.active))

    def test_missing_number(self):
        self.assertIsNone(pr.identify(None,self.ids,self.scores,self.active))
        self.assertIsNone(pr.identify('7654',(None,)*3,self.scores,self.active))

    def test_conflict(self):
        self.assertIsNone(pr.identify('5678',self.ids,self.scores,self.active))
        self.assertIsNone(pr.identify('1234',self.ids,(.89,.32,.19),self.active))

    def test_eliminated(self):
        self.assertIsNone(pr.identify('0981',self.ids,self.scores,[2,0,0]))

    def test_clear_portrait_fallback(self):
        self.assertEqual(pr.identify(None,(None,)*3,(.40,.5,.91),self.active),2)

    def test_digits(self):
        strip=np.ones((17,120),np.uint8)*240
        for text,confidence,result in [('显示名#0981',.99,'0981'),('名字 # 7000',.98,'7000'),
                                        ('#5678',.4,None),('0981',.99,None),('#987',1,None),
                                        ('#11111',1,None),('#1234#9876',1,None)]:
            with patch.object(pr.ocr,'checked',return_value=(text,confidence)):
                self.assertEqual(pr.read_id(strip),result)

    def test_round_boundary(self):
        r=Reminder()
        r.table(np.zeros((720,1280,3),np.uint8))
        r.seat_ids=self.ids
        r.shop()
        r.shop()
        self.assertFalse(r.faces)
        self.assertFalse(r.nameplates)
        self.assertIsNone(r.seat_ids)

    def test_ocr_unavailable(self):
        with patch.object(pr.ocr,'checked',return_value=('',0)):
            self.assertIsNone(pr.read_id(np.full((20,90),255,np.uint8)))

if __name__=='__main__':unittest.main()
