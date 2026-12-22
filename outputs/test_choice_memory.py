"""No screen, live session, network or user data needed."""
from pathlib import Path
from unittest.mock import patch
import sys, unittest
import cv2 as cv, numpy as np
import rules, builds, planner, live, shopguide, session15, suit_memory, card_changes
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_decision import store, deck, play, sethand


def screen(suits):
    image=np.full((720,1280,3),30,np.uint8)
    image[92:120,600:707]=shopguide.T['select'][:,:,None]
    for i,s in enumerate(suits):
        x=345+i*230
        cv.rectangle(image,(x-8,205),(x+163,439),(0,225,255),6)
        image[212:433,x:x+157]=255
        image[290:339,x+65:x+110]=shopguide.T[s][:,:,None]
    return image


class ChoiceMemory(unittest.TestCase):
    def setUp(self):
        self.c=c=live.Context()
        c.deck=deck()
        c.visit(store(own=['变形']))

    def choose(self,suits,name='分支'):
        c=self.c
        before=c.effective()
        for mark in suits:
            row=shopguide.selection(screen(mark),c)
            self.assertIn('建议选',row[0])
        c.visit(store(own=before|{name}))

    def test_four_marks(self):
        for s in rules.SUIT:
            self.assertEqual(suit_memory.marked_suit(screen(s),shopguide.symbols),s)
        self.assertIsNone(suit_memory.marked_suit(screen('DH'),shopguide.symbols))
        self.assertIsNone(suit_memory.marked_suit(screen(''),shopguide.symbols))

    def test_last_stable_mark_overrides_recommendation(self):
        self.choose(['H','H','C','C'])
        self.assertEqual(self.c.choice,{'分支':'C'})
        self.assertEqual(self.c.suits.recommended,{'分支':'H'})
        self.assertEqual(self.c.suits.for_build(self.c),{'分支':'C'})
        self.assertEqual(rules.opening(self.c.effective(),self.c.shopdeck,self.c.choice),1)

    def test_multiple_blessings(self):
        self.choose(['H','H'])
        self.choose(['D','D'],'壮大')
        self.assertEqual(self.c.choice,{'分支':'H','壮大':'D'})
        self.assertEqual(rules.limit_delta(self.c.effective(),[],'2','D',self.c.choice),1)
        self.assertEqual(rules.limit_delta(self.c.effective(),[],'2','H',self.c.choice),0)
        self.c.visit(store())
        self.c.visit(store())
        self.assertEqual((self.c.choice,self.c.suits.recommended,self.c.suits.observed),({},{},{}))

    def test_unconfirmed(self):
        self.choose(['C','S'])
        self.assertFalse(self.c.choice)
        self.assertEqual(self.c.suits.for_build(self.c),{'分支':'H'})
        self.assertEqual(rules.opening(self.c.effective(),self.c.shopdeck,self.c.choice),0)
        self.assertIn('曾建议红桃',self.c.suits.note(self.c))

    def test_ambiguous_purchase(self):
        for _ in range(2):shopguide.selection(screen('C'),self.c)
        self.c.visit(store(own=['变形','分支','壮大']))
        self.assertFalse(self.c.choice)
        self.assertFalse(self.c.suits.recommended)

    def test_corrections(self):
        c=self.c
        self.choose(['S','S'])
        session=session15.Session(['--session','unit'])
        for i,(entry,expected) in enumerate([({},'S'),({'分支':'D'},'D'),({},'S')]):
            with patch.object(session15,'load',return_value=dict(revision=i,epoch=0,choice=entry)):
                session.sync(c)
            self.assertEqual(c.choice,{'分支':expected})

    def test_no_mark_considers_every_suit(self):
        self.choose(['',''],'壮大')
        hand=sethand(self.c,['K','9'],['3','2','5'])
        lines=play(self.c,hand,19,21,20,67)
        self.assertIn('33～67%',lines[2])
        self.assertNotIn('核对指定花色',str(lines))
        self.assertFalse(self.c.turn_facts['选色'])
        self.assertEqual(self.c.turn_facts['曾推荐花色'],{'壮大':'H'})
        self.c.choice['壮大']='D'
        lines=play(self.c,hand,19,21,20,67)
        self.assertEqual(self.c.turn_facts['计祝福后超限率'],33)
        self.assertEqual(self.c.turn_facts['风险范围'],None)

    def test_offers(self):
        own=self.c.effective()
        self.assertNotIn('汇聚',builds.assess(own,deck(),{}).cores)
        for price in (1,3,6):
            for urgent in (False,True):
                score,_=planner.shelf_rank('汇聚',own,deck(),{},urgent,'1','0',price,[])
                self.assertLessEqual(score,0)
        self.assertEqual(rules.limit_delta({'汇聚'},[],'5','H',{'汇聚':'H'}),0)
        self.assertEqual(rules.economy({'汇聚'},[],'5','H',{'汇聚':'H'}),0)

    def test_mixed_effects(self):
        cards=[('3','H'),('K','D'),('8','D'),('4','H'),('5','H'),('8','H'),('A','H')]
        names=('变为7点','回溯','变为梅花','王国')
        for i in range(4):
            with patch.object(card_changes,'options',return_value=(names,i)),patch.object(card_changes,'quantities',return_value={}):
                for route,expected in [('同花','回溯给♦K'),('纯7','变为7点')]:
                    result=card_changes.advise(self.c,screen(''),cards,'',route,'红桃',{})
                    self.assertIn(expected,result[0])
                result=card_changes.advise(self.c,screen(''),cards,'','同花','梅花',{'分支':'C'})
                self.assertIn('变为梅花',result[0])

    def test_known_rows_show_four_seats(self):
        c=self.c
        c.turn_facts={'手牌':['H7','D8']}
        c.build_deck=deck()
        c.opponents=[
            {'位置':'上家','可见部分':['SQ'],'祝福':['分支']},
            {'位置':'左家','手牌快照':['H6'],'祝福':['永续支票']},
        ]
        tracker=type('Tracker',(),{'archive':[
            {'owned':{'分支'},'deck':None},
            {'owned':{'永续支票'},'deck':None},
            {'owned':set(),'deck':None},
        ]})()
        rows=session15._known_rows(c,tracker)
        self.assertEqual(len(rows),4)
        self.assertIn('自己 | 手牌 ♥7 ♦8',rows[0])
        self.assertIn('上家 | 手牌 ♠Q',rows[1])
        self.assertIn('左家 | 手牌 ♥6',rows[2])
        self.assertIn('右家 | 手牌 未记录',rows[3])

if __name__=='__main__':unittest.main()
