"""One match, one build history. Offers are hypothetical until ownership changes."""
import builds, opening, rules, scouting

# A matching pack or a cheap secondary blessing must not reset a hunt for a finisher.
KEYS={
    '同花':('分支','壮大','变形','集群','积累','同化'),
    '纯7':('7的解放','7的挽歌','7的执着','7的引力'),
    '肖像':('列王','联姻','众王之礼','授勋','传承','三位魔王'),
    '快速冲分':('虚张声势','歌利亚','夺城'),
    '多抽':('双生子','换血','簇拥','一即为三'),
    '手牌数量':('簇拥','双生子','换血','众魂'),
    '扩军':('兵源完备','消耗战','扩军','入伍检查'),
    '爆牌':('复生','虚张声势','歌利亚','暴君'),
}
BRIDGE={'数值膨胀','容器扩张','复生','命结','兵源完备','消耗战','双生子','簇拥'}
DRAW={'多抽','手牌数量'}

def family(name):
    for names,route in ((builds.BURST,'快速冲分'),(builds.PORTRAIT,'肖像'),(builds.SEVEN-{'7的挽歌','7的赠物'},'纯7'),
                        (builds.ARMY,'扩军'),(builds.DRAW,'多抽'),(builds.SIZE,'手牌数量'),
                        ((builds.FLUSH | rules.COLOR.keys())-{'汇聚'},'同花')):
        if name in names:return route
    return ''

def unavailable(name,own,deck,limit,used,critical):
    """Never present a blocked finisher as an active goal, AI candidate or lock."""
    if name=='三位魔王':return opening.portrait(own,deck,limit,used)
    ranks=[n for i,n,t,h in deck or () if n!='?']
    if name=='末位之金' and len(ranks)<15 and '一即为三' not in own:return '手牌难到15张'
    if name=='精英化' and len(ranks)<12:return '购入时须有12张牌'
    if name=='入伍检查' and len(ranks)<12 and (critical or used>=3):return '牌库未到12张'
    if name=='同化' and (not ranks or len({i for i,n,t,h in deck if t!='多彩'})>1):return '整副同花才生效'
    if name=='授勋' and ranks and sum(n not in rules.FACES for n in ranks)>2 and (critical or used>=3):
        return '删两张仍非全肖像'
    if name=='7的膨胀' and ranks.count('7')<2:return '7太少，先别删牌'
    if name=='7的挽歌' and opening.base_limit(own,limit)>=24 and '虚张声势' not in own:
        return '上限已达24，挽歌难触发'
    if name=='裁军' and own & (builds.SIZE|{'消耗战'}):return '裁军会移除手牌'
    if name in builds.BURST and own & (builds.SIZE|{'一即为三','忌惮'}):return '已有多抽组件'
    if name in builds.DRAW|builds.SIZE and '虚张声势' in own:return '每抽上限减5'
    if name in {'7的解放','换血'} and (own|{name})>={'7的解放','换血'}:return '7会变6，破坏三张7'
    if name=='汇聚':return '补新牌机会少'
    return ''

