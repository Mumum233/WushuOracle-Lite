"""Per-round page checklist. Keep portrait patches in memory, never on disk."""
from pathlib import Path
import numpy as np
import cv2 as cv
R=dict(np.load(Path(__file__).with_name('remind.npz')))
def corr(area,template):
 return cv.minMaxLoc(cv.matchTemplate(area,template,cv.TM_CCOEFF_NORMED))[1]

import scouting
import profile_reader as reader
from deckreader import readdeck
from collections import Counter

def ranks(cards):
 return Counter('♠♦♣♥'[s]+n for s,n,t,h in cards)

def snapshot(cards,discarded,number):
 return dict(cards=cards+discarded,trash=len(discarded),number=number)

class Reminder:
 def __init__(self):
  self.archive=[{'deck':None,'owned':set()} for _ in range(3)]
  self.mode='idle'
  self.seen=[0]*3
  self.faces=[]
  self.nameplates=()
  self.seat_ids=None
  self.eliminated=[0]*3
  self.pending=None
  self.shops=0
  self.market_ids=()
  self.previous_decks=[None]*3
  self.snapshots=[None]*3
  self.history={}
  self.scroll_cache={}
  self.round_number=None
  self.round_attempts=0
  self.change=None
  self.retry_ids=0

 def restore(self,ids):
  for i,code in enumerate(ids):
   if not code or ids.count(code)!=1 or self.snapshots[i]:continue
   snap=self.history.get(code)
   if snap and not any(s is snap for s in self.snapshots):
    self.snapshots[i]=snap
    self.previous_decks[i]=[[s,n,t,False] for s,n,t,h in snap['cards']]

 def save_deck(self,i,cards,discarded):
  snap=snapshot(cards,discarded,self.round_number)
  prior=self.snapshots[i]
  if snap!=prior:
   delta={'座位':('上家','左家','右家')[i],'记录':'首次确认' if not prior else '更新'}
   if prior:
    before,after=ranks(prior['cards']),ranks(snap['cards'])
    delta.update({'新增':list((after-before).elements()),'减少':list((before-after).elements())})
   self.change=delta
  self.snapshots[i]=snap
  self.archive[i]['deck']=cards
  ids=self.market_ids if self.mode=='shop' else self.seat_ids
  if ids and ids[i] and ids.count(ids[i])==1:self.history[ids[i]]=snap


 def shop(self):
  self.scroll_cache.clear()
  self.shops+=1
  if self.shops==2:
   # During shopping the table vanishes but opponent pages remain accessible.
   # A shop invalidates held flags and live deck odds. Keep a separate last
   # composition for scouting only. Already purchased blessings cannot be sold.
   self.market_ids=self.seat_ids or tuple(reader.read_id(s) for s in self.nameplates)
   for i,snap in enumerate(self.snapshots):
    if not snap and self.archive[i]['deck']:
     snap=self.snapshots[i]=snapshot(self.archive[i]['deck'],[],self.round_number)
    if not snap:continue
    self.previous_decks[i]=[[s,n,t,False] for s,n,t,h in snap['cards']]
    if len(self.market_ids)>i and self.market_ids[i] and self.market_ids.count(self.market_ids[i])==1:
     if self.archive[i]['deck'] is not None:self.history[self.market_ids[i]]=snap
   self.round_number=None
   self.round_attempts=0
   self.archive=[{'deck':None,'owned':set(a['owned']) if self.mode=='battle' else set()} for a in self.archive]
   self.seen=[0]*3
  self.pending=None
  if self.shops>=2:
   self.mode='shop'
   self.nameplates=()
   self.faces=[]
   self.seat_ids=None

 def table(self,im):
  self.scroll_cache.clear()
  if self.mode!='battle':
   self.seen=[0]*3
   self.eliminated=[0]*3
   prior=self.archive
   self.archive=[{'deck':None,'owned':set()} for _ in range(3)]
   self.snapshots=[None]*3
   self.retry_ids=0
   self.round_number=None
   self.round_attempts=0
   old=self.previous_decks
   self.previous_decks=[None]*3
   ids=None
   if self.market_ids and (any(old) or any(a['owned'] or a['deck'] for a in prior)):
    ids=tuple(reader.read_id(strip) for strip in reader.table_strips(im))
    for i,code in enumerate(ids):
     if code and ids.count(code)==1 and self.market_ids.count(code)==1:
      j=self.market_ids.index(code)
      self.archive[i]['owned'].update(prior[j]['owned'])
      self.previous_decks[i]=prior[j]['deck'] or old[j]
   if self.history:
    self.restore(ids or tuple(reader.read_id(strip) for strip in reader.table_strips(im)))
    self.retry_ids=3 if sum(map(bool,self.snapshots))<len(self.history) else 0
   self.market_ids=()
   self.mode='battle'
  elif self.retry_ids:
   self.retry_ids-=1
   self.restore(tuple(reader.read_id(strip) for strip in reader.table_strips(im)))
  self.shops=0
  self.pending=None
  # Only keep the latest plate strips in memory. Run OCR lazily on opening a profile.
  self.nameplates=reader.table_strips(im)
  self.seat_ids=None
  self.faces=[im[y-24:y+24,x-24:x+24].copy() for x,y in ((720,62),(208,426),(1095,426))]
  for i,(x,y) in enumerate(((647,174),(388,352),(904,352))):
   if max(corr(im[y-24:y+24,x-64:x+64,1],R[k]) for k in ('out','out2','out3'))>.77:
    self.eliminated[i]=min(2,self.eliminated[i]+1)
   elif self.eliminated[i]<2:self.eliminated[i]=0

 def profile(self,im):
  v=im[:,:,1]
  _,a,_,(x,y)=cv.minMaxLoc(cv.matchTemplate(v[11:61,22:130],R['info'],5))
  if a<.81:
   self.pending=None
   return None
  if x<14:im=cv.copyMakeBorder(im[:-8,:-8],8,0,8,0,cv.BORDER_CONSTANT)
  self.aligned=im
  g=im[:,:,1]
  if corr(g[180:216,165:204],R['self'])>.79:
   self.pending=None
   return 'self'
  def wait(msg):
   self.pending=None
   return ['对手资料',msg,'只标记看过的页面，不写入我的牌库']
  # Hand is hidden during shopping. The blessing tab moves one place right.
  k=1 if corr(g[164:222,1040:1215],R['deck'])>.82 else 2 if corr(g[164:222,737:1056],R['buff'])>.82 else 0
  if not k:return wait('切到牌库或巫术祝福')
  player=reader.read_id(g[182:205,191:351],profile=True)
  i=None
  if self.mode=='battle' and self.faces:
   if self.seat_ids is None:
    self.seat_ids=tuple(reader.read_id(strip) for strip in self.nameplates)
   scores=reader.portrait_scores(self.faces,im)
   i=reader.identify(player,self.seat_ids,scores,self.eliminated)
  elif self.mode=='shop' and player and self.market_ids.count(player)==1:
   index=self.market_ids.index(player)
   if self.eliminated[index]<2:i=index
  kind='牌库' if k==1 else '祝福'
  if i is None:
   self.pending=None
   names=reader.blessings(im) if k==2 else ()
   return ['对手资料' if self.mode=='battle' else '对手 · '+kind,kind+' · 座位未确认，暂不归档','  '.join(sorted(names)) or '回到牌桌后自动匹配座位']
  label=('上家','左家','右家')[i]+' · '+kind
  rec=self.archive[i]
  if k==1:
   discarded=[]
   cache=self.scroll_cache.setdefault((i,player),{})
   cards=readdeck(im,discarded,cache)
   if cards is None or not (cards or discarded) or any(n=='?' for _,n,_,_ in cards+discarded):
    self.pending=None
    if cache and cards:
     seen=sum(c[1]!='?' for c in cards+discarded)
     return [label,'牌库未读全',f'已读 {seen}/{len(cards)+len(discarded)} 张，请横向滚动牌库']
    return [label,'牌库未读全','请保持牌面清晰，暂不更新']
   data=(tuple(map(tuple,cards)),tuple(map(tuple,discarded)))
   msg=f'共 {len(cards)+len(discarded)} 张 · 已抽 {sum(bool(h) for _,_,_,h in cards)} · 已弃 {len(discarded)}'
  else:
   data=tuple(sorted(reader.blessings(im)))
   if not data:
    self.pending=None
    return [label,'未读到祝福名称','请保持标题可见，暂不更新']
   msg='  '.join(data)
  # Verify both owner and content to reject frames captured while switching pages.
  signature=(i,k,player,data)
  stable=self.pending==signature
  self.pending=signature
  if stable:
   if k==1:self.save_deck(i,cards,discarded)
   else:
    rec['owned'].update(data)
    msg='  '.join(sorted(rec['owned']))
   self.seen[i]|=k
  note='已查看' if stable else '请停留片刻'
  if stable:
   read=scouting.infer(rec['owned'],rec['deck'])
   if read.label.endswith('已成型'):note=read.text
  return [label,note,msg]

 def lines(self):
  if self.mode!='battle':
   return ['商店结束后查看对手资料' if self.mode=='shop' else '回到牌桌后开始提醒','','','']
  flags=['out' if e>=2 else str(s) for e,s in zip(self.eliminated,self.seen)]
  left=sum(2-(int(f)&1)-(int(f)>>1) for f in flags if f!='out')
  return [f'本轮还需查看 {left} 页' if left else '本轮对手资料已查看完毕']+flags
