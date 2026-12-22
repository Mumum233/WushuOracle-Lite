from deckreader import readdeck
import cv2 as cv,numpy as np
from pathlib import Path
from functools import lru_cache
base=Path(__file__).resolve().parent
ref=dict(np.load(base/'features.npz'))
def score(area,key):
 return cv.minMaxLoc(cv.matchTemplate(area,ref[key],cv.TM_CCOEFF_NORMED))[1]
def identify(area,prefix,threshold=.78):
 return cached_identify(area.tobytes(),area.shape,prefix,threshold)
@lru_cache(maxsize=96)
def cached_identify(raw,size,prefix,threshold):
 area=np.frombuffer(raw,np.uint8).reshape(size)
 scores=sorted(((score(area,k),k[len(prefix):].split('_')[0]) for k in ref if k.startswith(prefix)),reverse=True)
 return scores[0][1] if scores[0][0]>=threshold else '?'
def extra_count(area):
 a,b=score(area,'extra'),score(area,'extra2')
 return (2 if b>a else 1) if max(a,b)>.82 else 0
backs=dict(np.load(base/'backs.npz'))
def back(im):
 # The stack drops as the draw pile shrinks. Compare the upper and lower
 # artwork at nearby heights, ignoring the remaining-count bubble.
 crops=[cv.resize(im[558+dy:671+dy,899:990],(23,28),interpolation=cv.INTER_AREA)
        for dy in (0,-2,2,-4,4)]
 def delta(c,x):
  m=cv.absdiff(c,x).mean(2)
  return np.minimum(np.vstack((m[:7],m[16:])),65).mean()
 scores=sorted((*min((delta(c,x),i) for k,x in backs.items() if k.startswith(n)
                       for i,c in enumerate(crops)),n) for n in ("普通","多彩","黄金","王国","回溯"))
 loss,index,name=scores[0]
 c=crops[index]
 margin=scores[1][0]-loss
 if name=='黄金' and loss<21 and margin>15:
  b,g,r=cv.split(c.astype('int16'))
  if ((r-b>65)&(g-b>40)).mean()>.45:return name
 return name if loss<18 and margin>4 else ''
icons=dict(np.load(base/'blessings.npz'))

with np.load(base/'shop19.npz') as new:
 ref.update({k:new[k] for k in new if k.startswith('gold')})
 icons['集群']=new['cluster']

from goldocr import read_balance
with np.load(base/'shop_icons_v2.npz') as extra_icons:
 ref.update(dict(extra_icons))

def _gold_parts(area):
 # Locate digits independently of the right-aligned balance width.
 boxes=sorted(cv.connectedComponentsWithStats((area>125).astype('uint8'))[2][1:].tolist())
 if not 1<=len(boxes)<=2:return []
 if any(not (3<=w<=11 and 10<=h<=13 and 20<=n<=85 and 2<=y<=7) for x,y,w,h,n in boxes):return []
 if not 21<=boxes[-1][0]+boxes[-1][2]<=27:return []
 if len(boxes)==2 and not 1<=boxes[1][0]-boxes[0][0]-boxes[0][2]<=4:return []
 return [cv.resize(area[y:y+h,x:x+w],(12,16),interpolation=cv.INTER_LINEAR) for x,y,w,h,n in boxes]

_gold_digits=[]
for _key,_img in ref.items():
 if _key.startswith('gold'):
  _digits=_key[4:].split('_')[0]
  _parts=_gold_parts(_img)
  if len(_digits)==len(_parts):_gold_digits.extend(zip(_digits,_parts))

def _read_gray(area):
 known=identify(area,'gold',.92)
 if known!='?':return known
 digits=''
 for part in _gold_parts(area):
  scores={}
  for digit,t in _gold_digits:
   scores[digit]=max(scores.get(digit,-1),float(cv.matchTemplate(part,t,cv.TM_CCOEFF_NORMED)[0,0]))
  ranked=sorted(scores,key=scores.get,reverse=True)
  if len(ranked)<2 or scores[ranked[0]]<.80 or scores[ranked[0]]-scores[ranked[1]]<.09:return '?'
  digits+=ranked[0]
 return digits if len(digits)==2 and digits[0]!='0' else '?'

def read_gold(area):
 value=_read_gray(area)
 return read_balance(area) if value=='?' else value

def shape(a,thr):
 m=(a>thr).astype('uint8')
 x,y,w,h=cv.boundingRect(m)
 if min(w,h)<8:return np.zeros(576)
 z=cv.resize(m[y:y+h,x:x+w].astype('float32'),(24,24),interpolation=cv.INTER_AREA).flatten()
 z-=z.mean()
 return z/(np.linalg.norm(z)+1e-6)

wiki=dict(np.load(base/'wiki_shapes.npz'))
vectors=np.stack(list(wiki.values()))
labels=list(wiki)
def glyph(a):
 vals=vectors@shape(a,170)
 i,j=vals.argsort()[-2:]
 return labels[j] if vals[j]>.70 and vals[j]-vals[i]>.12 else '?'
