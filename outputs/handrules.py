"""Read hand faces and evaluate one draw from visible information only."""
from pathlib import Path
import cv2 as cv
import numpy as np
from deckreader import readdeck
import rules,builds,tactics,adaptive
from suit_memory import SuitMemory
D=dict(np.load(Path(__file__).with_name('hand11.npz')))
with np.load(Path(__file__).with_name('extra_badges.npz')) as more:
 D.update(more)
def match(a,b):
 return cv.minMaxLoc(cv.matchTemplate(a,b,cv.TM_CCOEFF_NORMED))[1]
def badges(im):
 g=cv.cvtColor(im,6)
 out=[]
 for x,y in [(674,406),(671,220),(544,321),(790,321)]:
  area=g[y-6:y+21,x-12:x+43]
  scores=sorted(((match(area,v),int(k[1:])) for k,v in D.items() if k.startswith('b')),reverse=True)
  score,n=scores[0]
  if x==674 and .60<score<.84 and (area<35).mean()>.21 and (area>205).sum()>25:
   import chinese_ocr as ocr
   label,conf=ocr.checked(area[1:22,9:47])
   if conf>.98 and label=='+'+str(n):
    out.append(n)
    continue
  if x==674 and score>.74 and n in (3,8):
   # +8 can closely match the +3 template at fractional window offsets.
   import chinese_ocr as ocr
   digits,conf=ocr.checked(area[1:22,11:41])
   if digits in ('+8','+3') and conf>=.985:
    out.append(int(digits[1:]));continue
  if score>.84 and score-scores[1][0]>.035:
   out.append(n)
  elif score>.74:
   # Fractional capture offsets can make the +3 badge look like +5.
   # Only allow a printed +number that also matches a close template.
   import chinese_ocr as ocr
   offset={674:11,544:22,790:10}.get(x)
   label,conf=ocr.checked(area[1:22 if x==674 else 19,offset:offset+30] if offset else area)
   out.append(next((v for q,v in scores if score-q<.055 and label=='+'+str(v)
                    and conf>=.93),0))
  else:
   # Uncommon printed bonuses have no template. Require white print
   # over a black badge and the explicit plus sign before trusting OCR.
   value=0
   if (area<35).mean()>.21 and (area>205).sum()>25:
    import chinese_ocr as ocr
    label,conf=ocr.checked(area)
    if conf>.94 and label.startswith('+') and label[1:].isdigit() and len(label)<=3:
     value=int(label[1:])
   out.append(value)
 return out
with np.load(Path(__file__).with_name('hand_overlay.npz')) as templates:
 D.setdefault('b5',templates['bonus5'])
 club_mark=templates['club']
 diamond_mark=templates['diamond']

def obscured_suit(im,mid,rank):
 # Match the small club or the exposed lower diamond, never infer from points.
 if match(im[546:582,mid-20:mid+20,1],club_mark)>.91:return 'C'
 if rank in ('J','Q','K','?') or mid+70>im.shape[1]:return '?'
 patch=im[546:613,mid-16:mid+70].astype('int16')
 red=(patch[:,:,2]-patch[:,:,1]>65).astype('uint8')
 # The white decision banner hides the small suit. A heart has a diagonal
 # break in the exposed large symbol. A diamond is solid across this strip.
 lower=red[31:64,26:]
 x,y,w,h=cv.boundingRect(lower)
 if 45<=w<=53 and y<=1 and h>=29:
  strip=lower[1:6,x:x+w]
  if (strip[:,:9].mean()>.72 and strip[:,12:19].mean()<.26 and strip[:,31:41].mean()>.85
      and lower[12:19,x+15:x+35].mean()>.86):
   return 'H'
 if (patch[:22,:,0]-patch[:22,:,1]>35).mean()<.32:return '?'
 return 'D' if match(red[25:,26:],diamond_mark)>.92 else '?'

def is_eight(q):
 # A slanted 8 can match the open right half of a 3. Require two closed
 # counters stacked inside a single digit. Never fill a rank from the total.
 ink=(q>.5).astype('uint8')
 holes=[(x+w/2,y+h/2) for x,y,w,h,n in cv.connectedComponentsWithStats(1-ink)[2][1:]
        if x>0 and y>0 and x+w<22 and y+h<26 and 25<n<160 and w>=6 and h>=5]
 if len(holes)!=2:return False
 (a,b),(c,d)=sorted(holes,key=lambda point:point[1])
 return 6<a<16 and 6<c<16 and abs(a-c)<4 and 4<b<11 and 15<d<23