class Book:
    def __init__(self):
        self.epoch=None
        self.route=''
        self.pending=None
        self.committed=frozenset()
        self.round=0
        self.plan=None
        self.anchor=None
        self.stamps=None
        self.misses=0
        self.candidate=None
        self.prices=[]

    def begin(self,epoch):
        if self.epoch!=epoch:
            self.__init__()
            self.epoch=epoch
        self.round+=1
        self.stamps=self.candidate=None
        self.prices=[]

    def current(self,own,deck,choice):
        if self.pending:
            name,route=self.pending
            if name in own:
                self.route=route
                self.committed=frozenset(own)
                self.pending=None
        base=builds.assess(own,deck,choice)
        if not self.route:return base
        # A purchased pivot persists across selection and combat until contradicted.
        if self.route=='爆牌' and base.route=='爆牌':return base
        if not any(family(n)==self.route or self.route=='纯7' and n=='7的挽歌' for n in own):
            self.route=''
            return base
        scores=builds.ranking(own,deck,choice)
        if (base.route!=self.route and any(family(n)==base.route for n in own-self.committed)
                and scores.get(base.route,0)>scores.get(self.route,0)+2):
            self.route=''
            return base
        return builds.assess(own,deck,choice,self.route)

    def observe(self,s,own,build,targets):
        sig=(build.route,build.suit if build.route=='同花' else '',targets)
        if sig!=self.anchor:
            self.anchor=sig
            self.misses=0
            self.candidate=None
        items=s['items']
        if not (items and s['slots'].isdigit() and s['fee'].isdigit() and s['gold'].isdigit()
                and all(n!='?' and p.isdigit() for i,n,p,l in items)):
            self.candidate=None
            return
        shelf=tuple(sorted((i,n) for i,n,p,l in items))
        stamp=(shelf,frozenset(own),s['slots'])
        # Reject one-frame OCR glitches and repeated captures. Changes in discount,
        # selection and lock status are not a new shelf. Sold slots are not rerolls.
        if stamp!=self.candidate:
            self.candidate=stamp
            return
        if stamp==self.stamps:return
        previous=self.stamps
        self.stamps=stamp
        if previous:
            before,seen,slots=previous
            if own-seen or int(s['slots'])>int(slots):
                return
            if set(shelf)<=set(before) or set(before)<=set(shelf):return
        prices=[int(p) for _,n,p,_ in items if n in rules.RULES and n not in rules.EXTRA]
        if prices:self.prices=prices
        names={n for _,n in shelf}
        self.misses=self.misses+1 if targets and targets[0] not in names else 0

def current(c):
    from dataclasses import replace
    b=c.book.current(c.effective(),c.evidence(),c.suits.for_build(c))
    if b.route!='同花' or not b.suit:return b
    code=rules.SUIT[builds.SUITS.index(b.suit)]
    counts=getattr(c,'suit_totals',{})
    if counts:
        total=sum(counts.values())
        count=counts.get(code,0)
        note=f'{b.suit}{count}/{total}张'+(' · 已全同花' if count==total else f' · 还差{total-count}张')
        return replace(b,total=total,count=count,note=note,count_source='visible')
    steps=getattr(c,'morph_steps',0)
    if not (steps and '变形' in c.effective() and c.build_deck and b.total>b.count):return b
    target=c.choice.get('变形') or c.suits.recommended.get('变形')
    if target and target!=code:return b
    count=min(b.total,b.count+steps)
    note=f'变形预计{b.suit}{count}/{b.total}张'+(' · 先别买改色' if count==b.total else f' · 预计还差{b.total-count}张')
    return replace(b,count=count,note=note,count_source='morph')

