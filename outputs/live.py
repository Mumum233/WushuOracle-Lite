import cv2 as cv,numpy as np
def split(im,k):
 x,y,w,h=[(620,424,56,25),(674,464,34,23),(625,235,47,23),(503,335,52,24),(741,335,52,24)][k]
 a=im[y:y+h,x:x+w]
 mask=(a.min(2)>(115 if k==1 else 165)).astype('uint8')
 parts=[]
 for u,v,w,h,n in sorted(cv.connectedComponentsWithStats(mask)[2][1:].tolist()):
  if h>=(11 if k==1 else 15) and w>=5:
   parts.append(cv.resize(mask[v:v+h,u:u+w].astype('float32'),(16,20),interpolation=cv.INTER_AREA))
 return parts
import sys,re
from recognition import scan,base,back,score
import card_changes
cv.setNumThreads(2)
bank=dict(np.load(base/'turns.npz'))
digits={}
for cap in (False,True):
 pairs=[(k[2],v) for k,v in bank.items() if k.startswith('d') and (k[1]=='1')==cap]
 digits[cap]=np.array([n for n,_ in pairs]),np.stack([z for _,z in pairs])
def number(im,k):
 labels,arr=digits[k==1]
 a=split(im,k)
 if not 1<=len(a)<=2:return None
 if k==0 and len(a)==1:
  # A lone digit is centered. Reject a partial pair during dimming.
  xs=np.where(im[424:449,620:675].min(2)>165)[1]
  if len(xs) and abs((int(xs.min())+int(xs.max()))/2-27)>8:return None
 s=''
 for z in a:
  err=np.mean(abs(arr-z),axis=(1,2))
  i=err.argmin()
  if err[i]>.17 or err[labels!=labels[i]].min()-err[i]<.035:
   if k==1 and len(a)==2:
    import chinese_ocr as ocr
    value=ocr.number(im[465:487,674:708,1])
    if value!='?' and len(value)==2 and int(value)>=15:return int(value)
   return None
  s+=labels[i]
 return int(s) if len(s)==1 or s[0]!='0' else None
def percent_parts(a):
 m=(a<98).astype('uint8')
 pieces=[]
 for x,y,w,h,n in sorted(cv.connectedComponentsWithStats(m)[2][1:].tolist()):
  if 9<=x<=30 and 5<=w<=13 and 12<=h<=18:
   pieces.append(cv.resize(m[y:y+h,x:x+w].astype('float32'),(16,20),interpolation=cv.INTER_AREA))
 return pieces
library=[]
for key,a in bank.items():
 if key.startswith('risk') and len(key)==6:
  parts=percent_parts(a)
  if len(parts)==2:library.extend(zip(key[4:],parts))
def risk(g):
 area=g[596:672,1050:1110]
 def locate(k):
  _,v,_,(x,y)=cv.minMaxLoc(cv.matchTemplate(area,bank[k],5))
  return v,k,x,y
 v,color,x,y=max(map(locate,['hint','red']))
 if v<.76 or abs(x-4)>3:return None
 patch=g[596+y:625+y,1139:1200]
 (a,k),(b,_)=sorted([(cv.minMaxLoc(cv.matchTemplate(patch,bank[k],5))[1],k) for k in bank if k.startswith('risk')],reverse=True)[:2]
 # A shared percent sign can dominate the whole-patch match.
 whole=int(k[4:]) if a>.91 and a-b>.045 else -1
 if whole in (0,100):return whole
 if whole in (-1,50) and cv.minMaxLoc(cv.matchTemplate(patch,status_images['digits60'],5))[1]>.94:return 60
 if whole<0:
  import chinese_ocr as ocr
  text,confidence=ocr.checked(patch)
  if confidence>.97 and re.fullmatch(r'(?:[1-9]?[0-9]|100)%',text):
   return int(text[:-1])
 # Red warnings use light digits against a dark background.
 text_patch=patch[:,2:-2]
 if color=='red':text_patch=np.where(text_patch>155,0,255).astype('uint8')
 parts=percent_parts(text_patch)
 if len(parts)!=2:return whole
 result=''
 for z in parts:
  errs=sorted((np.abs(z-t).mean(),n) for n,t in library)
  loss,n=errs[0]
  if loss>.135 or min(d for d,j in errs if j!=n)-loss<.04:return whole
  result+=n
 return int(result) if not result.startswith('0') else whole
