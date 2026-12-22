"""Offline tests against the source modules. No credentials are used."""
import sys, time, os, unittest, threading, json
from pathlib import Path
from unittest.mock import patch
from http.server import HTTPServer,BaseHTTPRequestHandler

ROOT=Path(__file__).resolve().parents[1]
import live, rules, builds, handrules, planner, strategy, tactics, shopguide

def deck(main=3):
    return [[(i+main-3)%4,r,'',False] for i,r in enumerate(['5','2','3','3'])] + [
            [(i+main-3)%4,r,'',False] for i,r in enumerate(['K','Q','10','4'])] + [[main,'5','',False],[main,'10','',False]]

def store(*items,gold=6,own=(),slots=None,fee=0):
    return dict(gold=str(gold),fee=str(fee),owned=list(own),slots=str(len(set(own)-rules.EXTRA) if slots is None else slots),
                items=[[i,n,str(p),False] for i,(n,p) in enumerate(items,1)])

def play(c,hand,me,cap,opp,base=-1,back='普通',preview=False):
    with patch('handrules.hand',return_value=hand):
        return c.evaluate(None,me,cap,[opp,None,None],[False,True,True],base,preview,back,[0]*4)

def sethand(c,now,later):
    c.deck=[(3,n,'',True) for n in now]+[(1,n,'',False) for n in later]
    return [(n,'H') for n in now]

