"""Session-local, event-driven strategic coaching. No frame data reaches Ollama."""
from collections import Counter,deque
import time, threading
import planner,shopguide,rules,builds,adaptive,scouting

SEATS=('上家','左家','右家')
COLORS=dict(zip(planner.SUITS,rules.COLOR))
def summary(deck):
 return tuple(sorted((i,n,t) for i,n,t,h in deck or [] if n!='?'))

def plans(own,deck,choice,slots,urgent,final,active=None,blocked=None):
 b=active or builds.assess(own,deck,choice)
 if blocked is None:blocked={n for n in rules.RULES if adaptive.unavailable(n,own,deck,None,slots,urgent or final)}
 route=b.route
 main=b.suit
 cards=[n for _,n,_,_ in deck or [] if n!='?']
 big=sum(rules.face(n)>=8 for n in cards)
 small=sum(rules.face(n)<=3 for n in cards)
 left=max(0,4-slots)
 options=[]
 def add(title,targets,why,avoid):
  allowed=[n for n in targets if n not in blocked and n not in own and (left or n not in rules.RULES or n in rules.EXTRA)
           and (n not in rules.RULES or builds.fit(b,n,own,slots,urgent or final)[0]>-10)]
  if allowed:options.append((title,'、'.join(allowed[:2]),why,avoid))
 if urgent or final:
  add('保住本轮' if urgent else '本轮抢分',['命结','复生','数值膨胀','容器扩张'],'优先本轮能触发的保护或加分','慢速经济和高价刷新')
  if not options:options.append(('当轮补强','大牌牌包' if route=='爆牌' and '夺城' in own else '直接加分或上限' if route=='爆牌' else '附术变化、随机变化','先找能立刻加强现有牌的商品','只赚未来金币的祝福'))
  return route,options
 if route=='同花':
  if main:
   count=sum(planner.SUITS[i]==main or t=='多彩' for i,n,t,h in deck or [])
   off=len(cards)-count
   if b.total and b.count_source!='deck':
    count=b.count
    off=b.total-count
   if off>0:
    add(main+'同花 · 统一花色',['花色变化','变形'],f'按快照还差{off}张，先改异色牌','杂色牌包')
   add(main+'同花 · 补低点',[main+'牌包','壮大',COLORS[main]],f'已有{count}张可用，优先A、2、3' if cards else '补主花色，优先低点','大牌包和杂色牌包')
   if big and cards:
    add(main+'同花 · 降点',['随机变化',main+'牌包'],f'快照有{big}张大牌，见变A优先改大牌','无条件补大牌')
  else:add('先定主花色',['分支','壮大','花色变化'],'以牌库占比高的花色为主','混买不同花色')
  add((main or '')+'同花连续得分',['分支','积累','集群','壮大'],'同花占比越高，连续得分越稳','不配套的流派核心')
 elif route=='纯7':
  add('凑齐三个7',['7的解放','7的执着','随机变化'],f'快照有{cards.count("7")}张7，优先改7或删杂牌' if cards else '先核对7的数量，优先改7或删杂牌','补入非7牌')
  add('守住21点',['7的挽歌','命结','附术变化'],'有7的解放时保留恰好21点','盲目扩牌')
 elif route=='肖像':
  missing='、'.join(sorted(rules.FACES-set(cards)))
  if '三位魔王' in blocked:
   need=blocked['三位魔王'] if isinstance(blocked,dict) else b.note
   support=['列王','虚张声势','容器扩张'] if '30' in need else ['联姻','众王之礼','肖像牌包','授勋']
   add('肖像 · 先补配套',support,need,'单拿三位魔王')
  elif '三位魔王' not in own:add('肖像 · 争取66分',['三位魔王','列王'],'恰好JQK且不爆，魔王结算66点','补数字牌')
  add('肖像连抽',['列王','传承','联姻','肖像牌包'],'优先连续抽肖像的收益','无关转型')
 elif route=='快速冲分':
  add('少抽冲高分',['虚张声势','夺城','容器扩张','命结'],'尽量少抽，注意下一抽的上限','多抽流组件')
  if '夺城' in own:add('触发夺城',['大牌牌包','附术变化'],'优先8至10，先看超限风险','盲目补肖像')
 elif route=='爆牌':
  add('利用超限保护',['复生','暴君','命结'] if not own & rules.PROTECT else ['附术变化','容器扩张'],'复生救2点，暴君救超9～10点','保护失效后硬爆')
  add('控制超出点数',['随机变化','附术变化'],'命结重算余点，先看能否再追','叠加未核实的保护')
 elif route in ('多抽','扩军','手牌数量'):
  if route=='手牌数量':
   add('堆手牌张数',['簇拥','众魂','小牌牌包'],'关注第4、5、15张的实际奖励','裁军和大牌包')
  if route=='扩军':
   add('扩充牌库',['兵源完备','消耗战','扩军','小牌牌包'],'牌库每5张加上限，消耗战看剩余牌','无收益的删牌')
  add('小牌多抽',['小牌牌包','随机变化'],f'快照有{small}张低点，优先大牌变A' if cards else '优先A、2、3，延长抽牌次数','大牌包和裁军')

  if route!='扩军':add('提高连抽收益',['双生子','簇拥','积累'],'把抽牌次数换成额外分','虚张声势')
 else:
  # No tentative route that the shop cannot support from the same evidence.
  if not cards:
   add('先看开局牌库',['查看自己的牌库'],'核对花色、7、肖像和小牌数量','盲占常规槽')
 if cards and not b.reserve and not urgent and not final and slots<2 and '孤注一掷' not in own:
  add('先积累经济',['金块增殖'],'早拿每轮多3金，留钱等核心','连续付费刷新')
 if not options and b.reserve:
  add('强化'+b.label,['附术变化','随机变化'],b.note,'盲目转型')
 if not options or (cards and left and route=='未定'):
  add('稳住当前分数',['容器扩张','数值膨胀','命结','附术变化'],'先补可直接生效的加分或保护','硬转新流派')
 if urgent:
  options=[item for item in options if item[0] not in ('扩充牌库','考虑纯7','考虑肖像','考虑多抽')]
 return route,options