table=dict(np.load(base/'table.npz'))
from reminder import Reminder
import rules
from session15 import Session
session=Session(sys.argv)
reminder=Reminder()
panel=[]
from strategy import Strategy
strategist=Strategy()
def display(im):
 panel.clear()
 reminder.change=None
 context.review_frame={}
 context.insights=None
 context.market=None
 context.effect_options=()
 context.change_summary=''
 context.focus=None
 context.detail=""
 session.sync(context)
 lines=advise(im)
 if context.market is None:context.shelf_snapshot=None
 if context.review_frame.get('页面')!='资料':
  context.scroll_cache.clear()
  reminder.scroll_cache.clear()
 if '--panel' not in sys.argv:return lines
 if (reminder.round_number is None and context.review_frame.get('页面') in ('商店','对战')
     and getattr(reminder,'round_attempts',0)<3):
  reminder.round_attempts=getattr(reminder,'round_attempts',0)+1
  try:
   from review_log import position
   reminder.round_number=position(im[13:44,138:246,1])[0] or position(im[21:52,146:254,1])[0]
  except Exception:pass
 session.publish(context,reminder)
 names=sorted(context.effective())
 extra=panel or ['实时建议','','','','']
 shop_open=panel and panel[0]=='商店'
 footer=context.shopinfo if shop_open else reminder.lines()
 if '--coach' in sys.argv and not shop_open:
  footer=getattr(context,'insights',None) or ['选看对手资料','先看自己的牌库，更新抽牌概率','有威胁时再查看领先者的祝福','无需每轮打开六页']
 result=lines+extra+['  '.join(names[:4]),'  '.join(names[4:])]+footer+[context.detail]
 if '--strategy' in sys.argv:
  battle_open=bool(panel and panel[0].startswith(('发牌预判','对战')))
  try:result+=strategist.observe(context,reminder,advisor,context.market,battle_open,context.focus)
  except Exception as ex:
   context.review_frame['构筑异常']=type(ex).__name__
   result+=['整局方向暂不可用','即时建议仍可用','','','','','']
  if context.change_summary:
   result[16]=context.change_summary+' · 当前牌库'
   result[17]=' · '.join(context.effect_options)
 if shop_open and '--strategy' in sys.argv and '--build-ui' in sys.argv:
  result+=context.build_ui
 return result
status_images=dict(np.load(base/'status15.npz'))
def life(im):
 g=im[:,:,1]
 def corr(area,k):return cv.minMaxLoc(cv.matchTemplate(area,status_images[k],5))[1]
 (a,penalty),(b,_),_=sorted([(corr(g[19:54,375:455],'loss'+str(i)),i) for i in (1,2,3)],reverse=True)
 # Older penalty templates clip the last digit. Include the complete x3.
 full3=corr(g[19:54,375:455],'full3')
 if full3>.93 and (penalty==3 or full3>a):penalty=3
 elif a<.79 or a-b<.045:
  if max(a,full3)<.82:return None
  import chinese_ocr as ocr
  text,conf=ocr.checked(g[24:48,421:453])
  if conf<.95 or not re.fullmatch('[xX×][123]',text):return None
  penalty=int(text[-1])
 flags=[]
 for i in range(10):
  x=578+i*22; area=g[645:683,x-15:x+16]
  full=corr(area,'life1');empty=corr(area,'life0')
  if max(full,empty)<.60 or abs(full-empty)<.065:return None
  flags.append(full>empty)
 if not flags[0] or flags!=sorted(flags,reverse=True):return None
 return sum(flags),penalty
def opponent_limit(im,i):
 result=_template_limit(im,i)
 if result is not None:return result
 x,y=[(670,266),(550,372),(792,372)][i]
 import chinese_ocr
 raw=chinese_ocr.number(im[y:y+20,x:x+32,1])
 return int(raw) if raw.isdigit() and len(raw)==2 else None

def _template_limit(im,i):
 x,y=[(670,266),(550,372),(792,372)][i]
 mask=(im[y:y+20,x:x+32].min(2)>109).astype('uint8')
 labs,arr=digits[True]
 text=''
 for u,v,w,h,n in sorted(cv.connectedComponentsWithStats(mask)[2][1:].tolist()):
  if h<10 or w<4:continue
  z=cv.resize(mask[v:v+h,u:u+w].astype('float32'),(16,20),interpolation=cv.INTER_AREA)
  err=np.mean(abs(arr-z),axis=(1,2));j=err.argmin()
  if err[j]>.21 or err[labs!=labs[j]].min()-err[j]<.035:return None
  text+=labs[j]
 return int(text) if len(text)==2 and int(text)>=10 else None