class Decisions(unittest.TestCase):
    def setUp(self):
        self.c=live.context=live.Context()
        live.reminder=live.Reminder()
        live.advisor=planner.Advisor(False)
        live.strategist=strategy.Strategy()
        live.panel.clear()
        self.args=patch.object(sys,'argv',['live.py','--panel','--coach','--strategy','--build-ui'])
        self.args.start()
        self.addCleanup(self.args.stop)

    def test_first_shop_without_deck(self):
        result=live.shop(store(('忌惮',3),('联姻',3),('数值膨胀',3)))
        self.assertIn('先看牌库',result[1])
        self.assertIn('3号 数值膨胀',result[1])

    def test_four_suits(self):
        for i,name in enumerate(builds.SUITS):
            c=live.context=live.Context()
            c.deck=deck(i)
            s=store(('忌惮',3),('联姻',3),('数值膨胀',3))
            self.assertIn('免费刷新',live.shop(s)[1])
            self.assertIn(name+'同花',c.build_ui[0])
            self.assertIn(name+'同花',strategy.plans(set(),c.evidence(),{},0,False,False)[1][0][0])
            self.assertIn(name,live.shop(store(('容器扩张',1),(name+'牌牌包',1)))[1])
            self.assertIn('分支',live.shop(store(('容器扩张',1),('分支',3)))[1])

    def test_critical_override(self):
        self.c.deck=deck()
        self.c.critical=True
        self.assertIn('数值膨胀',live.shop(store(('数值膨胀',3),('金块增殖',1)))[1])

    def test_roles(self):
        for own,role in [({'忌惮','双生子'},'多抽'),({'簇拥','末位之金'},'手牌数量'),
                         ({'兵源完备','消耗战'},'扩军'),({'7的解放'},'纯7'),({'三位魔王'},'肖像'),
                         ({'复生','虚张声势'},'爆牌'),({'歌利亚','夺城'},'快速冲分')]:
            self.assertEqual(builds.assess(own,deck(),{}).route,role)
            self.assertEqual(strategy.plans(own,deck(),{},2,False,False)[0],role)
            self.assertEqual(shopguide.build(own,deck(),{})[0],role)
        self.assertNotEqual(builds.assess({'复生'},None,{}).route,'爆牌')

    def test_reread_and_reset(self):
        self.c.deck=deck()
        s=store(('金块增殖',3),own=('容器扩张',))
        live.shop(s)
        self.c.in_shop=False
        live.shop(s)
        self.assertEqual(self.c.build_ui[0],'红桃同花')
        self.assertIsNone(self.c.deck)
        self.c.deck=deck(1)
        live.shop(s)
        self.assertEqual(self.c.build_ui[0],'方片同花')
        live.shop(store())
        live.shop(store())
        self.assertIsNone(self.c.evidence())

    def test_hand_only(self):
        play(self.c,[('3','H'),('5','H'),('6','H')],14,21,18,0)
        self.assertIn('留槽',live.shop(store(('数值膨胀',1)))[2])
        self.assertIsNone(self.c.deck)

    def test_manual_suit_beats_count(self):
        self.c.choice={'汇聚':'C'}
        self.c.deck=deck()
        s=store(('红桃牌牌包',1),('梅花牌牌包',1),('昭示赤诚',1),own=['汇聚'])
        self.assertIn('梅花',live.shop(s)[1])
        self.assertEqual(self.c.build_ui[0],'梅花同花')

    def test_suit_tie(self):
        self.assertEqual(builds.assess(set(),deck()[:8],{}).route,'未定')

    def test_safe_behind(self):
        hand=sethand(self.c,['10','9'],['2','2'])
        a=play(self.c,hand,19,21,26,0)
        self.assertIn('抽牌',a[0])
        self.assertIn('超限0%(0/2)',a[2])
        self.assertIn('抽牌',play(live.Context(),hand,19,21,26,0)[0])

    def test_ace_at_cap(self):
        hand=sethand(self.c,['A','10'],['2','5'])
        self.assertIn('抽牌',play(self.c,hand,21,21,24,0)[0])

    def test_do_not_destroy_settlement(self):
        for own,ranks,score,expect in [({'三位魔王'},['J','K','Q'],30,66),({'7的解放'},['7']*3,21,42)]:
            c=live.Context()
            c.owned=own
            hand=sethand(c,ranks,['2','5'])
            a=play(c,hand,score,40,35,0)
            self.assertIn('停牌',a[0])
            self.assertEqual(c.score_now,expect)

    def test_protection(self):
        c=self.c
        c.owned={'暴君'}
        hand=sethand(c,['10','10'],['10','J','Q'])
        a=play(c,hand,20,21,28,100)
        self.assertIn('保护',a[0])
        self.assertIn('超限0%',a[2])
        self.assertIn('救回3张',c.detail)

    def test_uncertain_overlap(self):
        self.c.owned={'暴君','复生'}
        hand=sethand(self.c,['10','10'],['3','J'])
        a=play(self.c,hand,20,21,28,100)
        self.assertIn('核对保护',a[0])

    def test_no_snapshot_no_fake_percent(self):
        self.c.owned={'虚张声势'}
        a=play(self.c,[('K','H'),('3','D'),('10','H')],23,35,36,0)
        self.assertIn('未知',a[2])
        self.assertNotIn('超限0%',a[2])

    def test_mismatch(self):
        hand=sethand(self.c,['9','10'],['K','J'])
        a=play(self.c,hand,19,21,24,0)
        self.assertEqual(self.c.turn_facts['计祝福后超限率'],-1)
        self.assertIn('重读',self.c.detail)

    def test_kingdom_back_and_duplicates(self):
        hand=sethand(self.c,['9','10'],['K'])
        self.c.deck.extend([(1,'5','王国',False)]*2)
        a=play(self.c,hand,19,21,24,100,'王国')
        self.assertIn('超限0%(0/2)',a[2])
        self.assertIn('上限24',a[2])

    def test_intentional_bust_only_if_losing_and_survivable(self):
        c=self.c
        c.owned={'复生','虚张声势','数值膨胀','容器扩张'}
        hand=sethand(c,['K','3','10','5'],['2','Q','3','4','5','10'])
        c.hp=(7,3)
        self.assertIn('停牌',play(c,hand,28,30,36,83)[0])
        c.stopped[1]=True
        self.assertIn('仅为复生',play(c,hand,28,30,36,83)[0])
        c.hp=(3,3)
        c.critical=True
        self.assertIn('停牌',play(c,hand,28,30,36,83)[0])
        c.hp=(7,3)
        c.critical=False
        self.assertIn('停牌',play(c,hand,28,30,26,83)[0])
        c.rebirth.spent=True
        self.assertIn('停牌',play(c,hand,28,30,36,83)[0])

    def test_safe_without_deck_with_protection(self):
        self.c.owned={'复生'}
        a=play(self.c,[('9','H'),('10','D')],19,21,23,0)
        self.assertIn('抽牌',a[0])
        self.assertEqual(self.c.turn_facts['计祝福后超限率'],0)

    def test_gold_enchant(self):
        hand=sethand(self.c,['7','10'],[])
        self.c.deck.append((0,'2','黄金',False))
        play(self.c,hand,17,21,19,0,'黄金')
        self.assertEqual(self.c.turn_facts['下一抽(牌,结算分或爆,上限,金)'][0][-1],5)

    def test_two_draw_target(self):
        hand=sethand(self.c,['9','7'],['2','3','Q'])
        a=play(self.c,hand,16,21,21,33)
        self.assertIn('两抽',a[0])
        hand=sethand(self.c,['9','7'],['2','Q'])
        play(self.c,hand,16,21,20,50)
        self.assertFalse(self.c.turn_facts['两抽可追平'])

    def test_held_and_back_disagree(self):
        hand=sethand(self.c,['8','8'],['2','3'])
        self.assertIn('重读',handrules.simulate(16,21,hand,set(),self.c.deck,'王国',0,{},set())[2])

    def test_decided_and_stopped(self):
        hand=sethand(self.c,['2'],['3','K'])
        self.c.decided=True
        self.assertIn('已决策',play(self.c,hand,2,21,12,0)[0])
        self.c.stopped[0]=True
        self.assertIn('已停牌',play(self.c,hand,2,21,12,0)[0])

    def test_hand_count_and_deck_size(self):
        self.c.owned={'簇拥','消耗战'}
        hand=sethand(self.c,['2']*4,['2']*6)
        play(self.c,hand,8,21,15,0)
        self.assertEqual(self.c.score_now,12)
        self.assertEqual(self.c.turn_facts['下一抽(牌,结算分或爆,上限,金)'][0][1],15)

