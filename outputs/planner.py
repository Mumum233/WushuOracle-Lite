"""Local shop planning. Only comparable, legal purchases reach the optional model."""
from collections import Counter
import json,threading,time,urllib.request
import rules

import builds
from builds import FLOW,BURST,SUITS
def target(deck,choice,own=None):
 own=own if own is not None else set(choice)
 b=builds.assess(own,deck,choice)
 if not b.suit:return None,0,'已选花色不一致' if len(set(choice.values()))>1 else '未读牌库'
 return SUITS.index(b.suit),b.count,b.suit+str(b.count)+'张' if deck else '已选'+b.suit

def rank(name,own,deck,choice,critical,build=None):
 v,why=rules.shop_rank(name,own,deck,choice)
 f=rules.RULES[name][0]
 fam=Counter(rules.RULES[n][0] for n in own if n in rules.RULES)
 used=len(own-rules.EXTRA)
 ranks=[n for i,n,t,h in deck or [] if n!='?']
 if build and build.route=='同花' and build.suit and name in FLOW:
  count=build.count
  label=('预计' if build.count_source=='morph' else '')+build.suit+str(count)+'张'
 else:
  _,count,label=target(deck,choice,own)
 if name=='汇聚':return v,why
 if name in FLOW:
  if name=='分支':
   v+=2 if count>=4 or not ranks else 0
   if count:why=f'{label}，上限和额外分各+{count//2}'
  if name=='壮大' and count>=4:v+=2;why=label+'，抽同花赚金加上限'
  if own&FLOW:v+=2
  if name=='变形' and not critical:v+=1
 if name=='同化' and deck and count<sum(t!='多彩' for i,n,t,h in deck):
  v=0;why='整副同花后才加分'
 if name=='忌惮':
  if ranks and sum(n in ('A','2','3') for n in ranks)*2>=len(ranks):v+=3;why='小牌多，可多抽，但也帮对手'
  elif not fam['多抽']:v-=3;why='全桌加上限，缺小牌支撑'
 if name=='歌利亚' and ranks and sum(n.isdigit() for n in ranks)*2<len(ranks):
  v-=4;why='数字牌偏少，A和肖像不加'
 if (name in BURST and fam['多抽']>=2) or (f=='多抽' and '虚张声势' in own):
  v-=4;why='多抽与快速冲分冲突'
 if f=='纯7' and name not in {'7的解放','7的执着','7的引力','7的挽歌'} and ranks and '7' not in ranks and not fam[f]:
  v-=3;why='牌库还没有7'
 if name=='列王' and ranks and not rules.FACES.intersection(ranks):
  v-=5;why='牌库没有肖像牌'
 if name in {'集群','积累'} and own&FLOW:v+=1
 if used>=3 and name not in rules.EXTRA and f not in ('经济','通用','上限') and not fam[f]:
  v-=3;why='只剩一槽，转型成本高'
 if critical:
  if name in ('金块增殖','永续支票','不义之财','7的赠物'):return -10,'只赚后续金币，先跳过'
  if name in ('数值膨胀','容器扩张','复生','命结','虚张声势'):v+=3
  if name=='孤注一掷':v=12;why='本轮冲分，之后无收入'
 return v,why

def shelf_rank(name,own,deck,choice,critical,slots,fee,price,rivals,build=None):
 # Scores compare choices on this shelf. Unknown future rolls have no assumed odds.
 value,why=rank(name,own,deck,choice,critical,build)
 net=value-price
 used=max(len(own-rules.EXTRA),int(slots) if slots.isdigit() else 0)
 if name=='忌惮' and any({'双生子','簇拥','众魂'} & set(tags) for tags in rivals):
  net-=2;why='对手走多抽，全桌加上限也帮他'
 if not critical and name=='金块增殖' and used>=2 and '孤注一掷' not in own:
  net=min(net,4-price)
 build=build or builds.assess(own,deck,choice)
 delta,note=builds.fit(build,name,own,used,critical)
 if not critical and used==3 and rules.RULES[name][0]=='经济' and name not in rules.EXTRA:
  return min(net,0),'最后一槽优先补战力'
 if delta<=-10:return min(0,net+delta),note
 if value>0 and delta:
  net+=delta
  if not why.startswith(tuple(SUITS)) and '对手' not in why:why=note+' · '+why.split('，')[0]
 if critical or name in rules.EXTRA:return net,why
 if used==3 and net==1:
  return 0,'最后一槽留给更强的搭配'
 if used==0 and fee=='0':
  if name=='列王' and not deck and price>=3:
   return 0,'尚未确认肖像数量，先留槽'
  if net==1:return 0,'收益偏低，先留首个槽位'
 return net,why

