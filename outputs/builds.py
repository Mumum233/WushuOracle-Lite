"""One route for the shop, choices, battle and long-term coach. No hidden game state."""
from collections import Counter
from dataclasses import dataclass
import rules

SUITS = '黑桃 方片 梅花 红桃'.split()
FLOW = {'分支','汇聚','壮大','变形'}
FLUSH = FLOW | {'同化','集群','积累'}
BURST = {'虚张声势','歌利亚','夺城'}
SIZE = {'簇拥','末位之金','众魂'}
DRAW = {'忌惮','双生子','换血','一即为三'}
ARMY = {k for k,v in rules.RULES.items() if v[0]=='扩军'}
PORTRAIT = {k for k,v in rules.RULES.items() if v[0]=='肖像'} - {'暴君'}
SEVEN = {k for k in rules.RULES if k.startswith('7的')}
CORES = {
 '同花':['分支','壮大','集群','变形','积累','同化'],
 '纯7':['7的解放','7的执着','7的引力','7的挽歌','7的膨胀','7的赠物'],
 '肖像':['列王','联姻','众王之礼','授勋','传承','三位魔王'],
 '快速冲分':['歌利亚','虚张声势','夺城','容器扩张'],
 '多抽':['忌惮','双生子','换血','一即为三','积累','壮大'],
 '手牌数量':['簇拥','末位之金','众魂','忌惮','换血','双生子'],
 '扩军':['兵源完备','扩军','消耗战','精英化','入伍检查','新兵训练'],
 '爆牌':['复生','暴君','虚张声势','歌利亚','7的挽歌'],
}

@dataclass(frozen=True)
class Build:
    route: str
    suit: str
    count: int
    total: int
    cores: tuple
    note: str
    reserve: bool
    count_source: str = "deck"

    @property
    def label(self):
        if self.route == '同花' and self.suit:
            return self.suit + '同花'
        return '牌库数量' if self.route == '扩军' else self.route

def main_suit(own,deck,choice):
    chosen = {v for k,v in choice.items() if k in own and v in rules.SUIT}
    colors = {s for n,s in rules.COLOR.items() if n in own}
    if len(chosen)>1:
        return None
    if chosen:
        return next(iter(chosen))
    counts = Counter(rules.SUIT[i] for i,n,t,h in deck or () if t!='多彩' and n!='?')
    small = Counter(rules.SUIT[i] for i,n,t,h in deck or () if n in ('A','2','3') and t!='多彩')
    if len(colors)==1 and (not counts or not own & FLOW):
        return next(iter(colors))
    if not counts:
        return None
    return max(sorted(counts), key=lambda s:(counts[s],s in colors,small[s]))

def ranking(own,deck,choice):
    """Compare actual payoffs before using opening shape as a tie breaker."""
    own = set(own)
    deck = [x for x in deck or () if x[1]!='?']
    ranks = [x[1] for x in deck]
    size = len(ranks)
    code = main_suit(own,deck,choice)
    colors = Counter(rules.SUIT[i] for i,n,t,h in deck if t!='多彩')
    count = colors[code]
    wild = sum(t=='多彩' for i,n,t,h in deck)
    runner = max((v for k,v in colors.items() if k!=code),default=0)
    sevens = ranks.count('7')
    faces = sum(n in rules.FACES for n in ranks)
    low = sum(n in ('A','2','3') for n in ranks)
    strong_suit = bool(code and count>=3 and count>runner and (count+wild)*5>=size*2)
    flush = own & (FLUSH | rules.COLOR.keys())
    # Protection alone is not an engine. A 21 multiplier also works on mixed ranks.
    triggers=own & rules.PROTECT
    payoff=bool(triggers & {'暴君','复生','命结'} and own & BURST)
    seven=(own & SEVEN)-{'7的挽歌','7的赠物'}
    scores={
        '纯7': 5*len(seven)+6*('7的解放' in own)+6*(sevens>=3 and sevens*4>=size)
               +2*(sevens>=2 and bool(own&SEVEN))+3*({'7的解放','7的挽歌'}<=own),
        '肖像': 5*len(own&PORTRAIT)+4*('三位魔王' in own)+5*(faces>=3 and faces*2>=size)
               +2*(rules.FACES<=set(ranks) and faces>=4),
        '同花': 6*len(flush)+4*strong_suit+1*(strong_suit and (count+wild)*5>=size*3)
               +4*bool(own & choice.keys() & rules.CHOICE),
        '手牌数量': 6*len(own&SIZE)+2*bool(own&SIZE and own&DRAW),
        '扩军': 5*len(own&ARMY)+3*(size>=12),
        '爆牌': 9*payoff+2*len(triggers)*payoff+3*('暴君' in own and payoff),
        '多抽': 4*len(own&DRAW)+4*(low>=4 and low*2>=size),
        '快速冲分': 5*len(own&BURST)+2*bool(own&BURST and sum(n in ('8','9','10') for n in ranks)>=3),
    }
    return scores