class MockModel(BaseHTTPRequestHandler):
    def do_POST(self):
        request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.prompts.append(request['messages'][-1]['content'])
        self.server.gate.wait(2)
        data=json.dumps({'choices':[{'message':{'content':json.dumps({'pick':self.server.choice})}}]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)
    def log_message(self,*items):pass

class ModelIntegration(unittest.TestCase):
    def setUp(self):
        self.server=HTTPServer(('127.0.0.1',0),MockModel)
        self.server.prompts=[]
        self.server.choice=2
        self.server.gate=threading.Event()
        self.server.gate.set()
        self.thread=threading.Thread(target=self.server.serve_forever,args=(.01,),daemon=True)
        self.thread.start()
        self.patches=[patch.object(sys,'argv',['live.py','--panel','--coach','--strategy','--build-ui']),
                      patch.object(planner,'PROVIDER','api'),patch.object(planner,'AI_NAME','模拟模型'),
                      patch.dict(os.environ,ORACLE_URL='http://127.0.0.1:'+str(self.server.server_port),ORACLE_MODEL='mock',ORACLE_TOKEN='')]
        for p in self.patches:p.start()
        self.c=live.context=live.Context()
        live.reminder=live.Reminder()
        self.a=self.c.advisor=live.advisor=planner.Advisor(True)
        self.c.opponents=[{'位置':'上家','手牌快照':['S7','D7'],'祝福':['7的解放'],'停牌':False,'估分':14,'血量':4}]
    def tearDown(self):
        self.server.gate.set()
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        for p in reversed(self.patches):p.stop()
        live.advisor=planner.Advisor(False)
    def wait(self):
        for i in range(200):
            if not self.a.busy:return
            time.sleep(.01)
        self.fail('模型工作线程没有按时返回')
    def turn(self,opp=14):
        self.c.owned={'数值膨胀'}
        hand=sethand(self.c,['8','9'],['2','3','10','Q'])
        return play(self.c,hand,17,21,opp,50)[0]
    def test_decides_and_caches(self):
        self.assertIn('停牌',self.turn())
        self.turn()
        self.wait()
        self.assertIn('模拟模型 · 可抽牌',self.turn())
        self.assertEqual(self.turn(),self.turn())
        self.assertEqual(len(self.server.prompts),1)
        for token in ('S7','D7','7的解放','数值膨胀','H8','H9','D10','D2','停牌估分','计祝福后超限率'):
            self.assertIn(token,self.server.prompts[0])
    def test_stale(self):
        self.server.gate.clear()
        self.turn()
        self.turn()
        self.assertTrue(self.a.busy)
        self.c.opponents[0]['停牌']=True
        self.c.stopped[1]=True
        self.server.gate.set()
        self.wait()
        self.assertIn('对手已停',self.turn())
        self.assertEqual(len(self.server.prompts),1)
    def test_shop_pass(self):
        self.c.deck=deck()
        s=store(('数值膨胀',1),('分支',3),('梅花牌牌包',1))
        self.server.choice=0
        self.assertIn('分支',live.shop(s)[1])
        live.shop(s)
        self.wait()
        self.assertIn('模拟模型 · 跳过本排',live.shop(s)[1])
        text=self.server.prompts[0]
        self.assertIn('红桃同花',text)
        self.assertIn('S7',text)
        self.assertNotIn('数值膨胀',text)
        self.assertNotIn('梅花牌牌包',text)
    def test_shop_non_tie(self):
        self.c.deck=deck()
        s=store(('分支',1),('红桃牌牌包',1))
        self.assertIn('1号',live.shop(s)[1])
        live.shop(s)
        self.wait()
        self.assertIn('模拟模型建议买 2号',live.shop(s)[1])
    def test_invalid(self):
        self.server.choice=111
        self.turn()
        self.turn()
        self.wait()
        self.assertIn('停牌',self.turn())
        self.assertIn('暂不可用',self.c.detail)
    def test_no_call_if_certain(self):
        hand=sethand(self.c,['7','10'],['2','3'])
        for _ in range(3):
            self.assertIn('抽牌',play(self.c,hand,17,21,23,0)[0])
        self.assertFalse(self.server.prompts)
        self.assertFalse(self.a.busy)

if __name__=='__main__':unittest.main()