def reserve_branch(options,build,own,cash,critical,items):
 # The shop has already filtered out occupied slots, duplicates and unread prices.
 if cash is None or critical or '孤注一掷' in own or build.route!='同花':return None
 support=own & (builds.FLUSH-{'汇聚'})
 if not support or (len(support)<2 and build.count<4):return None
 offers=[a for a in options if a[2]=='分支' and a[0]>0]
 if not offers:return None
 best=min(offers,key=lambda a:(a[3],not a[4],a[1]))
 if best[3]<=cash or any(locked and i!=best[1] for i,_,_,locked in items):return None
 return best

def lockable(a,cash,critical,own):
 net,_,name,price,_,_=a
 return (cash is not None and not critical and '孤注一掷' not in own
         and name in rules.RULES and net>=2 and 0<price-cash<=2)

def pair_bonus(options,own,gold,slots):
 # Only suggest a pair when both can be bought on this shelf.
 if not gold.isdigit() or not slots.isdigit() or max(int(slots),len(own-rules.EXTRA))>2:
  return options
 result=[]
 for a in options:
  v,i,n,p,locked,why=a
  for w,j,m,q,_,_ in sorted(options,key=lambda b:(-b[0],b[3],b[1])):
   if n==m or min(v,w)<=0 or p+q>int(gold):continue
   pair={n,m}
   if pair<=FLOW or pair=={'歌利亚','虚张声势'}:
    result.append((v+2,i,n,p,locked,f'搭{m}现价合计{p+q}金，买后核价'))
    break
  else:result.append(a)
 return result

def plan(own,deck,choice,critical,build=None):
 b=build or builds.assess(own,deck,choice)
 goal='、'.join([n for n in b.cores if n not in own][:2])
 note='优先本轮生存' if critical else '常规槽满，找附加祝福' if len(own-rules.EXTRA)>=4 else '留意 '+goal if goal else '按牌库和折扣选购'
 return b.label+'  ·  '+note,b.note

import os,urllib.parse
PROVIDER=os.environ.get('ORACLE_MODE','local')
AI_NAME=('DeepSeek' if urllib.parse.urlsplit(os.environ.get('ORACLE_URL','')).hostname=='api.deepseek.com' else 'API') if PROVIDER=='api' else '本地AI'
GUIDE='四人21点，只有第一不扣血。S黑桃D方片C梅花H红桃，?或缺失项为未知。只信可见信息，估分不保证最终名次。祝福的点数、上限和风险已经本地试算，不要重复叠加。'
def compact(data):
 return json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def effects(names):
 return {name:rules.RULES[name][3] for name in sorted(names) if name in rules.RULES}

