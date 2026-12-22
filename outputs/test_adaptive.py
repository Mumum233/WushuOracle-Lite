"""Local scenarios. No game input, API calls or actual session files."""
import sys,unittest, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_decision import deck, store
import live, planner, session15, adaptive, opening, scouting, rules, builds, strategy
import numpy as np

def cards(ranks):
    return [[i%4,n,'',False] for i,n in enumerate(ranks)]

class Opening(unittest.TestCase):
    def test_soft_and_stop(self):
        self.assertEqual(opening.estimate(cards('AK'),set(),{}),21)
        self.assertEqual(opening.estimate(cards('AA9'),set(),{}),21)
        self.assertEqual(opening.estimate(cards('777'),{'7的解放'},{}),42)
        self.assertEqual(opening.estimate(cards('JQK'),{'三位魔王'},{}),20)
        self.assertEqual(opening.estimate(cards('JQK'),{'三位魔王','列王'},{}),66)
        self.assertEqual(opening.estimate(cards('JQK'),{'三位魔王','虚张声势'},{}),66)

    def test_no_future_peek(self):
        # At 18 the choice to take 3 or K is unknown, so stopping beats 10.5.
        # 99, 9K, 93, 3K each get their optimal conditional continuation.
        self.assertAlmostEqual(opening.estimate(cards('993K'),set(),{}),(18+2*19+2*12+13)/6)

    def test_fresh_deck_and_price(self):
        d=deck()
        a=opening.estimate(d,set(),{})
        for card in d:card[-1]=True
        self.assertAlmostEqual(opening.estimate(d[::-1],{'数值膨胀'},{}),a+3)
        self.assertEqual(opening.estimate(d,{'容器扩张'},{},25),opening.estimate(d,set(),{},25))
        self.assertGreater(opening.estimate(d,{'分支'},{'分支':'H'}),a)

    def test_unknown_is_not_a_draw_distribution(self):
        for tag in ('多彩','回溯'):
            d=deck()
            d[1][2]=tag
            self.assertIsNone(opening.estimate(d,set(),{}))
        for tags in ({'分支'},{'一即为三'},{'换血','夺城'},{'命结','复生'},{'裁军'}):
            self.assertIsNone(opening.estimate(deck(),tags,{}))
        self.assertIsNone(opening.estimate([],set(),{}))

    def test_king_prerequisites(self):
        d=cards('JQKJQK5A24')
        self.assertIn('30',opening.portrait(set(),d))
        self.assertIn('缺提纯',opening.portrait({'列王'},d))
        self.assertIn('缺K',opening.portrait({'列王','联姻'},cards('JQJQJQJQJQ')))
        self.assertIn('太散',opening.portrait({'列王','联姻'},cards('JQK2345678')))
        self.assertIn('槽位不足',opening.portrait({'数值膨胀','传承','容器扩张'},d))
        self.assertFalse(opening.portrait({'列王','联姻'},d))
        self.assertFalse(opening.portrait({'虚张声势','联姻'},d,46))
        self.assertTrue(opening.portrait({'虚张声势','联姻'},d,44))