def assess(own,deck,choice,route=None):
    own=set(own)
    deck=[x for x in deck or () if x[1]!='?']
    ranks=[x[1] for x in deck]
    size=len(ranks)
    code=main_suit(own,deck,choice)
    suit=SUITS[rules.SUIT.index(code)] if code else ''
    count=sum(rules.SUIT[i]==code and t!='多彩' for i,n,t,h in deck)
    if route is None:
        scores=ranking(own,deck,choice)
        route=max(scores,key=scores.get)
        if scores[route]<3:route='未定'
    cores = list(CORES.get(route,()))
    if route=='同花':
        if suit:
            cores += [name for name,s in rules.COLOR.items() if s==code]
            cores += ['绯色之形' if code in ('H','D') else '黑色幽默']
            off = [n for i,n,t,h in deck if rules.SUIT[i]!=code and t!='多彩']
            evidence = f'{suit}{count}/{size}张' if size else '主花色'+suit
            note = evidence + (' · 先把异色'+max(off,key=rules.face)+'改为'+suit if off else ' · 优先同色A、2、3')
        else:
            note = '主花色未定，暂缓买牌包'
    elif route=='肖像':
        missing = '、'.join(sorted(rules.FACES-set(ranks)))
        note = '缺'+missing+'，先补肖像' if missing else '先凑30点上限，再追恰好JQK'
        if '列王' in own and not missing:note='保留J、Q、K各一张，先看肖像密度'
    else:
        note = {
            '纯7':'找7或改7，避免混入非7牌',
            '快速冲分':'少抽冲分，先算下一抽上限',
            '扩军':'按牌库总量和剩余张数吃加成',
            '手牌数量':'低点堆手牌，保住张数奖励，避开裁军',
            '多抽':'用小牌延长连抽，避开每抽减上限',
            '爆牌':'先算保护能否救回，再看超限收益',
        }.get(route,'优先通用加分，先别盲目扩牌')
    reserve = route not in ('未定','快速冲分')
    return Build(route,suit,count,size,tuple(cores),note,reserve)

def fit(build,name,own,used,critical):
    """Return a preference and an explanation. Hard conflicts stay out of AI choices."""
    route = build.route
    if name=='汇聚':return -20,'只在获得新牌时触发，补牌机会少'
    if route=='同花' and build.suit:
        if name in rules.COLOR and name not in build.cores:
            return -20,'与'+build.label+'花色不符'
        if name in {'花车游行','黑色幽默','绯色之形'} and name not in build.cores:
            return -12,'与'+build.label+'方向冲突'
    if route in ('多抽','手牌数量') and name in BURST | {'不义之财'}:
        return -15,'不利连续抽牌'
    if route=='手牌数量' and name=='裁军':
        return -20,'裁军会移除手牌'
    if route=='爆牌' and own & rules.PROTECT and name in rules.PROTECT:
        return -12,'已有保护，叠加顺序未确认'
    if route=='纯7' and '7的解放' in own and name=='换血':
        return -20,'7会减为6，影响21翻倍'
    if name in build.cores:
        return 3,'补强'+build.label
    if not critical and build.reserve and name not in rules.EXTRA:
        filled = len(own.intersection(build.cores)-rules.EXTRA)
        # Keep capacity while looking for a coherent core. A free reroll beats filler.
        if filled<2 or used>=3:
            return -12,'为'+build.label+'留槽'
        return -4,'优先补'+build.label
    return 0,''