import endgame,opponents
def battle(im,r,preview=False):
 # A confirmed return to round one invalidates the previous match.
 first=cv.minMaxLoc(cv.matchTemplate(im[19:55,141:189,1],bank['round1'],5))[1]
 if first>.9 and getattr(context,'past_first',False):
  epoch=context.epoch+1
  context.__init__()
  context.epoch=epoch
  reminder.__init__()
 elif .38<first<.8:
  context.past_first=True
 reminder.table(im)
 me,cap,*opp=[number(im,i) for i in range(5)]
 hp=life(im)
 health=endgame.update(context,im,hp,reminder.eliminated)
 context.known_life=hp is not None
 context.critical=bool(hp and hp[0]<=hp[1])
 context.rival_caps=[opponent_limit(im,i) for i in range(3)]
 bust=[]
 for x,y in [(629,230),(507,328),(746,328)]:
  a=im[y:y+34,x:x+39].astype('int16')
  bust.append(reminder.eliminated[len(bust)]>=2 or ((a[:,:,2]-a[:,:,1])>70).mean()>.15)
 from handrules import badges
 bonus_data=badges(im)
 context.review_frame={'页面':'对战','预判':preview,'原始点数':[me]+opp,'原始上限':[cap]+context.rival_caps,
                       '画面加分':list(bonus_data),'超限或淘汰':bust,'画面爆牌率':r,'已计算':False}
 tag=back(im)
 rows=opponents.describe(im,context,reminder.archive,opp,bust,bonus_data)
 context.table_rows=rows
 context.opponents=[row for row in rows if not row['爆牌']]
 for i,row in enumerate(rows):
  if row['估分'] is not None:bonus_data[i+1]=row['估分']-row['点数']
 if '--panel' in sys.argv:
  mods=bonus_data[1:]
  phase='发牌预判' if preview else '对战'
  if hp:phase+=f' 我{hp[0]} 扣{hp[1]} {health} {context.stage}'
  elif health:phase+=' '+health
  if context.stopped[0]:phase=phase.replace('发牌预判','对战')
  panel.extend([phase,'对手可见点数    ·    我的牌背 '+(tag or '未知')])
  threats=[]
  for seat,n,lost,add in zip(['上家','左家','右家'],opp,bust,mods):
   detail='未读到点数' if n is None else '已爆牌' if lost else f'{n} + {add} = {n+add}' if add else str(n)
   i=len(panel)-2
   record=reminder.archive[i]
   tags=record['owned']
   if reminder.eliminated[i]>=2:detail='已淘汰'
   elif n is not None and not lost:
    cap_i=context.rival_caps[i]
    detail=str(n)+(f'/{cap_i}' if cap_i else '')+(f' → {n+add}' if add else '')
   deck=record['deck'] or []
   desc='    '+str(sum(n!='?' for _,n,_,_ in deck))+'张' if deck else ''
   desc+='  '+' '.join(sorted(tags)[:2])
   if not lost and n is not None:
    row=rows[i]
    threat_score=row['估分']
    if row.get('手牌快照') and not context.stopped[i+1] and cap_i:
     from handrules import simulate
     visible=[(card[1:],card[0]) for card in row['手牌快照']]
     draws,p,_,_=simulate(n,cap_i,visible,tags,deck,'',-1,{},set())
     if draws:desc=f'  快照超限约{p}%'
    msg=shopguide.threat(seat,n,row['已计加分'],tags,deck,desc)
    if threat_score>n+row['已计加分']:msg=f'{seat} 按已读手牌，停牌估分{threat_score}'
    if context.stopped[i+1]:msg=f'{seat}已停牌 · 估分{threat_score}，留意结算加分'
    threats.append((threat_score,msg))
   if reminder.eliminated[i]>=2:desc=''
   if not lost and context.stopped[i+1]:detail+=' 已停牌'
   if context.rival_hp[i]:detail+=f' {context.rival_hp[i]}血'
   panel.append(seat+'   '+detail+desc)
  notes=[m for _,m in sorted(threats,reverse=True)]
  context.insights=['当前威胁 · 按可见分排序']+(notes+['']*3)[:3]
 if me is not None and cap is not None and cap>=15:
  context.rivals=[a['owned'] for a in reminder.archive]
  context.hp=hp
  context.reads=scouting.read_all(reminder)
  context.advisor=advisor
  result=context.evaluate(im,me,cap,opp,bust,r,preview,tag,bonus_data)
  context.review_frame['已计算']='规则建议' in context.review_frame
  contenders=[(v+bonus_data[i+1],i) for i,v in enumerate(opp) if v is not None and not bust[i]]
  if contenders:
   points,i=max(contenders)
   if abs(points-getattr(context,'score_now',me))<=6:context.focus=i
  return result
 return ['点数未读全，暂缓判断','请保持点数和上限可见','基础爆牌 '+('未知' if r<0 else str(r)+'%')]