def hand(im,deck=None):
 a=im[511:550,412:885,1]
 # A blue status badge can connect the zero in 10 to the background.
 blue=im[511:550,412:885,0].astype('int16')
 a=np.where((blue>160)&(blue-a>35),255,a).astype('uint8')
 cards=[]
 parts=sorted(b for b in cv.connectedComponentsWithStats((a<158).astype('uint8'))[2][1:].tolist() if 22<=b[3]<=30 and 6<=b[2]<=40 and 3<=b[1]<=10)
 while parts:
  x,y,w,h,_=parts.pop(0)
  if w<=12 and parts and abs(parts[0][1]-y)<=2 and abs(parts[0][3]-h)<=2 and 0<=parts[0][0]-x-w<=4 and 16<=parts[0][2]<=23:
   u,v,z,t,_=parts.pop(0)
   w=u+z-x;h=max(y+h,v+t)-min(y,v);y=min(y,v)
  q=cv.resize((a[y:y+h,x:x+w]<158).astype('float32'),(22,26),interpolation=cv.INTER_AREA)
  loss,n=min((np.abs(v-q).mean(),k[1]) for k,v in D.items() if k.startswith('r'))
  # A thin vertical seam between overlapping cards is not another rank.
  # Keep a two-part 10 (merged above) and genuine unreadable faces.
  if w<=12 and loss>=.16 and any(0<u-x<22 and z>=16 for u,v,z,t,_ in parts):continue
  accepted=loss<.16
  if n in ('3','8') and loss<.24 and is_eight(q):n,accepted='8',True
  if n in ('5','7','9') and .16<=loss<.19:
   other=min(np.abs(v-q).mean() for k,v in D.items() if k.startswith('r') and k[1]!=n)
   accepted=other-loss>(.10 if n=="7" else .075)
  mid=412+x+w//2
  area=im[546:580,mid-23:mid+23,1]
  score,s=max((match(area,v),k[1]) for k,v in D.items() if k.startswith('s'))
  rank=('10' if n=='T' else n) if accepted else '?'
  suit=s if score>.81 else obscured_suit(im,mid,rank)
  if deck and suit=='?' and rank!='?':
   # The status badge can cover the suit but leave the printed rank in view.
   patch=im[511+y:511+y+h,412+x:412+x+w].astype('int16')
   ink=patch[:,:,1]<115
   if ink.sum()>=25:
    red=float(((patch[:,:,2]-patch[:,:,1])[ink]>75).mean())
    colors='HD' if red>.8 else 'SC' if red<.1 else ''
    possible={rules.SUIT[i] for i,n,t,held in deck if n==rank and rules.SUIT[i] in colors}
    if len(possible)==1:suit=possible.pop()
  cards.append((rank,suit))
 if any('?' in pair for pair in cards):
  from table_faces import read
  second=read(im,3)
  if len(second)==len(cards):
   for i,((r,s),(a,b)) in enumerate(zip(cards,second)):
    if r==a!='?' and s=='?':cards[i]=(r,b)
    if s==b!='?' and r=='?' and a!='?':cards[i]=(a,s)
 return cards

def remember_faces(c,seat,cards,points):
 # A status banner can appear after the clear frame. Carry only confirmed
 # glyphs of the same seat at the same score, with no conflicting faces.
 previous=c.face_cache.get(seat)
 if previous and previous[0]==points and points is not None:
  old=previous[1]
  if len(old)==len(cards) and all(a==b or '?' in (a,b) for u,v in zip(old,cards) for a,b in zip(u,v)):
   cards=[tuple(a if b=='?' else b for a,b in zip(u,v)) for u,v in zip(old,cards)]
 c.face_cache[seat]=(points,list(cards))
 return cards

def value(n):
 return 1 if n=='A' else 10 if n in ('J','Q','K') else int(n)
