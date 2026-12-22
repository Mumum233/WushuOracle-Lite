from pathlib import Path
import cv2 as cv,numpy as np
R=dict(np.load(Path(__file__).with_name('ranks.npz')))
def match(a,b):
 return cv.minMaxLoc(cv.matchTemplate(a,b,cv.TM_CCOEFF_NORMED))[1]
def scroll_row(g,y):
 # The scrollbar moves with the viewport. Use its fraction and the first
 # intact corner together; repeated ranks cannot identify overlap.
 for line in g[y+62:y+78,580:1148]:
  xs=np.flatnonzero(line>175)
  if len(xs)<65 or xs[-1]-xs[0]+1>len(xs)+3:continue
  left=580+int(xs[0])
  if left<599 or left+len(xs)>1129:continue
  import chinese_ocr
  label=chinese_ocr.number(g[y+36:y+63,466:500])
  if not label.isdigit() or not 13<=int(label)<=52:return (0,[])
  total=int(label)
  mask=(g[y-8:y+66,516:1193]>88).astype('uint8')
  boxes=sorted(cv.boundingRect(c) for c in cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0])
  slots=[]
  for a,b,w,h in boxes:
   if not (44<=w<=50 and 60<=h<=68):continue
   x=516+a
   pos=(left-604)*total/520+(x-524.25)/53.35
   j=round(pos)
   if abs(pos-j)<.26 and 0<=j<total:slots.append((j,x,y-8+b))
  return total,slots
 return None

def readdeck(im,discarded=None,cache=None):
 g=im[:,:,1]
 if match(g[238:259,864:1124],R['tab'])<.87:return None
 out=[]
 for i,y in enumerate([267,340,413,486]):
  scroll=scroll_row(g,y)
  if scroll:
   total,slots=scroll
   if not total:
    out.append([i,'?','',False])
    continue
  else:
   slots=[(j,round(524.25+j*53.35),y) for j in range(13)]
  current={}
  for j,x,cy in slots:
   y=cy
   c=im[y:y+64,x:x+47];a=g[y:y+64,x:x+47]
   if c.max()<119 or c.mean()<57 and c[:,:,2].max()<116:break
   trash=match(a[17:46,10:38],R['trash'])>.79
   held=match(a[16:48,10:38],R['hand'])>.72
   if not trash and c.mean()<68:break
   vals={}
   for k,b in R.items():
    if '_' in k:vals[k[0]]=max(vals.get(k[0],0),match(g[y-2:y+23,x-2:x+23],b))
   n,m=sorted(vals,key=vals.get,reverse=True)[:2]
   if vals[n]<.64 or vals[n]-vals[m]<.035:n='?'
   b,h,r=np.median(c[4:25,21:42],axis=(0,1))
   tag='黄金' if r>b+65 else '王国' if b>r+70 else '多彩' if b>h+17 and b>r+8 else '回溯' if h<226 else ''
   current[j]=([i,'10' if n=='T' else n,'' if held or trash else tag,bool(held and not trash)],trash)
  if scroll:
   previous=cache.get(i) if cache is not None else None
   merged={}
   if previous and previous[0]==total:
    merged=previous[1].copy()
    if any(k in merged and merged[k]!=v for k,v in current.items() if v[0][1]!='?'):merged.clear()
   merged.update({k:v for k,v in current.items() if v[0][1]!='?'})
   if cache is not None:cache[i]=(total,merged)
   current={k:merged.get(k,([i,'?','',False],False)) for k in range(total)}
  elif cache is not None:cache.pop(i,None)
  for card,trash in current.values():
   if not trash:out.append(card)
   elif discarded is not None:discarded.append(card)
 return out