from handrules import Context
context=Context()
import planner,shopguide,builds,adaptive,scouting
advisor=planner.Advisor("--qwen" in sys.argv and __name__=="__main__")
family={n:v[0] for n,v in rules.RULES.items()}
def shop(s):
 context.review_frame={'页面':'商店'}
 context.market=s
 new_shop=not context.in_shop
 if new_shop:
  context.last_rivals=[sorted(a['owned']) if reminder.eliminated[i]<2 else [] for i,a in enumerate(reminder.archive)]
  context.last_opponents=context.opponents
  context.last_critical=context.critical
 reminder.shop()
 epoch=context.epoch
 context.visit(s)
 if context.epoch!=epoch:
  reminder.__init__()
  context.last_rivals=[[],[],[]];context.last_critical=False;context.last_table=None
 if reminder.mode=='shop':
  for i,a in enumerate(reminder.archive):
   if a['owned'] and len(context.last_rivals)==3:
    context.last_rivals[i]=sorted(set(context.last_rivals[i])|a['owned'])
    for row in context.last_opponents:
     if row.get('位置')==('上家','左家','右家')[i]:row['祝福']=context.last_rivals[i]
 owned=context.effective();gold=s['gold'];fee=s['fee'];slots=s['slots']
 critical=endgame.market(context,s)
 s['stage']=context.end_label
 deck=context.evidence()
 choice=context.suits.for_build(context)
 s['recommended']={k:v for k,v in choice.items() if k not in context.choice}
 if new_shop or context.book.epoch!=context.epoch:context.book.begin(context.epoch)
 s['shop_round']=context.book.round
 plan=adaptive.Market(context,reminder,s,critical)
 build=plan.base
 s['route'],s['goal']=build.label,build.note
 s['outlook']={'局势':context.market_pressure,'追求':plan.targets,'连续未见':plan.misses,'低于预留':plan.edge,'预留':plan.reserve,
               '对手祝福推测':scouting.summary(plan.reads),'血量':s.get('hp'),'上限':plan.limit}
 head=f'商店  {gold} 金   刷新 {fee}   槽 {slots}/4'
 complete_deck=context.shopdeck or context.deck
 full_suit=False
 if build.route=='同花' and build.suit:
  if context.suit_totals:
   code=rules.SUIT[planner.SUITS.index(build.suit)]
   full_suit=context.suit_totals.get(code,0)==sum(context.suit_totals.values())>0
  elif complete_deck:
   full_suit=all(planner.SUITS[i]==build.suit or t=='多彩' for i,n,t,h in complete_deck)
 options=[]
 for i,n,p,locked in s['items']:
  if not p.isdigit() or n in owned or n=='?':continue
  if n not in family:
   value,why=shopguide.offer(n,owned,deck,choice,build)
   if n=='花色变化' and build.route=='同花':
    if full_suit:value,why=0,'已全'+build.suit
    elif build.count_source=='morph' and build.count==build.total:
     value,why=0,'变形预计补齐，先别买改色'
    elif context.suit_totals and build.count<build.total:
     value,why=7,'把异色转成'+build.suit
   if plan.tentative and plan.used>=2 and build.route=='同花' and (n in ('花色变化','随机变化') or n.endswith('牌包')):
    value=min(value,1)
    why='未见同花配套，先补战力'
   if '孤注一掷' not in owned or not gold.isdigit() or int(p)<=int(gold):
    options.append((value-int(p),i,n,int(p),locked,why))
   continue
  if n not in rules.EXTRA and (not slots.isdigit() or int(slots)>=4 or len(owned-rules.EXTRA)>=4):continue
  net,why=planner.shelf_rank(n,owned,deck,choice,critical,slots,fee,int(p),getattr(context,'last_rivals',[]),build)
  raw=planner.rank(n,owned,deck,choice,critical,build)[0]
  net,why=plan.weigh(n,int(p),net,why,raw)
  if '孤注一掷' in owned and gold.isdigit() and int(p)>int(gold):continue
  options.append((net,i,n,int(p),locked,why))
 if critical:
  options=[item for item in map(plan.immediate,options) if item is not None]
 options=planner.pair_bonus(options,owned,gold,slots)
 options.sort(key=lambda a:(-a[0],a[3],a[1]))
 affordable=[a for a in options if gold.isdigit() and a[3]<=int(gold) and a[0]>0]
 # Every affordable, compatible purchase may compete with a legal pass.
 choices=[a for a in affordable if not any(b[2]==a[2] and (b[3],b[1])<(a[3],a[1]) for b in affordable)]
 missing=[str(i) for i,n,p,_ in s['items'] if n=='?' or not p.isdigit()]
 cash=int(gold) if gold.isdigit() else None
 refresh=shopguide.refresh(cash,fee,critical,owned,missing,slots)
 if build.count_source=='morph' and build.count==build.total:
  s['outlook']['变形']='预计已补齐，跳过付费改色'
 if cash==0 and not missing:refresh='金币已用完，结束购买'
 if cash and plan.edge and not critical and not missing:refresh=f'攒钱，结束购买 · 再刷不足{plan.reserve}金'
 if cash and plan.misses>=3 and plan.paid and not critical and not missing:refresh='不再追刷，攒钱或改牌'
 pass_action=refresh if not critical and not missing and slots.isdigit() and fee.isdigit() and cash is not None and not (plan.ready and affordable) else ''
 s['outlook']['可转']={n:r for n,r in plan.candidates.items() if any(a[2]==n for a in choices)}
 s['outlook']['短程估分变化']={a[2]:plan.values[a[2]] for a in choices if a[2] in plan.values}
 first_check=bool(plan.opening and not deck and not owned and slots=='0' and fee=='0' and not critical and affordable and
                  affordable[0][2] in family and affordable[0][2] not in rules.EXTRA and
                  not plan.pairs and '核价' not in affordable[0][5] and not missing)
 reserved=planner.reserve_branch(options,build,owned,cash,critical,s['items'])
 if reserved:
  best=reserved
  pick,status=None,'同花核心优先'
  passed=propose=False
 else:
  pick,status=advisor.choose([] if first_check else choices,owned,deck,choice,s,critical,getattr(context,'last_rivals',[]),context.last_opponents,pass_action,context.epoch)
  passed=pick==0 and bool(pass_action)
  best=next((a for a in choices if a[1]==pick),None) or (affordable or options or [None])[0]
  if not affordable:
   best=next((a for a in options if planner.lockable(a,cash,critical,owned)),best)
  propose=bool(affordable and not passed and not first_check)
 context.review_frame.update({'报价比较（净值、编号、名称、价格、锁定、理由）':options,
   '可买编号':[v[1] for v in choices],'复核状态':status,'复核建议编号':pick,
   '锁定建议编号':reserved[1] if reserved else None,
   '优选编号':best[1] if propose else None,'优先查看牌库':first_check})
 plan.decide(best,choices,propose)
 build=plan.preview
 route,suit=planner.plan(owned,deck,choice,critical,build)
 if not critical and plan.used<4:
  goals=([best[2]] if propose and best[2] in family and best[2] not in rules.EXTRA else [])
  goals.extend(n for n in build.cores if n not in owned and n not in goals and n not in plan.blocked)
  if goals:route=build.label+' · 留意 '+'、'.join(goals[:min(2,4-plan.used)])
 if not slots.isdigit() and any(n in family and n not in rules.EXTRA for _,n,_,_ in s['items']):
  refresh='先核对祝福槽，暂不刷新'
 if '--panel' in sys.argv:
  panel.extend(['商店','优先级  ·  按当前余额和构筑'])
  ordered=([best] if best else [])+[a for a in options if a!=best]
  rows=[];skip=[]
  for net,i,n,p,lock,reason in ordered:
   if net<=0:
    skip.append(f'{i}号{n}')
    continue
   action='选'
   if cash is not None and p>cash:
    action='已锁' if lock else '优先锁' if reserved and i==reserved[1] else '可锁' if planner.lockable((net,i,n,p,lock,reason),cash,critical,owned) else '余额不足'
   rows.append(f'{len(rows)+1}. {i}号 {n} {p}金  '+(action if action!='选' else reason))
  listed={a[1] for a in options}
  skip.extend(f'{i}号{n}' for i,n,p,l in s['items'] if i not in listed and n!='?' and p.isdigit())
  panel.extend((rows+['']*3)[:3])
  flow,note=build.route,build.note
  if critical:route=build.label+' · '+context.end_label.split(' · ')[0]
  follow=refresh
  if propose:
   remain=cash-best[3]
   filled=max(int(slots) if slots.isdigit() else 4,len(owned-rules.EXTRA))+int(best[2] in family and best[2] not in rules.EXTRA)
   second=next((a for a in choices if a!=best and a[3]<=remain and
                (a[2] not in family or a[2] in rules.EXTRA or filled<4)),None)
   if missing:follow='先核对剩余商品，暂不刷新'
   elif best[2] in plan.pairs:follow=f'买后余{remain}金 · 核对{plan.pairs[best[2]]}新价'
   elif build.route!=plan.base.route:follow=f'买后余{remain}金 · 按新路线重新选购'
   elif second and second[2] in family:follow=f'买后余{remain}金 · 核对{second[1]}号新价'
   elif second:follow=f'买后余{remain}金 · 再看{second[1]}号{second[2]}'
   elif best[2] in family and any(a!=best and a[0]>0 and a[2] in family and
        (a[2] in rules.EXTRA or filled<4) for a in options):
    follow=f'买后余{remain}金 · 先核价再决定刷新'
   elif remain==0:follow='买后金币用完，结束购买'
   elif fee=='0':follow=f'买后余{remain}金 · 无其他目标再免费刷'
   elif not critical and fee.isdigit() and remain-int(fee)<(2 if filled>=4 else plan.reserve):follow=f'买后余{remain}金 · 不再付费刷新'
   else:follow=f'买后余{remain}金 · '+shopguide.refresh(remain,fee,critical,owned,missing,slots)
  if flow=='同花' and slots=='4':route=build.label+' · 补同色，减少杂色'
  if missing and not affordable:follow='先核对商品，暂不刷新'
  if not s['items']:follow='等商品加载，暂不刷新'
  if cash==None:follow='先核对余额'
  if '--build-ui' in sys.argv:
   context.build_ui=shopguide.overview(s,owned,deck,choice,critical,best[1] if propose else None,build,plan.blocked)
   if propose and best[2] in family and best[2] not in rules.EXTRA:
    listed=context.build_ui[1].split()
    if plan.used<4:
     context.build_ui[1]=' '.join(([n for n in listed if n in owned]+[best[2]]+[n for n in listed if n not in owned and n!=best[2]])[:4])
     context.build_ui[2]=' '.join(n for n in context.build_ui[2].split() if n not in context.build_ui[1].split())
   context.build_ui[0]=context.end_label.split(' · ')[0] if critical else build.label
  if plan.message:note=plan.message
  if plan.alternative and not critical and len(note)<=17:note+=' · 备选'+plan.alternative
  if critical:note=context.end_label
  if first_check:
   follow='打开自己的牌库，先确认开局方向'
   panel[1]='暂列备选 · 先看牌库再买'
  if passed:
   follow=note
   panel[1]='本排备选 · AI建议先跳过'
  context.shopinfo=[route,note,follow,status]
  context.detail=('跳过 '+'、'.join(skip[:3]) if skip else '暂未发现明显冲突')
  if build.count_source=='morph' and build.count==build.total and any(n=='花色变化' for i,n,p,l in s['items']):
   context.detail='变形预计补齐，跳过付费改色'
  if missing:context.detail='待核对 '+'、'.join(missing)+'号，先别刷新'
 if reserved:
  _,i,name,price,locked,why=reserved
  action='已锁' if locked else '优先锁定'
  if '--panel' in sys.argv:
   panel[1]='同花核心优先 · 留金买分支'
   context.shopinfo[2]=f'还差{price-cash}金，留钱到下轮'
  return [head,f'{action} {i}号 {name} {price}金',why]
 if (critical and not affordable and not missing and cash and fee.isdigit() and int(fee)>=cash
     and build.route=='同花' and any(n.endswith('牌包') for i,n,p,l in s['items'])
     and all(int(p)>cash or (n.endswith('牌包') and not n.startswith(build.suit)) for i,n,p,l in s['items'])
     and not (best and planner.lockable(best,cash,critical,owned))):
  why='跳过杂色包，刷新后买不起' if int(fee)==cash else '跳过杂色包，余额不够刷新'
  if '--panel' in sys.argv:
   context.shopinfo[2]=why
   context.detail=why
  return [head,'保住同花，结束购买',why]
 if not affordable and not missing and cash==0 and s['items']:
  return [head,'金币已用完，结束购买','本排无免费补强']
 if (not affordable and not missing and cash is not None and fee.isdigit() and int(fee)>=cash>0
     and full_suit
     and any(n=='花色变化' for i,n,p,l in s['items'])
     and not (best and planner.lockable(best,cash,critical,owned))):
  costly=next((f'{n}{p}金' for i,n,p,l in s['items'] if n in rules.EXTRA and int(p)>cash),'')
  why=(costly+'，' if costly else '')+'刷新后没钱买牌'
  if '--panel' in sys.argv:
   context.shopinfo[0]=build.label+' · 已全同花'
   context.shopinfo[2]=why
   context.detail='牌库已全同花，跳过花色变化和异色包'
  return [head,'已全'+build.suit+'，结束购买',why]
 if (build.route=='爆牌' and not affordable and not missing and s['items'] and cash is not None
     and fee.isdigit() and int(fee)>=cash and int(fee)>0 and all(n not in family for i,n,p,l in s['items'])):
  why='刷新后没钱购买，保留现有牌型'
  if '孤注一掷' in owned:why='孤注一掷无后续收入，留金等直接补强'
  if '--panel' in sys.argv:
   context.shopinfo[2]=why
   context.detail='本排没有能直接增强爆牌流的商品'
  return [head,'爆牌流 · 跳过本排，结束购买',why]
 if passed:return [head,status+' · '+pass_action,build.note]
 if first_check:return [head,f'先看牌库 · {best[1]}号 {best[2]}待定','保留首个槽位，确认构筑后再买']
 if not best or best[0]<=0:
  if missing:return [head,'先核对 '+ '、'.join(missing)+'号商品','名称或价格未读全，暂缓刷新']
  if not s['items']:return [head,'等商品加载，暂不刷新','已识别 '+(' '.join(sorted(owned)[:3]) or '暂无')]
  if not best:return [head,refresh,'没有适合当前槽位的商品']
  why=best[5]
  if critical:return [head,refresh,'本排无即时补强，按购买力决定刷新']
  if not critical and '留槽' not in why and best[2] in family and best[3]>=5 and best[0]<=0:why=f'{best[3]}金偏贵，等折扣或更合适的牌'
  if build.reserve and not critical and not missing and not slots=='4' and '留槽' in why:
   goals=plan.targets or tuple(n for n in build.cores if n not in owned and n not in plan.blocked)[:2]
   return [head,refresh,why+(' · '+'、'.join(goals) if goals else '')]
  return [head,refresh,'跳过 '+best[2]+' · '+why]
 net,i,n,p,locked,why=best
 if not gold.isdigit():return [head,f'优先看 {i}号 {n} {p}金','先核对余额']
 if not affordable:
  if not planner.lockable(best,cash,critical,owned):return [head,refresh,'余额不足，先不锁牌']
  if '--panel' in sys.argv:context.shopinfo[2]='确认锁定后再免费刷' if fee=='0' and not missing else '锁住后攒钱，结束购买'
  return [head,('已锁' if locked else '考虑锁')+f' {i}号 {n} {p}金',f'差{p-int(gold)}金，下轮核对价格']
 action=status+'建议买' if pick is not None else '暂选' if '分析中' in status else '考虑买'
 if plan.reason and '核价' not in why:why=plan.message
 if '分析中' in status:why=status.split('，')[0]+' · '+why
 return [head,f'{action} {i}号 {n} {p}金',why]