def shop_icon(im,x,dy=0):
 a=im[239+dy:327+dy,x+54:x+142,1].copy()
 a[:9,:10]=0
 a[:9,-10:]=0
 return glyph(a)
def owned(im):
 panel=im[634:685,247:583,1]
 result=[]
 for i in range(6):
  crop=panel[:,48*i:48*i+48]
  (a,name),(b,_)=sorted(((cv.minMaxLoc(cv.matchTemplate(crop,t,cv.TM_CCOEFF_NORMED))[1],n) for n,t in icons.items()),reverse=True)[:2]
  if a<=.78 or a-b<=.09:name=glyph(crop[7:43,7:43])
  if name=='?':
   # Thin diagonal bars disappear at the usual threshold on small HUD icons.
   # Require a strong, isolated match at two lower thresholds.
   inner=crop[7:43,7:43]
   def candidate(threshold):
    scores=vectors@shape(inner,threshold)
    i,j=scores.argsort()[-2:]
    return labels[j] if scores[j]>.79 and scores[j]-scores[i]>.145 else '?'
   low=candidate(97)
   if low!='?' and low==candidate(121):name=low
   if name=='?' and i<4:
    def siege(level):
     scores=vectors@shape(inner,level)
     p,q=scores.argsort()[-2:]
     return labels[q]=='夺城' and scores[q]>.55 and scores[q]-scores[p]>.18
    if all(siege(k) for k in (145,170,202)):name='夺城'
  if name!='?' and name not in result:result.append(name)
 return result

import chinese_ocr as ocr
def shop_amounts(g):
 balance=g[26:48,1179:1208]
 fee=g[99:125,967:990]
 gold=read_gold(balance)
 cost=identify(fee,'fee')
 if gold=='?':gold=ocr.number(balance)
 if cost=='?':cost=ocr.number(fee,9)
 return gold,cost

with np.load(base/'turns.npz') as turns:
 _round_one=turns['round1']

def first_shop(im):
 # Round one uses the middle three physical columns. Never renumber sold slots.
 first=cv.minMaxLoc(cv.matchTemplate(im[19:55,141:189,1],_round_one,cv.TM_CCOEFF_NORMED))[1]
 return first>.84

def shelf_positions(im,first=None):
 if first is None:first=first_shop(im)
 narrow=first and all(im[300:500,x:x+150,1].mean()<65 for x in (235,1070))
 return enumerate(range(1,4) if narrow else range(5),start=1)

def scan(frame,t,g=None):
 im=frame if frame.shape[:2]==(720,1280) else cv.resize(frame,(1280,720))
 if g is None:g=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
 if score(g[94:129,211:406],'shop')<.85:
  deck=readdeck(im)
  if deck and sum(x[1]=="?" for x in deck)<=1 and sum(x[3] for x in deck)<=15:return dict(t=t,mode='牌库',cards=deck)
  tag=back(im)
  return dict(t=t,mode='对战' if tag or score(g[24:86,275:434],'battle')>.67 else '其他',back=tag)
 import rules
 vocabulary=rules.RULES.keys() | {k[4:].split('_')[0] for k in ref if k.startswith('word')}
 gold,cost=shop_amounts(g)
 items=[]
 first=first_shop(im)
 for position,i in shelf_positions(im,first):
  x=218+i*209
  top=g[172:252,x:x+88]
  # Anchor each item separately. Highlighting lifts just one card.
  anchors=[]
  for key in ('lock','free'):
   _,confidence,_,(_,y)=cv.minMaxLoc(cv.matchTemplate(top,ref[key],cv.TM_CCOEFF_NORMED))
   anchors.append((confidence,y,key))
  confidence,y,key=max(anchors)
  if confidence<.66:continue
  dy=min(3,max(-43,y-47))
  lock,free=anchors[0][0],anchors[1][0]
  name=ocr.title(g[366+dy:394+dy,x+9:x+137],vocabulary)
  if name=='?':
   name=identify(g[200+dy:344+dy,x+37:x+161],'id',.73)
   if name.endswith(('牌包','变化')):name=identify(g[317+dy:405+dy,x+6:x+131],'word',.79)
  if name=='?':name=shop_icon(im,x,dy)
  price=identify(g[440+dy:519+dy,x+136:x+197],'price',.83)
  if price=='?':price=ocr.price(g[487+dy:513+dy,x+144:x+192])
  if price=='?':
   # Red prices have much stronger contrast in the green channel.
   green=im[487+dy:513+dy,x+144:x+192,1]
   price=ocr.price(green)
  items.append([position,name,price,lock>free])
 return dict(t=t,mode='商店',first_shop=first,owned=owned(im),gold=gold,slots=identify(g[627:674,186:238],'slot'),extra=extra_count(g[634:664,544:579]),fee=cost,items=items)