class Strategy:
 def __init__(self):
  self.epoch=None
  self.result=None
  self.next_call=0
  self.failed_until=0
 def reset(self,epoch):
  self.epoch=epoch
  self.last=None
  self.key=None
  self.result=None
  self.deck=()
  self.rivals=[((),0,'未定')]*3
  self.history=deque(maxlen=4)
  self.urgent=self.final=self.stale=False
  self.shop=None
  self.seen=False
  self.picked=None
  self.round=0
  self.out=set()
  self.focus=None
  self.refresh_needed=False
  self.last_gold=None
  self.shelf=[]
 def launch(self,advisor,key,prompt,options):
  advisor.busy=True
  self.next_call=time.monotonic()+2.5
  def work():
   try:
    idx=planner.request(prompt,list(range(1,len(options)+1)),7)
    self.result=(key,options[idx-1])
    advisor.failure=None
   except Exception as ex:
    advisor.failure='构筑复核 '+type(ex).__name__
    self.failed_until=time.monotonic()+15
   finally:advisor.busy=False
  threading.Thread(target=work,daemon=True).start()
 def observe(self,c,tracker,advisor,market,battle,lead):
  if self.epoch!=c.epoch:self.reset(c.epoch)
  now=time.monotonic()
  if market is not None:
   if not self.shop:
    self.round+=1
    self.stale=True
    self.last_gold=None
   self.shelf=self.shop['items'] if self.shop else []
   self.shop=market
   if market['gold'].isdigit():
    new=int(market['gold'])
    if self.last_gold is not None and new<self.last_gold and self.shelf and len(market['items'])<len(self.shelf):self.refresh_needed=True
    self.last_gold=new
   self.final=getattr(c,'end_shop',False)
   self.urgent=bool(getattr(c,'last_critical',False) or getattr(c,'end_label','').startswith('保命'))
  if battle:
   self.shop=None
   self.seen=True
   self.focus=lead
   if getattr(c,'known_life',False):self.urgent=c.critical
   self.out={i for i,v in enumerate(tracker.eliminated) if v>=2}
   self.final=len(self.out)==2 or getattr(c,'stage','') in ('赢可收官','决胜轮')
  if c.evidence():self.deck=summary(c.evidence())
  if c.deck:self.stale=self.refresh_needed=False
  reads=scouting.read_all(tracker)
  self.rivals=[(tuple(sorted(a['owned'])),len(a['deck'] or []),read.text)
               for a,read in zip(tracker.archive,reads)]
  own=c.effective()
  if not (own or self.deck or self.shop or self.seen):
   return ['整局方向 · 等待开局','先进入牌桌或商店','','','','','']
  slots=len(own-rules.EXTRA)
  if self.shop and self.shop['slots'].isdigit():slots=max(slots,int(self.shop['slots']))
  choice=c.suits.for_build(c)
  shelf=tuple((n,p) for i,n,p,l in self.shop['items'] if n!='?') if self.shop else ()
  deck=[(*x,False) for x in self.deck]
  plan=c.book.plan if self.shop and c.in_shop and market is not None else None
  build=plan.preview if plan else adaptive.current(c)
  route,options=plans(own,deck,choice,slots,self.urgent,self.final,build,plan.blocked if plan else None)
  facts=(c.epoch,tuple(sorted(own)),self.deck,tuple(sorted(choice.items())),slots,self.urgent,self.final)
  opp=planner.compact(c.last_opponents if self.shop else c.opponents)
  key=(facts,self.round,tuple(self.rivals),shelf,self.last_gold,opp,build.label,build.count,build.total,plan.message if plan else '')
  if key!=self.key:
   self.key=key;self.since=now
   self.picked=None
   self.last=facts
  if now-self.since>=.35 and (own or deck):
   stamp=(self.round,route,slots,len(deck))
   if not self.history or self.history[-1]!=stamp:self.history.append(stamp)
  received=self.result
  if received and received[0]==key:self.picked=received
  ai=advisor.enabled
  offline=now<max(self.failed_until,advisor.retry)
  priority=bool(market is not None or (battle and getattr(c,'turn_facts',None)))
  if ai and not priority and not offline and len(options)>1 and not advisor.busy and now>=self.next_call and now-self.since>=.5 and (not self.picked or self.picked[0]!=key):
   prompt=('四人21点，只有第一不扣血。给整局下一阶段选一个方向，非当下购买。根据已拥有祝福、手牌库和对手趋势决定继续或转型，保命优先。输出pick编号。'
    +f'历次(进店次数,路线,槽位,牌数){list(self.history)} 已有{sorted(own)} 选色{c.choice} 曾推荐{c.suits.recommended} 上次牌库(S黑桃D方片C梅花H红桃){[rules.SUIT[i]+n for i,n,t in self.deck]}'
    +f'上次余额{self.last_gold} 当前货架{shelf} 已见对手(祝福,已读张数,流派推测){self.rivals} 残血{self.urgent} 决赛{self.final}'
    +' 对手可见资料'+opp+str(list(enumerate(options,1))))
   self.launch(advisor,key,prompt,options)
  selected=self.picked[1] if self.picked else options[0]
  title,goals,why,skip=selected
  status='本地规则'
  if ai:
   if self.picked:status=planner.AI_NAME if self.picked[0]==key else planner.AI_NAME+' · 上次方向'
   elif offline:status='本地 · AI暂不可用'
   elif not priority and len(options)>1:status='本地 · 等待AI'
  mode=(getattr(c,'end_label','').split(' · ')[0] if self.shop else getattr(c,'stage','')) or ('残血' if self.urgent else '单挑' if self.final else route)
  money='优先保命' if self.urgent else '优先当轮补强' if self.final or '孤注一掷' in own else '酌留2金' if slots>=4 else '酌留3金'
  hint='暂时无需翻看对手资料'
  if not deck or self.refresh_needed or (self.stale and battle) or (battle and c.deck is None):hint='打开自己的牌库，更新剩余牌'
  elif self.focus is not None and not self.shop:
   i=self.focus
   tags,size,_=self.rivals[i]
   if not tags:hint=f'分差较小，选看{SEATS[i]}祝福'
   elif not size and ('7的解放' in tags or '三位魔王' in tags):hint=f'选看{SEATS[i]}牌库，核对关键牌'
  if hint.startswith('暂时') and own&rules.CHOICE:
   suit=build.suit
   hint=c.suits.note(c) or ('构筑主花色 · '+suit if suit else '主花色未定，暂缓买牌包')
  if not c.build_deck and not c.deck and c.hand_sample:why='按已见手牌 · '+why
  elif self.stale and deck:why='上次牌库 · '+why.replace('按快照','').replace('快照','')
  if plan and not (self.urgent or self.final):
   if plan.message:why=plan.message
   if plan.reason:
    title=plan.reason
    if plan.preview.route!=plan.base.route:
     goals='、'.join(n for n in plan.preview.cores if n not in own and n not in plan.blocked and
                  (n in rules.EXTRA or plan.used<4)) or '强化现有牌'
     goals='、'.join(goals.split('、')[:min(2,4-plan.used)])
     if plan.used==3 and c.book.pending:goals=c.book.pending[0]
   if plan.alternative:hint='备选 · '+plan.alternative+'，买到配套再转'
   money='再刷会影响购买' if plan.edge else f'酌留{plan.reserve}金'
   if plan.misses>=3 and plan.paid:money='停止追刷'
  if route=='肖像' and '三位魔王' in own and not (self.urgent or self.final):
   import opening
   missing=opening.portrait(own,c.deck or c.build_deck,plan.limit if plan else None)
   if missing:why=missing
  rivals=scouting.summary(reads)
  if any('21翻倍' in r.basis for r in reads):rivals+=' · 防21翻倍'
  return [f'{status}  /  {mode}  ·  槽 {slots}/4',title,why,'留意  '+goals,'避开  '+skip+'  ·  '+money,rivals,hint]