from time import monotonic as shop_clock

def incomplete_shelf(old,new):
 # Hold a partial read only while the same priced goods are still visible.
 if not new['items'] or not old['items'] or old['gold']!=new['gold'] or not new['gold'].isdigit():return False
 if set(old['owned'])!=set(new['owned']) or old.get('extra')!=new.get('extra'):return False
 if any(new[k] not in ('?',old[k]) for k in ('slots','fee')):return False
 if any(new.get(k) is not None and old.get(k) is not None and old[k]!=new[k] for k in ('hp','cap')):return False
 prior={i:(n,p,l) for i,n,p,l in old['items']}
 if any(n=='?' or not p.isdigit() for n,p,l in prior.values()):return False
 partial=len(new['items'])<len(prior) or any(new[k]=='?' and old[k].isdigit() for k in ('slots','fee'))
 matched=False
 for i,n,p,l in new['items']:
  if i not in prior:return False
  name,price,locked=prior[i]
  if l!=locked or n not in (name,'?') or p not in (price,'?'):return False
  if n=='?' or p=='?':partial=True
  else:matched=True
 return partial and matched

def market_frame(s):
 now=shop_clock()
 last=getattr(context,'shelf_snapshot',None)
 manual=(context.epoch,frozenset(context.manual),frozenset(context.excluded),tuple(sorted(context.choice.items())))
 # Only a missing refresh price can be ignored longer for an already
 # confirmed purchase. Never extend the hold for a refresh recommendation.
 grace=.55
 if (last and last[2]['items']==s['items'] and s['fee']=='?' and last[2]['fee'].isdigit()
     and last[2]['slots']==s['slots'] and last[5].get('复核建议编号')):
  grace=3.
 if last and now-last[0]<grace and last[1]==manual and incomplete_shelf(last[2],s):
  # Do not send an incomplete shelf to either decision maker or update
  # the refresh counter. The deadline is tied to the last complete frame.
  _,_,context.market,lines,rows,details,context.detail=last
  panel[:]=rows
  context.review_frame=dict(details,短暂漏读=True)
  return lines[:]
 result=shop(s)
 if context.end_label and '爆牌流' not in result[1] and not any(k in result[1] for k in ('核对','加载','已全')):
  result[2]=context.end_label
 context.shelf_snapshot=(now,manual,s,result[:],panel[:],context.review_frame.copy(),context.detail)
 return result