class Market:
    def __init__(self,c,tracker,s,critical):
        self.book=c.book
        self.own=own=c.effective()
        self.choice=c.suits.for_build(c)
        self.recommended=s.get("recommended",{})
        self.deck=c.evidence()
        # A short hand sample suggests a direction, never a full draw distribution.
        self.full=c.deck or c.build_deck
        self.limit=s.get('cap')
        self.used=used=max(len(own-rules.EXTRA),int(s['slots']) if s['slots'].isdigit() else 4)
        self.critical=critical
        self.base=b=current(c)
        self.invested=sum(family(n)==b.route for n in own)
        self.tentative=b.reserve and not self.invested and b.route!='爆牌'
        self.reads=scouting.read_all(tracker)
        self.pressure=any(r.pressure for r in self.reads)
        prev=getattr(c,'last_table',None)
        loss=prev[1][1] if prev and prev[0]==c.epoch else 0
        mine=s.get('hp') or (prev[1][0] if loss else 0)
        self.short=bool(critical or (mine and loss and mine<=2*loss))
        self.scores=builds.ranking(own,self.deck,self.choice)
        self.blocked={n:unavailable(n,own,self.full,self.limit,used,critical)
                      for n in rules.RULES if n not in own}
        self.blocked={k:v for k,v in self.blocked.items() if v}
        keys=KEYS.get(b.route,())
        self.portrait_gap=opening.portrait(own,self.full,self.limit,used)
        if b.route=='肖像':
            if not self.portrait_gap:keys=('三位魔王','传承','列王','联姻','授勋')
            elif '30' not in self.portrait_gap:keys=('联姻','众王之礼','授勋','列王','传承')
        if b.route=='同花' and '同化' not in self.blocked:keys=('同化','集群','分支','壮大','积累')
        if b.route=='纯7' and '7的解放' in own and '7的挽歌' in self.blocked:keys=('7的执着','7的引力')
        self.targets=tuple(n for n in keys if n not in own and n not in self.blocked
                           and used<4 and builds.fit(b,n,own,used,critical)[0]>-10)[:2]
        self.book.observe(s,own,b,self.targets)
        self.misses=0 if any(n in self.targets[:1] for i,n,p,l in s['items']) else self.book.misses
        self.cash=int(s['gold']) if s['gold'].isdigit() else None
        self.fee=int(s['fee']) if s['fee'].isdigit() else None
        prices=[int(p) for _,n,p,_ in s['items'] if n in rules.RULES and n not in rules.EXTRA and p.isdigit()]
        # Reserve a typical visible price, not an invented chance to roll a specific item.
        prices=sorted(prices or self.book.prices or [3])
        self.reserve=2 if used>=4 else max(3,min(6,prices[len(prices)//2]))
        # A close-out shop has no savings target. A roll still needs
        # money left over to buy an actual item.
        if critical:self.reserve=0
        self.edge=self.fee is not None and self.fee>0 and self.cash is not None and self.cash-self.fee<self.reserve
        self.opening=s.get('first_shop',self.book.round==1) and used==0
        self.paid=self.fee is not None and self.fee>0
        self.ready=bool(self.misses>=3 or self.misses>=2 and (self.paid or self.pressure)
                        or self.short or self.edge or self.pressure and self.paid)
        self.values={}
        self.candidates={}
        self.pairs={}
        if self.cash is not None and used<=2 and self.full and s['slots'].isdigit():
            prices={}
            for i,n,p,l in s['items']:
                if n not in own and n not in self.blocked and p.isdigit():
                    prices[n]=min(prices.get(n,999),int(p))
            # Pair offers are opportunities, never already-owned triggers. Buying
            # the discounted first blessing can change the partner's price.
            for left,right in (('虚张声势','歌利亚'),('7的解放','7的挽歌'),('列王','联姻')):
                if left not in prices or right not in prices or prices[left]+prices[right]>self.cash:continue
                gains=[self.gain(n) for n in (left,right)]
                if None in gains:continue
                cap=opening.base_limit(own,self.limit)
                combo=opening.estimate(self.full,own|{left,right},self.choice,cap+opening.PERMANENT.get(left,0))
                if combo is None:continue
                synergy=combo-opening.estimate(self.full,own,self.choice,cap)-max(gains)
                if synergy>=2 or (left=='列王' and max(gains)>=2):
                    # Start with the higher independent payoff if repricing prevents the pair.
                    first,second=(left,right) if gains[0]>=gains[1] else (right,left)
                    self.pairs[first]=second
        self.preview=b
        self.reason=''
        self.alternative=''
        self.message=''
        self.book.plan=self

    def gain(self,name):
        if name in self.values:return self.values[name]
        if not self.full or name not in opening.IMMEDIATE:return None
        confirmed={k:v for k,v in self.choice.items() if k not in self.recommended}
        cap=opening.base_limit(self.own,self.limit)
        old=opening.estimate(self.full,self.own,confirmed,cap)
        if old is None:return None
        if name in {'分支','壮大'}:
            code=builds.main_suit(self.own,self.full,self.choice)
            if not code:return None
            confirmed[name]=code
        new=opening.estimate(self.full,self.own|{name},confirmed,cap+opening.PERMANENT.get(name,0))
        if new is None:return None
        self.values[name]=round(new-old,2)
        return self.values[name]

    def weigh(self,name,price,net,why,raw):
        if name in self.blocked:return min(0,net),self.blocked[name]
        own,b=self.own,self.base
        if name in rules.EXTRA or (self.used>=3 and rules.RULES[name][0]=='经济'):return net,why
        gain=self.gain(name)
        route=family(name)
        ranks=[n for i,n,t,h in self.full or ()]
        faces=sum(n in rules.FACES for n in ranks)
        weak=self.tentative or b.route=='未定'
        # A shop can justify a route. An isolated low-payoff family name cannot.
        support=self.scores.get(route,0)
        if route=='肖像' and faces>=3 and len(set(ranks)&rules.FACES)>=2:support+=3
        if route=='纯7' and ranks.count('7')>=2:support+=4
        if route=='快速冲分' and name=='虚张声势' and sum(rules.face(n)>=8 for n in ranks)>=4:support+=4
        if route=='扩军' and len(ranks)>=12:support+=2
        if route=='多抽' and sum(n in ('A','2','3') for n in ranks)>=4:support+=3
        if route=='同花' and name=='变形' and self.opening:support+=3
        if name=='三位魔王':support+=8
        if name in builds.BURST and '复生' in own and gain is not None and gain>=2:
            route='爆牌'
            support+=5
        if name in self.pairs:
            support+=5
            if name=='7的挽歌':route='纯7'
        if name=='7的解放' and '7的挽歌' in own:support+=5
        if name=='7的解放' and gain is not None and gain>=3:support+=4
        # Avoid unsupported commitments even when the category has a high base weight.
        if self.full and name=='7的解放' and support<3 and gain is not None and gain<1.4:
            return 0,'缺稳定凑21的手段'
        if self.full and name in {'列王','传承','联姻'} and faces<2 and not own&builds.PORTRAIT:
            return 0,'肖像不足，先别占槽'
        if name=='忌惮' and any(r.strong and r.style in DRAW for r in self.reads):
            return min(net,0),'对手靠多抽得分，别帮他抬上限'
        if not self.critical and (self.short or self.pressure) and name in {'金块增殖','永续支票','不义之财','7的赠物'}:
            return min(net,0),'留给即时战力'
        if name=='金块增殖' and self.opening and not self.pressure and not self.short and price<=3 and not self.critical:
            if weak and self.scores.get(b.route,0)<=4:return max(net,5-price),'首购经济，每轮结算多3金'
        if b.route=='肖像' and name in {'虚张声势','列王','容器扩张','兵源完备'} and '30' in self.portrait_gap:
            cap=opening.base_limit(own,self.limit)+opening.PERMANENT.get(name,0)
            after=opening.portrait(own|{name},self.full,cap,self.used+1)
            if '30' not in after and '槽位' not in after and (not after or self.used<=1 or '三位魔王' in own):
                return max(net,10-price),'补足三抽30点上限，保留肖像路线'
        if gain is not None:
            # Use a bounded adjustment: the short horizon misses growth, later draws
            # and damage to opponents. A point of score is not a gold piece.
            boost=max(-3,min(3,round(gain-2)))
            if net>0:net+=boost
            if gain<=0 and name in {'歌利亚','虚张声势','忌惮','夺城','传承','集群'} and not self.critical:
                net=min(net,0)
                why='按当前牌库，前几抽收益低'
        compatible=not (name in rules.COLOR and b.suit and rules.COLOR[name]!=rules.SUIT[builds.SUITS.index(b.suit)]
                        or b.route=='爆牌' and own&rules.PROTECT and name in rules.PROTECT
                        or b.route in DRAW and name in builds.BURST and not weak)
        other=route and route!=b.route and not (route in DRAW and b.route in DRAW)
        # With two invested slots, prefer independent upgrades over a new chain.
        viable=other and support>=3 and (self.used<=1 or support>=5) and self.invested<2
        if name=='三位魔王':viable=other
        strong=bool(viable and (gain is not None and gain>=3 or support>=5 or
                    name in {'联姻','众王之礼','7的引力','7的执着','变形'} and support>=3))
        pivot=bool(viable and (strong and weak or self.ready and (strong or support>=4)))
        bridge=name in BRIDGE and (name in {'数值膨胀','容器扩张','复生'} or gain is not None and gain>=1.7)
        if compatible and (pivot or self.ready and bridge) and raw>0:
            margin=raw-price+(min(3,round(gain-2)) if gain is not None else 0)
            if self.used>=3 and not self.critical:
                standalone=weak and gain is not None and gain>=2 and strong
                if not (bridge or standalone) or margin<2:margin=0
            if gain is not None and gain<=0 and name in opening.IMMEDIATE:margin=0
            if margin>net and margin>0:
                net=margin
                why='即刻补强' if self.short or self.pressure else '保留现有搭配，补战力'
        if net>0 and compatible and pivot and (gain is None or gain>0):
            self.candidates[name]=route
            if strong:net+=2
        if b.route=='肖像' and name in {'联姻','授勋','众王之礼'} and self.portrait_gap and '30' not in self.portrait_gap and net>0:
            if name=='授勋' and len(ranks)-faces>2:net-=1
            elif name=='联姻':net+=3
            elif name=='众王之礼' and set(ranks)>=rules.FACES:net+=1
            if net>0:why='先提高肖像占比，保留魔王机会'
        if name=='三位魔王' and not self.portrait_gap:
            net=max(net,12-price)
            why='肖像和上限达标，争取JQK'
        if name in self.pairs and net>0:
            net+=2
            why='可搭'+self.pairs[name]+'，买后核价'
        return net,why

    def immediate(self,option):
        net,i,name,price,locked,why=option
        if name in self.blocked or name in ('金块增殖','永续支票','不义之财','7的赠物','汇聚'):
            return None
        if name=='附术变化' and self.base.route=='爆牌':return None
        # Price gates affordability. For a final fight, compare immediate
        # score gains, retaining route conflicts and prerequisites.
        if name in rules.RULES and name not in rules.EXTRA:
            if builds.fit(self.base,name,self.own,self.used,True)[0]<=-10:return None
        gain=self.values.get(name)
        if name=='数值膨胀':gain=3
        if name=='孤注一掷':gain=6
        if name=='忌惮' and any(r.strong and r.style in DRAW for r in self.reads):return None
        if gain is not None and gain>=1 and (net>0 or family(name)==self.base.route or name in BRIDGE or name in rules.EXTRA):
            net=max(net,round(2*gain))
            why='本轮直接补强' if name in ('数值膨胀','孤注一掷') else f'前几抽估分提升约{gain:g}'
        elif name in ('容器扩张','命结','复生','附术变化') and net<=0:
            net,why=1,'本轮直接补强'
        return (net,i,name,price,locked,why)

    def decide(self,best,choices,propose):
        self.book.pending=None
        b=self.base
        if propose:
            _,_,name,price,_,_=best
            r=self.candidates.get(name)
            if r:
                self.preview=builds.assess(self.own,self.deck,self.choice,r)
                self.book.pending=(name,r)
                self.reason=('首选' if self.opening or b.route=='未定' else '可转')+self.preview.label
            elif self.ready and name in BRIDGE and name not in b.cores:
                self.reason='不等核心，先补战力'
        if self.misses>=2 and self.targets:
            self.message=f'{self.misses}排没出{self.targets[0]} · '+(self.reason or ('先拿'+best[2] if propose else '先看备选'))
        elif self.reason:
            self.message=self.reason
            if self.preview.route=='肖像' and '三位魔王' in self.blocked:
                self.message+=' · 先补配套'
            elif propose and best[2] in self.values:
                gain=self.values[best[2]]
                if gain>=1:self.message+=f' · 前几抽估分+{gain:.1f}'
        elif self.pressure:self.message='对手已见强组合，优先补战力'
        if not self.critical and not self.reason and self.misses>=2 and self.targets and not propose and self.paid and (self.edge or self.misses>=3):
            self.message=f'{self.misses}排没出{self.targets[0]} · 停止付费追刷'
        if propose and best[2] in self.pairs:
            self.message='先拿'+best[2]+'，再核对'+self.pairs[best[2]]+'价格'
        if self.edge and not propose and not self.critical and not self.message:self.message=f'再刷不足{self.reserve}金，先停刷'
        if self.preview.route=='肖像' and not self.message:
            self.message=self.portrait_gap or '配套已齐，留意恰好JQK'
        if self.opening and not self.message and b.route!='未定' and self.full:
            self.message=b.label+'起步 · 看第二个配套再定'
        if self.used>=3 or self.critical or not self.full:return
        if self.preview.route!=b.route and b.route!='未定':self.alternative=b.label
        else:
            for _,_,n,_,_,_ in choices:
                if propose and n==best[2]:continue
                alternative=self.candidates.get(n)
                if alternative and alternative!=self.preview.route:
                    self.alternative=builds.assess(self.own,self.deck,self.choice,alternative).label
                    break
            if not self.alternative:
                alt=next((k for k in sorted(self.scores,key=self.scores.get,reverse=True)
                    if self.scores[k]>=3 and k!=self.preview.route and not ({k,self.preview.route}<=DRAW)
                    and not (k in DRAW and self.own&builds.BURST)
                    and not (k=='快速冲分' and self.own&(builds.SIZE|builds.DRAW))),'')
                if alt:self.alternative=builds.assess(self.own,self.deck,self.choice,alt).label