class DirectOnly(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def request(prompt,allowed,timeout):
 remote=PROVIDER=='api'
 url=os.environ.get('ORACLE_URL','' if remote else 'http://127.0.0.1:11435').strip().rstrip('/')
 model=os.environ.get('ORACLE_MODEL','' if remote else 'qwen3.5:9b-q4_K_M')
 loc=urllib.parse.urlsplit(url)
 if not model or not loc.hostname or loc.username or loc.password or loc.query or loc.fragment:raise ValueError('endpoint')
 loopback=loc.hostname in ('localhost','127.0.0.1','::1')
 if loc.scheme!='https' and not (loopback and loc.scheme=='http'):raise ValueError('scheme')
 headers={'Content-Type':'application/json'}
 if remote:
  key=os.environ.get('ORACLE_TOKEN','').strip()
  if key:headers['Authorization']='Bearer '+key
  if not url.endswith('/chat/completions'):url+='/chat/completions'
  data=dict(model=model,stream=False,messages=[dict(role='system',content='只输出一个JSON对象，格式为{"pick":1}。pick必须是候选编号之一。'),dict(role='user',content=prompt+' 可选编号'+str(allowed))])
  if loc.hostname=='api.deepseek.com' and model=='deepseek-flash':
   data.update(thinking={'type':'disabled'},max_tokens=64,response_format={'type':'json_object'})
 else:
  if not loopback:raise ValueError('local only')
  schema={'type':'object','properties':{'pick':{'type':'integer','enum':allowed}},'required':['pick'],'additionalProperties':False}
  data=dict(model=model,think=False,stream=False,keep_alive='3m',format=schema,
            options=dict(num_ctx=2048,num_thread=4,num_predict=20,temperature=0),messages=[dict(role='user',content=prompt)])
  url+='/api/chat'
 req=urllib.request.Request(url,json.dumps(data,ensure_ascii=False).encode(),headers)
 with urllib.request.build_opener(urllib.request.ProxyHandler({}),DirectOnly()).open(req,timeout=timeout) as response:
  body=json.loads(response.read(65536))
  content=(body['choices'][0] if remote else body)['message']['content'].strip()
  if content.startswith('`' * 3):content=content.strip('`').removeprefix('json').strip()
  pick=json.loads(content)['pick']
 if type(pick)!=int or pick not in allowed:raise ValueError('candidate')
 return pick

class Advisor:
 def __init__(self,enabled):
  self.failure=None
  self.enabled=enabled
  self.busy=False
  self.cached={}
  self.last=None
  self.retry=0
  self.last_phase=None
  self.next_call=0
  if enabled and PROVIDER!='api':self.start('',[1])
 def start(self,key,ids):
  self.busy=True
  self.next_call=time.monotonic()+.65
  def worker():
   try:
    result=request(key or '预热，选1',[*ids],6 if key else 45)
    self.failure=None
    if key:
     if len(self.cached)>=32:self.cached.pop(next(iter(self.cached)))
     self.cached[key]=result
   except Exception as exc:
    # Never log a URL, headers, model prompt or server response.
    code=getattr(exc,'code',None)
    self.failure='模型复核 '+type(exc).__name__+(f' {code}' if type(code)==int else '')
    self.retry=time.monotonic()+15
   finally:self.busy=False
  threading.Thread(target=worker,daemon=True).start()
 def vote(self,phase,prompt,ids):
  if not self.enabled:return None,'本地规则'
  if prompt in self.cached and self.cached[prompt] in ids:return self.cached[prompt],AI_NAME
  now=time.monotonic()
  if now<self.retry:return None,'AI暂不可用，按规则'
  stable=self.last==prompt and self.last_phase==phase
  self.last=prompt
  self.last_phase=phase
  if stable and not self.busy and now>=self.next_call:
   self.start(prompt,ids)
  return None,AI_NAME+'分析中，先按规则'

 def battle(self,facts,action,epoch):
  names=set(facts['祝福'])
  for row in facts['对手']:names.update(row['祝福'])
  prompt=(GUIDE+'你决定当前抽牌还是停牌。比较再抽后的分布、失去结算奖励的风险、对手继续追分能力和淘汰风险。'
          '对手牌型可能不完整。只有已确认可用的保护可以依赖。返回实际动作编号。'
          +compact({'对局':epoch,'局面':facts,'规则':effects(names),'动作':[action.title,action.alternative]})
          +' 动作从1开始编号，1是第一项，2是第二项。')
  return self.vote('抽停',prompt,[1,2])

 def choose(self,options,own,deck,choice,s,critical,rivals,opponents=(),skip='',epoch=0):
  if not self.enabled:return None,'本地规则'
  if not options or (len(options)<2 and not skip):
   self.shop_review=None
   if time.monotonic()<self.retry:return None,'AI暂不可用，按规则'
   return None,'无需复核'
  b=builds.assess(own,deck,choice)
  names=set(own)|{a[2] for a in options}
  for tags in rivals:names.update(tags)
  offers=[(i,n,p,why) for v,i,n,p,l,why in options]
  ids=[a[1] for a in options]
  if skip:
   offers.append((0,skip,0,'为目标留槽'))
   ids.append(0)
  state={'对局':epoch,'构筑':s.get('route',b.label),'目标':s.get('goal',b.note),'本排判断':s.get('outlook',{}),'余额':s['gold'],'刷新费':s['fee'],
         '槽位':s['slots']+'/4','已拥有':sorted(own),'选色':{k:v for k,v in choice.items() if k not in s.get('recommended',{})},'曾建议花色':s.get('recommended',{}),'需即时补强':critical,
         '阶段':s.get('stage',''),'上次牌库':[rules.SUIT[i]+n+t for i,n,t,h in deck or ()],
         '上轮对手':opponents,'上轮各家祝福':rivals,'规则':effects(names),'候选(编号,商品,价格,依据)':offers}
  # Freeze the request across cosmetic changes and late OCR of the cap.
  # A different price, legal action, deck or urgency must start a fresh vote.
  signature=compact([epoch,s.get('shop_round'),s.get('items'),s['gold'],s['slots'],s['fee'],
                     sorted(own),choice,state['上次牌库'],critical,state['阶段'],state['构筑'],
                     rivals,opponents,sorted((i,n,p) for i,n,p,why in offers)])
  previous=getattr(self,'shop_review',None)
  observed={'hp':s['hp']} if s.get('hp') is not None else {}
  if previous and previous[0]==signature and all(previous[2].get(k,v)==v for k,v in observed.items()):
   previous[2].update(observed)
   return self.vote('商店',previous[1],ids)
  state['进店轮次']=s.get('shop_round')
  prompt=GUIDE+'决定现在的商店动作。结合对手、牌型和祝福，保护构筑槽位，避免杂牌稀释；残局优先本轮生存。只选合法候选的原编号。'+compact(state)
  self.shop_review=(signature,prompt,observed)
  return self.vote('商店',prompt,ids)