def read_market(im,g=None):
 s=scan(im,0,g)
 s['hp']=endgame.hearts(im,endgame.SHOP)
 import chinese_ocr
 cap=chinese_ocr.number(im[529:555,109:142,1])
 if cap.isdigit() and 10<=int(cap)<=99:s['cap']=int(cap)
 return market_frame(s)
def advise(im):
 if im.shape[:2]!=(720,1280):im=cv.resize(im,(1280,720),interpolation=cv.INTER_AREA)
 g=cv.cvtColor(im,6)
 modal=card_changes.rewind_modal(im)
 if modal:
  context.review_frame={'页面':'回溯'}
  panel.extend(['回溯选择','当前可选牌'])
  return modal
 def shift():
  return cv.copyMakeBorder(im[:-8,:-8],8,0,8,0,cv.BORDER_CONSTANT)
 if score(g[86:121,203:398],'shop')>.85:return read_market(shift())
 if score(g[94:129,211:406],'shop')>.85:return read_market(im,g)
 for aligned in (im,None):
  pick=shopguide.selection(shift() if aligned is None else aligned,context)
  if pick:
   context.review_frame={'页面':'选牌'}
   context.insights=['选择提示','以当前实际候选和已选花色为准','问号表示该张未看清','买牌后重新打开自己的牌库']
   if context.effect_options:
    context.insights=['当前可选效果',' · '.join(context.effect_options[:2]),' · '.join(context.effect_options[2:]),context.change_summary]
   return pick
 # Locate the score panel independently of the animated risk badge.
 _,conf,_,(x,y)=cv.minMaxLoc(cv.matchTemplate(g[450:496,580:690],table['limit'],5))
 if conf>.81 and min(abs(y-8),abs(y-16))<=3:
  aligned,gray=(shift(),cv.copyMakeBorder(g[:-8,:-8],8,0,8,0,cv.BORDER_CONSTANT)) if y<12 else (im,g)
  r=risk(gray)
  button=cv.minMaxLoc(cv.matchTemplate(gray[655:720,1080:1205],table['draw'],5))[1]>.83
  return battle(aligned,-1 if r is None else r,not button and r is None)
 sg=cv.copyMakeBorder(g[:-8,:-8],8,0,8,0,cv.BORDER_CONSTANT)
 for gray in (sg,g):
  r=risk(gray)
  if r is not None:return battle(shift() if gray is sg else im,r)
 profile=reminder.profile(im)
 if profile:context.review_frame={'页面':'资料'}
 if profile=='self':
  view=context.view(reminder.aligned)
  if view:return view
  return ['我的资料','切到牌库可更新剩余牌','查看自己的资料不会勾选对手']
 if profile:return profile
 context.review_frame={'页面':'未识别'}
 return ['未识别到牌桌或商店','请回到牌桌，保持点数区可见','Ctrl + Alt + F10  停止建议']
