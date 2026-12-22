"""Shared scoring, confidence and record-panel invariants."""
import unittest
from unittest.mock import patch
import handrules as h
import opponents
import session15
import live
import rules


class TableScoring(unittest.TestCase):
    def test_spades_and_neighbor_score(self):
        cards=list(zip('55J6','SSSS'))
        own={'变形','昭示哀悼','积累','黑色幽默'}
        for printed in (0,7):
            self.assertEqual(h.tally(own,26,29,cards,printed)[0],33)
        self.assertEqual(h.tally(own,26,29,cards,9)[0],35)
        self.assertEqual(h.outcome(26,0,'4',29,own,0,cards,'S')[1],30)
        self.assertEqual(h.outcome(26,0,'4',29,own,0,cards,'H')[1],29)

    def test_settlement_without_visible_bonus(self):
        tags={'积累','昭示赤诚','孤注一掷','变形'}
        cards=[('A','H'),('10','D'),('5','D')]
        for printed in (0,6,8):
            self.assertEqual(h.tally(tags,26,29,cards,printed)[:2],(34,0))
        self.assertEqual(h.tally(tags,26,29,cards,0,ordered=False)[0],33)

    def test_once_only_and_no_guessing(self):
        self.assertEqual(h.tally({'三位魔王','联姻'},30,33,list(zip('JQK','SSD')),2)[0],71)
        self.assertEqual(h.tally({'7的解放'},21,23,[],1)[0],43)
        self.assertEqual(h.tally({'集群'},19,22,[('5','S')],2)[0],21)
        self.assertEqual(h.tally({'集群'},10,22,[('5','S'),('5','?')],0)[0],10)
        self.assertEqual(h.tally({'集群'},10,22,[('5','S'),('5','S')],0)[0],16)

    def test_no_rolling_between_rounds(self):
        c=h.Context()
        clear=[('5','S'),('5','C')]
        masked=[('5','S'),('5','?')]
        h.remember_faces(c,0,clear,10)
        self.assertEqual(h.remember_faces(c,0,masked,10),clear)
        self.assertEqual(h.remember_faces(c,1,masked,10),masked)
        self.assertEqual(h.remember_faces(c,0,masked,20),masked)
        c.visit({'slots':'0','owned':[]})
        self.assertFalse(c.face_cache)
        self.assertEqual(h.remember_faces(c,0,masked,10),masked)

    def test_score_does_not_replace_seen_faces(self):
        self.assertFalse(opponents.snapshot_agrees([('10','D')],[('K','D')]))
        self.assertTrue(opponents.snapshot_agrees([('10','D')],[('10','?')]))
        self.assertFalse(opponents.snapshot_agrees([('2','S')],[('2','S'),('2','S')]))

    def test_blind_bust_not_in_decision(self):
        c=h.Context()
        c.rival_caps=[29,33,28]
        c.rival_hp=[2,8,2]
        seen=[[('A','H'),('10','D'),('5','D')],list(zip('8J35','CSCS')),list(zip('QKK','SCD'))]
        archive=[{'deck':None,'owned':tags} for tags in ({'孤注一掷','昭示赤诚','积累'},set(),{'联姻'})]
        with patch('opponents.read_faces',side_effect=seen):
            rows=opponents.describe(None,c,archive,[26,26,30],[False,False,True],[7,0,1,0])
        self.assertEqual([row['估分'] for row in rows],[34,27,None])
        self.assertIn('已爆牌',session15._points(rows[2]))

    def test_risk_requires_real_cards(self):
        c=h.Context()
        c.owned={'黑色幽默','积累','变形','昭示哀悼'}
        cards=list(zip('55J6','SSSS'))
        c.build_deck=[[0,n,'',False] for n in '55J6A232458']
        with patch('handrules.hand',return_value=cards):
            result=c.evaluate(None,26,29,[26,26,30],[False,False,True],43,False,'普通',[7,8,1,0])
            self.assertIn('至多43%',result[2])
            self.assertEqual(c.turn_facts['剩余牌'],[])
            c.deck=c.build_deck
            result=c.evaluate(None,26,29,[26,26,30],[False,False,True],43,False,'普通',[7,8,1,0])
            self.assertIn('29%(2/7)',result[2])
            self.assertEqual(c.turn_facts['对手最高估分'],34)