class Transition(unittest.TestCase):
    def setUp(self):
        self.args=patch.object(sys,'argv',['live.py','--panel','--coach','--strategy','--build-ui'])
        self.args.start()
        self.addCleanup(self.args.stop)
        self.c=live.context=live.Context()
        self.r=live.reminder=live.Reminder()
        live.advisor=planner.Advisor(False)
        self.r.mode='battle'
        self.c.deck=deck()
        live.strategist=strategy.Strategy()

    def shop(self,*names,gold=6,fee=0,times=2,own=None,life=9):
        c=self.c
        s=store(*[(v,3) if isinstance(v,str) else v for v in names],gold=gold,fee=fee,
                own=own if own is not None else c.owned)
        s['hp']=life
        for _ in range(times):
            live.panel.clear()
            result=live.shop(s)
        return result

    def test_midgame_join_is_not_opening(self):
        s=store(('金块增殖',3),('容器扩张',3),fee=1)
        s['first_shop']=False
        live.shop(s)
        self.assertFalse(self.c.book.plan.opening)

    def test_partly_read_faces(self):
        self.assertIn('未读全',opening.portrait({'列王','联姻'},cards('JQKJQK???')))

    def test_opening_support_before_king(self):
        c=self.c
        c.deck=cards('JQKJQK5A24')
        result=self.shop('三位魔王','列王','联姻')
        self.assertIn('列王',result[1])
        self.assertNotIn('三位魔王',' '.join(c.build_ui[1:3]))
        self.assertIn('30',c.build_ui[3])
        result=self.shop('三位魔王','联姻','传承',own=['列王'])
        self.assertIn('联姻',result[1])
        self.assertNotIn('三位魔王',' '.join(c.build_ui[1:3]))
        result=self.shop('三位魔王','传承','授勋',own=['列王','联姻'])
        self.assertIn('三位魔王',result[1])
        self.assertFalse(set(c.build_ui[1].split())&set(c.build_ui[2].split()))

    def test_already_bought_king(self):
        self.c.deck=cards('JQKJQK5A24')
        result=self.shop('虚张声势','授勋','复生',own=['三位魔王'])
        self.assertIn('虚张声势',result[1])
        self.assertIn('30',result[2])

    def test_unprepared_king_not_model_option_or_lock(self):
        self.c.deck=cards('JQK2345678')
        with patch.object(live.advisor,'choose',return_value=(1,'模拟')) as vote:
            result=self.shop('三位魔王','联姻','容器扩张')
            self.assertNotIn('三位魔王',result[1])
            self.assertNotIn('三位魔王',[a[2] for a in vote.call_args.args[0]])
        self.assertNotIn('锁',self.shop('三位魔王',gold=2)[1])

    def test_last_slot_no_more_unbacked_flush(self):
        self.c.deck=cards(['5','K','2','Q','3','10','3','4','5','10'])
        for i,v in enumerate(self.c.deck):v[0]=min(3,i//2)
        self.c.owned={'复生','容器扩张','金块增殖'}
        result=self.shop('壮大','虚张声势','数值膨胀',('红桃牌牌包',1),('花色变化',2),gold=20)
        self.assertIn('虚张声势',result[1])
        self.assertNotIn('红桃',self.c.shopinfo[2])
        self.assertEqual(self.c.book.plan.preview.route,'爆牌')

    def test_unseen_deck_only_hand(self):
        self.c.deck=None
        self.c.hand_sample=cards('JQK')
        result=self.shop('三位魔王','传承','授勋',own=['列王'])
        self.assertNotIn('三位魔王',result[1])
        self.assertFalse(self.c.book.plan.values)

    def test_no_spending_into_missed_slots(self):
        self.c.owned={'变形'}
        self.shop('汇聚','同化','三位魔王')
        self.shop('汇聚','末位之金','同化',fee=1)
        result=self.shop('末位之金','同化','精英化',fee=1)
        self.assertIn('不再追刷',result[1])
        self.assertEqual(self.c.book.misses,3)
        result=self.shop('分支','壮大','汇聚',fee=1)
        self.assertIn('分支',result[1])
        self.assertFalse(self.c.book.misses)

    def test_distinct_shelves_only(self):
        c=self.c
        items=['联姻','数值膨胀','忌惮']
        self.shop(*items,times=15)
        self.assertEqual(c.book.misses,1)
        self.shop('联姻',('数值膨胀',1),fee=1)
        self.shop('联姻','数值膨胀',fee=1)
        self.shop('?','7的解放')
        self.shop('虚张声势','复生',times=1)
        self.shop('联姻','数值膨胀',fee=1)
        self.assertEqual(c.book.misses,1)
        self.shop('7的膨胀','壮大',fee=1)
        self.assertEqual(c.book.misses,2)
        self.shop('分支','复生',fee=1)
        self.assertEqual(c.book.misses,0)

    def test_bridge_and_confirmed_switch(self):
        self.c.owned={'变形'}
        self.assertIn('免费刷新',self.shop('联姻','三位魔王','7的解放')[1])
        self.assertIn('容器扩张',self.shop('容器扩张','7的执着','双生子',fee=1)[1])
        result=self.shop('虚张声势','复生','夺城',gold=4,fee=2)
        self.assertIn('虚张声势',result[1])
        self.assertIn('3排没出分支',result[2])
        self.assertIn('可转快速冲分',result[2])
        self.assertEqual(adaptive.current(self.c).label,'红桃同花')
        self.shop('复生','夺城',own=['变形','虚张声势'],gold=1,fee=2)
        self.assertEqual(adaptive.current(self.c).label,'快速冲分')
        self.assertEqual(self.c.book.misses,0)
        self.assertEqual(self.c.book.plan.targets[0],'歌利亚')
        self.c.in_shop=False
        self.shop('夺城','数值膨胀')
        self.assertEqual(adaptive.current(self.c).label,'快速冲分')
        self.shop('金块增殖','数值膨胀',own=[])
        self.assertFalse(self.c.book.route)
        self.assertFalse(self.c.book.misses)

    def test_affordability_changes_choice(self):
        early=self.shop('数值膨胀','联姻','忌惮')
        self.assertIn('免费刷新',early[1])
        self.assertIn('数值膨胀',self.shop('数值膨胀','联姻','忌惮',gold=3,fee=1)[1])
        self.assertNotIn('买',self.shop('数值膨胀','联姻','忌惮',gold=0,fee=1)[1].split('，')[0])
        self.assertIn('核对',self.shop(('数值膨胀','?'),'汇聚',gold=3,fee=1)[1])

    def test_two_invested_slots(self):
        self.c.owned={'分支','变形'}
        self.shop('虚张声势','复生','数值膨胀',fee=2,gold=4)
        self.assertEqual(self.c.book.plan.preview.route,'同花')
        self.assertFalse(self.c.book.pending)

    def test_pair_pricing(self):
        result=self.shop('7的挽歌','7的解放','7的引力')
        self.assertIn('挽歌',result[1])
        self.assertIn('核对7的解放',self.c.shopinfo[2])
        result=self.shop(('7的解放',6),'7的引力',own=['7的挽歌'],gold=3)
        self.assertNotIn('买 1号',result[1])

    def test_pressure_and_life(self):
        self.assertIn('金块增殖',self.shop('金块增殖','容器扩张',fee=1)[1])
        self.r.archive[0]['owned']={'7的挽歌','7的解放'}
        self.assertIn('容器扩张',self.shop('金块增殖','容器扩张',fee=1)[1])
        self.r.eliminated[0]=2
        self.assertIn('金块增殖',self.shop('金块增殖','容器扩张',fee=1)[1])
        self.c.last_table=(0,(6,3),(9,9,9))
        self.assertIn('容器扩张',self.shop('金块增殖','容器扩张',life=5)[1])

    def test_json_all_three(self):
        tags=({'7的解放','7的挽歌'},{'联姻','列王'},{'虚张声势','歌利亚'})
        for i,names in enumerate(tags):
            self.r.archive[i]['owned']=names
            self.r.archive[i]['deck']=[[3,'2','',False]]*10
        self.shop('数值膨胀','容器扩张')
        with tempfile.TemporaryDirectory() as folder:
            sess=session15.Session(['--session','offline'])
            sess.status=Path(folder)/'status.json'
            sess.publish(self.c,self.r)
            data=session15.load(sess.status)
            self.assertEqual(len(data['directions']),4)
            for i,k in enumerate(('纯7','肖像','快速冲分'),1):
                self.assertIn(k,data['directions'][i])
                self.assertNotIn('同花',data['directions'][i])
            self.r.eliminated[1]=2
            sess.publish(self.c,self.r)
            self.assertEqual(session15.load(sess.status)['directions'][2],'已淘汰')

    def test_reseat_on_confirmed_id_only(self):
        r=self.r
        r.seat_ids=('0001','0002','0003')
        r.archive[0]['owned']={'列王'}
        r.archive[1]['owned']={'7的解放'}
        r.archive[0]['deck']=deck()
        r.shop();r.shop()
        with patch('profile_reader.read_id',side_effect=['0002',None,'0001']):
            r.table(np.zeros((720,1280,3),np.uint8))
        self.assertEqual([a['owned'] for a in r.archive],[{'7的解放'},set(),{'列王'}])
        self.assertTrue(all(a['deck'] is None for a in r.archive))
        self.assertIsNotNone(r.previous_decks[2])

    def test_support_is_not_a_seven_build(self):
        right={'7的挽歌','容器扩张','数值膨胀','金块增殖'}
        self.assertEqual(scouting.infer(right).label,'倾向通用加分')
        self.assertEqual(scouting.infer({'永续支票'}).label,'未定')
        self.assertEqual(scouting.infer({'昭示奔放','分支'},[[3,'4','',False]]*8).label,'倾向梅花同花')

    def test_blessings_over_cards(self):
        misleading=[[3,'7','',True]]*10
        for tags in (set(),{'金块增殖','容器扩张'},{'复生'},{'7的挽歌'}):
            read=scouting.infer(tags,misleading)
            self.assertEqual(read.label,'未定')
            self.assertFalse(read.pressure)
        self.assertEqual(scouting.infer({'列王','联姻'},misleading).label,'倾向肖像')
        self.assertEqual(scouting.infer({'三位魔王'},misleading).label,'可能肖像')
        self.assertIn('配套待定',scouting.infer({'三位魔王'},misleading).basis)
        self.assertFalse(scouting.infer({'列王','分支'}).strong)

if __name__=='__main__':unittest.main()