def read_frames(pipe):
 buf=bytearray(1280*720*3)
 view=memoryview(buf)
 while True:
  offset=0
  while offset<len(buf):
   n=pipe.readinto(view[offset:])
   if not n:return
   offset+=n
  yield np.frombuffer(buf,np.uint8).reshape(720,1280,3)

def serve(pipe,out,review=None):
 import time
 try:
  for im in read_frames(pipe):
   start=time.perf_counter()
   fault=None
   try:
    lines=display(im)
    reply='|'.join(lines)
   except Exception as ex:
    fault=ex
    lines=[]
    reply='识别异常|'+type(ex).__name__
   elapsed=round((time.perf_counter()-start)*1000)
   # Send the result before diagnostic OCR and disk I/O. Frame numbers
   # correlate both processes even if a marker arrives before the write.
   print(reply,file=out,flush=True)
   if review is not None:
    try:
     errors=[v for v in (session.write_error,advisor.failure,context.review_frame.get('构筑异常')) if v]
     review.record(im,context,reminder,lines,elapsed,fault,errors)
    except Exception:pass
 finally:
  if review is not None:review.close()

if __name__=='__main__':
 import chinese_ocr
 chinese_ocr.warmup()
 review=None
 if session.enabled:
  try:
   from review_log import Review
   review=Review.start(True,advisor.enabled)
  except Exception:pass
 serve(sys.stdin.buffer,sys.stdout,review)