def total(low,aces,cap):
 # Count every A as 1 first. Each independent upgrade to 11 costs 10.
 return low+10*min(aces,max(0,(cap-low)//10))
def ace_split(cards,me,cap,owned=()):
 # Return both counts. Zero high aces is a valid hand, not a failed read.
 # Hand faces are already modified by 换血. 歌利亚 adds points outside the face.
 if not cards or any(n=='?' for n,_ in cards):return None
 low=sum(value(n)+(10 if '歌利亚' in owned and n.isdigit() else 0) for n,_ in cards)
 count=sum(n=='A' for n,_ in cards)
 if total(low,count,cap)!=me:return None
 high=(me-low)//10
 return high,count-high

def soft_count(cards,me,cap,owned=()):
 split=ace_split(cards,me,cap,owned)
 return split[0] if split is not None else None

def ace_note(cards,soft):
 count=sum(n=='A' for n,_ in cards)
 if not count:return ''
 if soft is None:return 'A 点待核对'
 return f'{count}张A · 11点×{soft}  1点×{count-soft}'

def tally(own,points,cap,cards,printed,deck=None,choice=None,ordered=True):
 # The game already includes cap changes in the displayed cap. Its +N
 # badge includes passive and draw-time points, never add those twice.
 # A status banner sometimes hides the cap. A hand that reconciles at
 # the shown point total still proves its composition for scoring.
 complete=bool(points is not None and soft_count(cards,points,cap or points,own) is not None)
 hand=cards if complete else []
 earned=rules.earned(own if ordered else own-{'积累','传承'},hand)
 valid_deck=deck if deck and all(n!='?' for _,n,t,h in deck) else None
 bonus=max(printed,earned+rules.opening(own,valid_deck,choice or {}))
 unseen=None
 if valid_deck and complete and not own&{'一即为三','裁军'}:
  if len(valid_deck)>=len(cards):unseen=len(valid_deck)-len(cards)
 score,gold,heal=rules.settle(own,points,hand,bonus,unseen)
 return score,gold,heal,bonus,unseen

def recover_held(cards,deck,me,cap,own):
 # Only repair a partial read when the held snapshot matches both the score
 # and every visible face. A profile lists suits, not draw order.
 if not deck or own&{'裁军','换血','一即为三'} or not cards:return cards
 if not any(h and n=='A' for _,n,_,h in deck):return cards
 if soft_count(cards,me,cap,own) is not None:return cards
 held=[(n,'SDCH'[i]) for i,n,_,h in deck if h]
 if not any(n=='A' for n,_ in held) or len(held)<len(cards) or soft_count(held,me,cap,own) is None:return cards
 left=held.copy()
 for rank,suit in sorted(cards,key=lambda c:(c[0]=='?',c[1]=='?')):
  idx=next((j for j,(n,s) in enumerate(left) if rank in ('?',n) and suit in ('?',s)),None)
  if idx is None:return cards
  left.pop(idx)
 return held

def next_limit(cap,n,owned):
 # The displayed cap already includes permanent increases.
 return cap-5*('虚张声势' in owned)+4*('夺城' in owned and n.isdigit() and int(n)>=8)

def outcome(me,soft,n,cap,owned,aces=None,cards=(),suit="?",choice=None,tag=""):
 if aces is None:
  aces=sum(rank=='A' for rank,_ in cards) if cards else soft
 v=value(n)
 if n.isdigit():
  if '换血' in owned and v>=5:v-=1
  if '歌利亚' in owned:v+=10
 limit=next_limit(cap,n,owned)+3*(tag=="王国")+rules.limit_delta(owned,cards,n,suit,choice or {})
 if '裁军' in owned and len(cards)>=3:
  old=cards[0][0]
  v-=value(old)+10*('歌利亚' in owned and old.isdigit())
  aces-=int(old=='A')
 return total(me-10*soft+v,aces+int(n=='A'),limit),limit

def after(me,soft,n,cap,owned):
 return outcome(me,soft,n,cap,owned)[0]

def reread_reason(deck,cards):
 for n,s in cards:
  if s not in rules.SUIT:continue
  copies=[(tag,held) for i,r,tag,held in deck or () if r==n and rules.SUIT[i]==s]
  if cards.count((n,s))<=sum(h for _,h in copies):continue
  tags={tag or '普通' for tag,h in copies if not h}
  if len(tags)>1:
   suit=('黑桃','方片','梅花','红桃')[rules.SUIT.index(s)]
   return f'{suit}{n}有'+ '和'.join(sorted(tags,key=lambda t:(t!='普通',t)))+'，需确认剩余牌'
 return '剩余牌与画面不符，请重读牌库'

def remaining(deck,cards,back,own):
 if not deck:return []
 # Remove the cards already marked held, then subtract newly exposed faces.
 extra=sorted(cards,key=lambda card:card[1]=="?")
 pool=[]
 for i,n,tag,held in deck:
  if not held:
   pool.append((n,'SDCH'[i],tag))
   continue
  j=next((j for j,(rank,suit) in enumerate(extra) if rank==n and suit in ('?','SDCH'[i])),None)
  if j is None:return []
  extra.pop(j)
 for n,s in extra:
  if '换血' in own and n.isdigit() and int(n)>=4:return []
  matches=[i for i,(rank,suit,tag) in enumerate(pool) if rank==n and s in ('?',suit)]
  if not matches or len({pool[i][2] for i in matches})>1:return []
  if len(matches)>1 and s=='?' and own&({'壮大','绯色之形','黑色幽默','积累','集群','花车游行'}|rules.COLOR.keys()):
   if len({pool[i][1] for i in matches})>1:return []
  pool.pop(matches[0])
 return [c for c in pool if not back or (c[2] or '普通')==back]

RANKS=('A','2','3','4','5','6','7','8','9','10','J','Q','K')
def simulate(me,cap,cards,own,deck,back,base_risk,choice,ready):
 soft=soft_count(cards,me,cap,own)
 aces=sum(n=='A' for n,_ in cards)
 candidates=remaining(deck,cards,back,own) if soft is not None else []
 if any(n not in RANKS for n,s,t in candidates):return [],-1,'请重读牌库',soft
 if '一即为三' in own and deck and len(cards)!=sum(h for _,_,_,h in deck):candidates=[]
 if '裁军' in own and len(cards)>=3 and deck and sum(1 for *_,h in deck if h)!=len(cards):candidates=[]
 if '入伍检查' in own and (not deck or len(deck)>=12):return [],-1,'三选一',soft
 if '裁军' in own and soft is None:return [],-1,'核对首牌',soft
 if soft is None and (cards or (deck and any(h for _,n,_,h in deck))) and '命结' not in own:
  return [],-1,'需核对手牌',soft
 if '壮大' in own and not choice.get('壮大'):
  return [],-1,'壮大花色未记录',soft
 if '换血' in own and '夺城' in own and (not candidates or any(n=='8' for n,_,_ in candidates)):
  return [],-1,'8点顺序待核',soft
 if (back=='多彩' or any(tag=='多彩' for n,s,tag in candidates)) and own&({'壮大','绯色之形','黑色幽默','积累','集群','花车游行'}|rules.COLOR.keys()):
  return [],-1,'多彩花色待核',soft
 if candidates:
  draws=[]
  for n,s,tag in candidates:
   raw,limit=outcome(me,soft,n,cap,own,aces,cards,s,choice,tag)
   x,lim=rules.rescue(raw,limit,ready)
   draws.append((x,lim,s,n,raw,limit))
  return draws,round(100*sum(x>lim for x,lim,*_ in draws)/len(draws)),'牌库估算',soft
 if deck and soft is not None and not candidates:return [],-1,'请重读牌库',soft
 # A verified zero remains zero when no effect can increase points or lower the cap.
 if base_risk==0 and not own&{'虚张声势','歌利亚'} and soft is not None:
  return [],0,'按祝福' if ready or own&rules.DYNAMIC else '基础',soft
 if own&rules.DYNAMIC or ready or back=='王国':
  if soft is None and own&{'双生子','列王'}:return [],-1,'需核对手牌',soft
  possibilities=[rules.rescue(*outcome(me,soft or 0,n,cap,own,aces if soft is not None else 0,cards,s,choice,back),ready) for n in RANKS for s in rules.SUIT]
  if all(x<=limit for x,limit in possibilities):return [],0,'按祝福',soft
  if soft is not None and all(x>limit for x,limit in possibilities):return [],100,'按祝福',soft
  return [],-1,'需查看牌库',soft

 if soft:return [],0,'普通抽牌',soft
 return [],base_risk,'基础',soft

def duplicate_chase(me,cap,cards,own,deck,back,r,choice,bonus,unseen,lead):
 # A plain back excludes the wild copy on this draw. Try each possible
 # held copy without altering the deck or inferring an enchantment.
 if back!='普通' or not deck or not cards or any(s=='?' for n,s in cards):return
 if own-{'分支','壮大','变形','积累','数值膨胀','容器扩张'}:return
 for n,s in dict.fromkeys(cards):
  copies=[j for j,(i,rank,t,h) in enumerate(deck) if rank==n and rules.SUIT[i]==s and not h]
  if {deck[j][2] for j in copies}!={'','多彩'}:continue
  cases=[]
  for tag in ('','多彩'):
   j=next(k for k in copies if deck[k][2]==tag)
   trial=list(deck)
   trial[j]=(*deck[j][:3],True)
   draws,risk,source,soft=simulate(me,cap,cards,own,trial,back,r,choice,set())
   if not draws:return
   pool=remaining(trial,cards,'',own)
   if r>=0 and abs(tactics.estimate_base(me,cap,soft,pool)-r)>1:return
   pts,_=tactics.project(draws,cards,own,bonus,unseen,choice,set())
   if max(pts)<=lead:return
   cases.append(risk)
  return min(cases),max(cases)

def draw_model(me,cap,cards,own,deck,back,base_risk):
 draws,r,source,soft=simulate(me,cap,cards,own,deck,back,base_risk,{},set())
 return [x[:3] for x in draws],r,source,soft

class Rebirth:
 # Observe the displayed cap, never infer a save from ownership alone.
 def __init__(self):
  self.previous=None
  self.spent=False
  self.available=False
  self.pending=None
 def observe(self,own,me,cap,cards,manual=False):
  if '复生' not in own:return '无'
  if self.spent:return '已用'
  if own&rules.PROTECT!={'复生'}:return '叠加'
  if not cards or soft_count(cards,me,cap,own) is None or me>cap:
   return '未知'
  ranks=tuple(n for n,_ in cards)
  # A complete known fixed-cap build gives a lower bound even on a mid-round join.
  cap_changes=(rules.DYNAMIC-{'歌利亚','换血'})|{'新兵训练'}
  fixed=not own & cap_changes
  shrinking='虚张声势' in own and not own & (cap_changes-{'虚张声势'})
  floor=21+4*('容器扩张' in own)+3*('玫瑰回应' in own)+6*('孤注一掷' in own)
  # With a shrinking cap the unspent floor drops by exactly five per draw.
  # Only trust complete hands with no possible card removal or extra effects.
  if shrinking:floor+=25-5*len(cards)
  if (fixed or shrinking) and cap==floor and me<=cap:self.available=True
  if self.previous is None and me<=10 and not own&rules.DYNAMIC:self.available=True
  if self.previous:
   old,limit,prior=self.previous
   extended=len(ranks)>len(prior) and ranks[:len(prior)]==prior
   expected=limit-5*(len(ranks)-len(prior)) if shrinking else limit
   if extended and (fixed or shrinking) and cap==expected+2 and me>expected:
    # Wait for the same complete frame twice to reject moving HUD digits.
    signature=(me,cap,ranks)
    if self.pending==signature:
     self.spent=True
     return '已用'
    self.pending=signature
    return '未知'
   if cap!=limit and not ((fixed or shrinking) and cap==floor):
    self.available=False
   if not extended and prior!=ranks and not ((fixed or shrinking) and cap==floor):
    return '未知'
  self.pending=None
  self.previous=(me,cap,ranks)
  return '可用' if self.available or manual else '未知'

class GuardUse:
 # Require two identical observations after a single visible draw. Never
 # infer trigger order from the blessing list or use a reset twice.
 def __init__(self):
  self.spent=set()
  self.last=self.pending=None
 def observe(self,own,me,cap,cards,choice):
  state=(me,cap,tuple(cards))
  if not cards or any(n not in RANKS or s not in rules.SUIT for n,s in cards):return
  if state!=self.pending:
   self.pending=state
   return
  prior=self.last
  self.last=state
  if not prior or prior==state or prior[2]!=state[2][:-1]:return
  old,limit,hand=prior
  if old>limit or own&{'裁军','忌惮'}:return
  soft=soft_count(hand,old,limit,own)
  if soft is None:return
  n,s=cards[-1]
  raw,base=outcome(old,soft,n,limit,own,cards=hand,suit=s,choice=choice)
  if raw<=base:return
  for guard in (own&rules.PROTECT)-self.spent:
   if rules.rescue(raw,base,{guard})==(me,cap) and (raw,base)!=(me,cap):
    self.spent.add(guard)

class Context:
 def __init__(self):
  self.scroll_cache={}
  self.review_frame={}
  self.face_cache={}
  self.suit_totals={}
  self.morph_steps=0
  self.owned=set()
  self.choice={}
  self.suits=SuitMemory()
  self.ready=set()
  self.rebirth=Rebirth();self.guard_use=GuardUse()
  self.manual=set()
  self.excluded=set()
  self.rivals=[]
  self.branch_trace=None
  self.epoch=0
  self.book=adaptive.Book()
  self.shopdeck=None
  self.build_deck=None
  self.hand_sample=[]
  self.last_opponents=[]
  self.opponents=[]
  self.in_shop=False
  self.last_hand=None
  self.detail=''
  self.past_first=False
  self.empty_shop=0
  self.critical=False
  self.stopped=[False]*4
  self.decided=False
  self.rival_caps=[]
  self.deck=None
 def effective(self):
  return (self.owned|self.manual)-self.excluded
 def evidence(self):
  # Only self.deck may provide live draw odds. Previous rounds are strategy evidence only.
  return self.deck or self.shopdeck or self.build_deck or self.hand_sample or None
 def visit(self,s):
  self.branch_trace=None
  self.suits.branch_candidate=None
  self.growth_trace=None
  self.growth_hits=[]
  self.cluster_stop=None
  previous=self.effective()
  if not self.in_shop:
   # Once per visit, never once per scan or reroll. Only a blessing
   # owned before entering can change the previous battle's snapshot.
   self.morph_steps=(getattr(self,'morph_steps',0)+1 if '变形' in previous else 0)
   self.face_cache.clear()
   self.suits.recent.clear()
   self.ready.clear()
   self.rebirth=Rebirth();self.guard_use=GuardUse()
   self.build_deck=self.deck or self.build_deck
   self.shopdeck=self.build_deck or self.hand_sample
   self.in_shop=True
   self.last_hand=None
  elif self.deck is not None:
   # The player opened the deck again after a purchase in this shop.
   self.build_deck=self.shopdeck=self.deck
  self.deck=None
  empty=s['slots']=='0' and not s['owned'] and not s.get('extra')
  self.empty_shop=self.empty_shop+1 if empty else 0
  if self.empty_shop==2 and self.owned:
   self.epoch+=1
   self.suit_totals={}
   self.morph_steps=0
   self.book=adaptive.Book()
   self.turn_facts={}
   self.excluded.clear()
   self.manual.clear()
   self.choice.clear()
   self.suits=SuitMemory()
   self.shopdeck=self.build_deck=None
   self.hand_sample=[]
   self.last_opponents=self.opponents=[]
   self.owned.clear()
  if s['owned']:
   # No sale between shop screenshots. Ignore transient missing symbols.
   if s['slots']=='0':
    self.owned.clear()
   self.owned.update(s['owned'])
  self.suits.after(self,previous)
 def view(self,im):
  g=im[255:554,490:609,1]
  found={k[4:] for k,t in D.items() if k.startswith('name') and match(g,t)>.88}
  deck=readdeck(im,cache=self.scroll_cache)
  if not deck:found.update(rules.profile_icons(im))
  if found:
   self.owned.update(found)
   self.suits.after(self)
   return ['我的祝福','已同步 '+' '.join(sorted(found)),'回到牌桌后计算抽牌风险']
  if not deck:return None
  self.deck=deck if all(n!='?' for _,n,_,_ in deck) else None
  if self.deck:
   self.suit_totals={}
   self.morph_steps=0
   self.build_deck=self.deck
   if self.in_shop:self.shopdeck=self.deck
  elif self.in_shop:self.shopdeck=None
  if not self.deck and self.scroll_cache:return ['牌库未读全','请横向滚动牌库，查看两端','本次不按牌库计算']
  if not self.deck:return ['牌库未读全','有牌面无法确认，请保持画面无遮挡','本次不按牌库计算']
  return ['牌库 · 已读取 '+str(len(deck))+' 张','回到牌桌后核对手牌与剩余牌','已识别祝福 '+str(len(self.effective()))+' 个']
 def growth_choice(self,own,cards,me,cap):
  # Never write an inferred suit into the player's confirmed settings.
  if '壮大' not in own or self.choice.get('壮大'):return self.choice
  if (own & (rules.DYNAMIC-{'壮大'} | rules.PROTECT) or me>cap or
      soft_count(cards,me,cap,own) is None):return self.choice
  prev=getattr(self,'growth_trace',None)
  if not prev or prev[0]!=self.epoch or len(cards)<len(prev[1]):self.growth_hits=[]
  elif (len(cards)==len(prev[1])+1 and tuple(cards[:-1])==prev[1]
        and cards[-1][1] in rules.SUIT and cap-prev[2]==1):
   self.growth_hits.append(cards[-1][1])
  self.growth_trace=(self.epoch,tuple(cards),cap)
  if len(self.growth_hits)>=2 and len(set(self.growth_hits))==1:
   return dict(self.choice,壮大=self.growth_hits[0])
  return self.choice
 def evaluate(self,im,me,cap,opp,bust,r,preview,back,bonus_data=None):
  self.suits.after(self)
  # Finish any pending selection on the first battle frame.
  self.suits.pending=None
  cards=hand(im,self.deck)
  # A tinted or ringed card can be entirely absent from a white-card
  # contour scan. Accept the geometric scan only when its ranks add up.
  if (soft_count(cards,me,cap,self.effective()) is None and
      isinstance(im,np.ndarray) and im.shape[:2]==(720,1280)):
   from table_faces import read
   second=read(im,3,me,cap,self.effective())
   if len(second)>=len(cards) and soft_count(second,me,cap,self.effective()) is not None:
    cards=second
  self.review_frame['手牌初读']=[s+n for n,s in cards]
  cards=remember_faces(self,3,cards,me)
  self.in_shop=False
  self.suit_totals={}
  self.empty_shop=0
  own=self.effective()
  visible=cards
  cards=recover_held(cards,self.deck,me,cap,own)
  if self.deck:self.build_deck=self.deck
  if not self.build_deck and len(cards)>=max(3,len(self.hand_sample)) and soft_count(cards,me,cap,own) is not None and all(s in rules.SUIT for n,s in cards):
   self.hand_sample=[(rules.SUIT.index(s),n,'',True) for n,s in cards]
  self.detail=''
  state=(me,cap,tuple(n for n,s in cards))
  if self.last_hand and self.last_hand!=state and self.ready:self.ready.clear()
  self.last_hand=state
  if '歌利亚' in own and me<10 and any(n.isdigit() for n,s in cards):
   return ['点数变化中，等待确认','数字牌与读数不符','已计入歌利亚']
  bonus,*other=badges(im) if bonus_data is None else bonus_data
  for i,tags in enumerate(self.rivals):other[i]=max(other[i],rules.earned(tags,[]))
  lead=max((v+b for v,b,lost in zip(opp,other,bust) if v is not None and not lost),default=-1)
  # Carry only the verified opening part, never the accumulated total.
  if ('分支' in own and not own-{'积累','分支','壮大','变形','数值膨胀','容器扩张'} and self.deck
      and cards and cards is visible and all(s in rules.SUIT for n,s in cards)
      and soft_count(cards,me,cap,own) is not None and me<=cap):
   earned=rules.earned(own,cards)
   if bonus:self.suits.check_branch(self,cards,bonus-earned)
   prev=self.branch_trace
   if bonus and bonus-earned==len(self.deck)//2 and len({i for i,n,t,h in self.deck})==1:
    self.branch_trace=(self.epoch,tuple(cards),bonus-earned)
   elif not bonus and prev and prev[0]==self.epoch and tuple(cards[:len(prev[1])])==prev[1]:
    bonus=prev[2]+earned
    self.review_frame['分支沿用加分']=prev[2]
  scoring=self.choice
  if '分支' in own and '分支' not in scoring and self.suits.branch_suit(self):
   scoring=dict(scoring,分支=self.suits.branch_suit(self))
   self.review_frame['分支推断']=scoring['分支']
  score,income,healing,base_bonus,unseen=tally(own,me,cap,cards,bonus,self.deck,scoring,ordered=cards is visible)
  # During settlement the badge incorporates the previously forecast
  # cluster points. Compare only identical, reconciled hands in this round.
  stamp=(self.epoch,me,cap,tuple(cards),frozenset(own))
  if not self.stopped[0]:self.cluster_stop=None
  if self.stopped[0] and '集群' in own and soft_count(cards,me,cap,own) is not None and cards and len({s for n,s in cards})==1 and cards[0][1]!='?':
   prev=getattr(self,'cluster_stop',None)
   if not prev or prev[0]!=stamp:self.cluster_stop=(stamp,base_bonus)
   elif bonus==prev[1]+6 and base_bonus==bonus:
    base_bonus=prev[1]
    score-=6
  self.score_now=score
  rebirth=self.rebirth.observe(own,me,cap,cards,'复生' in self.ready)
  self.guard_use.observe(own,me,cap,cards,self.choice)
  spent=self.guard_use.spent
  if rebirth=='已用':spent.add('复生')
  ready=(self.ready&own&rules.PROTECT)-spent
  if rebirth=='可用':ready={'复生'}
  if rebirth=='已用':ready.discard('复生')
  # A fixed cap and a matching positive hand prove no previous prefix went over.
  # 7的挽歌 can reset the score; do not infer it from a possibly reset 21.
  guards=own&rules.PROTECT
  if not ready and len(guards)==1 and '复生' not in guards and not own&rules.DYNAMIC:
   if soft_count(cards,me,cap,own) is not None and me<=cap and not ('7的挽歌' in guards and me==21):
    ready=guards
  ready=ready-spent
  if len(ready)>1:ready=set()
  model_choice=self.growth_choice(own,cards,me,cap)
  draws,risk,source,soft=simulate(me,cap,cards,own,self.deck,back,r,model_choice,ready)
  bounds=None
  if source=='壮大花色未记录':
   # No verified selection. Simulate each possibility without treating our
   # recommendation as fact or passing fictitious candidate cards to the model.
   cases=[simulate(me,cap,cards,own,self.deck,back,r,dict(self.choice,壮大=s),ready) for s in rules.SUIT]
   risks=[case[1] for case in cases]
   if min(risks)>=0:
    low,high=min(risks),max(risks)
    bounds=(low,high)
    risk=high if low==high or high<100 else -1
    source='壮大按四种花色估算'
   elif len(set(case[2] for case in cases))==1:
    source=cases[0][2]
  pool=remaining(self.deck,cards,'',own) if draws else []
  projected,gold=tactics.project(draws,cards,own,base_bonus,unseen,model_choice,ready)
  eligible=[tag for n,s,tag in pool if not back or (tag or '普通')==back]
  if '孤注一掷' not in own:
   gold=[g+5*(t=='黄金') for g,t in zip(gold,eligible)]
  base=tactics.estimate_base(me,cap,soft,pool)
  if draws and r>=0 and base>=0 and abs(r-base)>1 and not own&rules.DYNAMIC and len(draws)==len(pool) and not any(t for n,s,t in pool):
   # A contradicting snapshot must not silently replace the visible probability.
   draws,projected,gold,pool=[],[],[],[]
   risk,source=-1,'请重读牌库'
  active=[i for i,lost in enumerate(bust) if not lost]
  fixed=bool(active) and all(self.stopped[i+1] and opp[i] is not None for i in active)
  cleared=len(bust)==3 and all(bust)
  uncertain=(own&rules.PROTECT)-ready-spent
  if risk==0 and (not ready or not any(raw>old for x,lim,s,n,raw,old in draws)):uncertain=set()
  if uncertain and draws and not ready and len(uncertain)==1:
   # An unconfirmed protection is irrelevant if it cannot rescue any candidate.
   if not any(raw>old and a<=b for x,lim,s,n,raw,old in draws for a,b in [rules.rescue(raw,old,uncertain)]):
    uncertain=set()
  limits=[d[5] for d in draws]
  if not limits and own&rules.DYNAMIC and source in ('按祝福','需查看牌库'):
   limits=[next_limit(cap,n,own)+rules.limit_delta(own,cards,n,s,model_choice)+3*(back=='王国') for n in RANKS for s in rules.SUIT]
  open_caps=[(v+other[i],i) for i,v in enumerate(self.rival_caps)
             if v and not bust[i] and not self.stopped[i+1] and opp[i] is not None]
  threat,seat=max(open_caps,default=(-1,-1))
  siege=bool(seat>=0 and seat<len(self.rivals) and '夺城' in self.rivals[seat]
             and '虚张声势' not in self.rivals[seat])
  ceiling=threat+4*int(siege)
  build=adaptive.current(self)
  follow=None
  if score<lead and projected and max(projected)<lead and 0<risk<100:
   follow=tactics.can_follow(draws,pool,cards,own,model_choice,ready,base_bonus,lead)
  # Only consider a deliberate bust for rewards if a stopped opponent already
  # beats our settlement, losing is survivable, and the remaining cards are known.
  hp=getattr(self,'hp',None)
  reward_only=bool(hp and hp[0]>hp[1] and draws and back!='回溯' and
                   any(self.stopped[i+1] and opp[i] is not None and opp[i]>score for i in active))
  locked_lead=any(self.stopped[i+1] and opp[i] is not None and opp[i]+other[i]>score for i in active)
  action=tactics.decide(locked_lead=locked_lead,me=me,cap=cap,score=score,lead=lead,own=own,cards=cards,risk=risk,source=source,
                        projected=projected,cleared=cleared,fixed=fixed,critical=self.critical,ready=ready,
                        uncertain=uncertain,route=build.route,follow=follow,threat=ceiling,draws=draws,reward_only=reward_only)
  if source=='请重读牌库' and fixed and score>lead>=0 and me<=cap:
   action=tactics.Action('对手已停，建议停牌',f'按当前估分领先{score-lead}分')
   source='停牌领先，无需推算下一抽'
  if source=='请重读牌库' and locked_lead and score<lead and me<=cap and not cleared:
   interval=duplicate_chase(me,cap,cards,own,self.deck,back,r,model_choice,base_bonus,unseen,lead)
   if interval:
    bounds=interval
    source='同牌不同附术分情况估算'
    action=tactics.Action('落后已停对手，建议抽牌',f'停牌差{lead-score}分，两种剩余牌都能反超')
  # The displayed basic risk may count a high ace at its current value.
  # Do not gamble a lead on an unverified ace downgrade.
  conflict=bool(soft and r>=50 and risk==0 and draws and not ready and not own&rules.DYNAMIC)
  if conflict and score>lead>=0 and not cleared and not fixed and me<=cap:
   action=tactics.Action('建议停牌，保住领先',f'游戏风险{r}%，不赌A降点')
  race=None
  if (self.critical and not cleared and not (fixed and score>=lead) and lead>=0
      and me<=cap and soft is not None and '壮大' in own and risk==0
      and (lead>score or ceiling>score)):
   race=tactics.flush_race(me,cap,soft,score,cards,own,self.deck,back,model_choice)
   if race:
    peak=race['最高估分']
    if race['选色未知']:pool=remaining(self.deck,cards,'',own)
    if peak>score and (score>=lead or peak>=lead):
     label='建议抽牌，争取反超' if lead>score else '建议抽牌，对手仍可追分'
     tops=race['各情形最高']
     top_text=f'{min(tops)}～{peak}' if min(tops)!=peak else str(peak)
     rival=f'夺城可升至{ceiling}' if siege else f'对手上限{threat}' if threat>=lead else f'对手已有{lead}'
     action=tactics.Action(label,f'单抽最高{race["单抽最高"]}，多抽最高{top_text} · {rival}')
    elif peak<lead:
     action=tactics.Action('停牌，靠对手爆牌' if not locked_lead else '已追不上停牌者',f'多抽最高{peak}，对手已到{lead}')
   elif not self.deck and soft and ceiling>score and not ready and not uncertain:
    action=tactics.Action('建议抽牌，争取提高上限',f'未停对手潜在上限{ceiling}，需查看牌库算后续')
  tip=action.title
  self.detail=action.reason
  if not self.detail:
   if ready:self.detail='已计入保护 · '+'、'.join(sorted(ready))
   elif rebirth=='已用':self.detail='复生保护本轮已用'
   elif own&rules.CHOICE and self.suits.note(self):self.detail=self.suits.note(self)
   elif '消耗战' in own and unseen is None:self.detail='消耗战需查看牌库'
   elif '孤注一掷' in own:self.detail='孤注一掷 · 后续无收入'
   elif '不义之财' in own:self.detail='不义之财 · 再抽扣2金'
   elif income or healing:self.detail=f'停牌祝福收益 {income} 金  回复 {healing} 点'
  if lead>=0 and getattr(self,'insights',None):
   self.insights[0]=(f'落后{lead-score}分 · 对手当前估分' if score<lead else
                     f'暂时领先{score-lead}分 · 留意结算' if score>lead else '当前同分 · 留意结算顺序')
  line=f'我 {me}/{cap}  估分{score}  对手 '+('均出局或爆牌' if cleared else str(lead) if lead>=0 else '?')
  info=tactics.risk_line(r,base,risk,draws,limits,source,uncertain)
  if source=='请重读牌库' and not cleared and me<=cap:
   self.detail=reread_reason(self.deck,cards)
   info=(f'基础{r}% · ' if r>=0 else '')+self.detail
  if (source=='需查看牌库' and risk<0 and r>=0 and not ready and
      own&{'黑色幽默','绯色之形','壮大','忌惮','双生子','列王','夺城'} and
      not own&{'虚张声势','歌利亚','裁军','换血','命结'}):
   reason='黑牌上限+1' if '黑色幽默' in own else '红牌上限+1' if '绯色之形' in own else '祝福后'
   info=f'基础{r}% · {reason} 至多{r}%'
   if limits:info+=f' 上限{min(limits)}～{max(limits)}'
  if source=='同牌不同附术分情况估算':
   span=str(bounds[0]) if bounds[0]==bounds[1] else f'{bounds[0]}～{bounds[1]}'
   info=(f'基础{r}% · ' if r>=0 else '')+f'祝福后超限约{span}%'
  elif bounds and bounds[0]!=bounds[1]:
   info=(f'基础{r}%' if r>=0 else '基础未知')+f' · 壮大后超限{bounds[0]}～{bounds[1]}%'
   if risk<0 and not (fixed and score>=lead) and not cleared and not uncertain and me<=cap:
    tip='壮大选色影响超限风险'
    self.detail='选色不同，超限概率不同'
  note=ace_note(cards,soft)
  if back=='回溯' and not cleared and not (fixed and score>=lead):
   info+=' 弃牌前'
   if risk==100 and me<=cap and not uncertain:
    tip='回溯可弃，先核对再抽'
    self.detail='牌面超限，需确认能否先弃牌'
  if conflict:
   info=f'游戏{r}% · A降点假设有分歧'
   source='A降点模拟与游戏读数不一致'
   bounds=(0,r)
   risk=-1
  if score!=me and me<=cap:
   added=score-me-base_bonus
   parts=[str(me)]
   if base_bonus:parts.append(str(base_bonus))
   if added:parts.append(('集群' if added==6 and '集群' in own and soft is not None and len({s for n,s in cards})==1 else '结算')+str(added))
   info+=' / '+'+'.join(parts)+'='+str(score)
  elif note:info+='  /  '+note
  if race:
   extra='壮大每抽上限+1、金+1' if race['壮大生效'] else '若壮大生效每抽上限+1、金+1' if race['选色未知'] else '壮大不匹配'
   info=f'{me}+{score-me}={score} · {extra}'
   if soft and r>=0:
    info+=f'  /  游戏基础{r}% · 按A可降点估算'
    if r>0:
     risk=-1
     bounds=(0,r)
     source='A降点模拟与游戏基础概率不同'
   line+=f' · 未停上限{threat}' if threat>0 else ''
  self.review_frame.update({'规则建议':action.title,'备选':action.alternative,'规则原因':action.reason,
                            '手牌修复来源':'牌库手牌快照' if cards is not visible else '同回合清晰帧' if
                            [s+n for n,s in cards]!=self.review_frame.get('手牌初读') else '当前画面'})
  if spent:self.detail+=(' · ' if self.detail else '')+'本轮已用'+'、'.join(sorted(spent))
  self.turn_facts={
   '未停对手上限估分':threat,'夺城触发后上限估分':ceiling if siege else None,'同花追分':race,'壮大推断':model_choice.get('壮大') if model_choice is not self.choice else None,
   '本轮已用保护':sorted(spent),'构筑':build.label,'手牌':[s+n for n,s in cards],'点数':me,'上限':cap,'停牌估分':score,'已计加分':base_bonus,
   '停牌金血收益':[income,healing],'我方血量与败扣':getattr(self,'hp',None),'输即淘汰':self.critical,
   '祝福':sorted(own),'选色':{k:v for k,v in self.choice.items() if k in own},'可用保护':sorted(ready),'保护待核':sorted(uncertain),
   '对手':self.opponents,'对手流派推测':[r.text for r in getattr(self,'reads',())],'对手最高估分':lead,'基础爆牌率':r,'计祝福后超限率':risk,
   '风险范围':bounds,'曾推荐花色':dict(self.suits.recommended),'概率依据':source,'牌背':back,'剩余牌':[s+n+t for n,s,t in pool],
   '下一抽(牌,结算分或爆,上限,金)':[(s+n,pts if pts>=0 else '爆',lim,g) for (x,lim,s,n,raw,old),pts,g in zip(draws,projected,gold)],
   '已停对手领先':locked_lead,'单抽追平张数':sum(v==lead for v in projected) if projected and lead>=0 else None,
   '单抽反超张数':sum(v>lead for v in projected) if projected and lead>=0 else None,
   '两抽可追平':follow,'复生触发张数':sum(raw>old for x,lim,s,n,raw,old in draws) if '复生' in ready else 0}
  if self.stopped[0]:
   tip='已停牌，等待结算'
   info='本轮已停牌'
   self.detail='留意其余玩家和结算加分'
  elif self.decided:
   tip='已决策，等待发牌'
   if limits and min(limits)==max(limits) and limits[0]<cap:
    self.detail=f'虚张声势 · 下抽上限{cap}降至{limits[0]}' if '虚张声势' in own else '下抽上限会降低'
   else:self.detail='等待发牌后按新手牌重算'
  elif not preview and action.alternative and all(opp[i] is not None for i in active) and getattr(self,'advisor',None) and self.advisor.enabled:
   pick,status=self.advisor.battle(self.turn_facts,action,self.epoch)
   self.review_frame.update({'复核状态':status,'复核建议编号':pick})
   if pick is not None:
    tip=status+' · '+(action.title if pick==1 else action.alternative)
    if pick==2:self.detail=f'双方估分 {score} 比 {lead} · 计祝福超限{risk}%'
   else:
    self.detail=status+(' · '+self.detail if self.detail else '')
  return [('预判 · ' if preview and not (self.stopped[0] or self.decided) else '')+tip,line,info]
