"""Local table state. A tie or healing can extend even a sudden-death round."""
from pathlib import Path
import cv2 as cv
import numpy as np

with np.load(Path(__file__).with_name('endgame.npz')) as data:
 stop_icon=data['stop']
 done_icon=data['done']

SEATS=('上','左','右')
ROWS=[[(round(599+15.3*i),110) for i in range(10)],
      [(round(308-2.85*i),round(293+12.3*i+.15*i*i)) for i in range(10)],
      [(round(980+2.85*i),round(257+11.8*i+.17*i*i)) for i in range(10)]]
SHOP=[(round(35+13.83*i),672) for i in range(10)]
def hearts(im,row):
 x,y=np.array(row).T
 a=im[y[:,None,None]+np.arange(-4,5)[None,:,None],x[:,None,None]+np.arange(-5,6)].astype('int16')
 b,g,r=a.transpose(3,0,1,2)
 orange=((r>125)&(r-g>45)&(g-b>35)).sum((1,2))
 full=orange>=34
 empty=(orange<6)&(g.mean((1,2))>20)&(g.mean((1,2))<100)&(g.max((1,2))<145)
 if not (full|empty).all() or np.any(full[1:] & ~full[:-1]):return None
 return int(full.sum())

def flags(im):
 stopped=[]
 for x,y in ((601,541),(602,156),(345,333),(857,333)):
  a=im[y-12:y+44,x-20:x+114]
  b,g,r=cv.split(a.astype('int16'))
  blue=((b>160)&(b-r>85)&(b-g>30)&(g>75))
  count=blue.sum()
  # The translucent right banner loses contrast over a red card.
  threshold=.76 if x==857 and count>1750 else .82
  stopped.append(bool(count>950 and cv.minMaxLoc(cv.matchTemplate(a,stop_icon,5))[1]>threshold))
 done=cv.minMaxLoc(cv.matchTemplate(im[528:590,580:718],done_icon,5))[1]>.85
 return stopped,done

def stage(hp,rivals):
 active=[v for v in rivals if v!=0]
 if not hp or not active:return ''
 mine,loss=hp
 finish=all(v is not None and v<=loss for v in active)
 if mine<=loss and finish:return '决胜轮'
 if mine<=loss:return '输即出局'
 if finish:return '赢可收官'
 if len(active)==1:return '单挑'
 return ''

def update(c,im,hp,eliminated):
 c.stopped,c.decided=flags(im)
 rivals=[]
 for i,row in enumerate(ROWS):
  v=hearts(im,row)
  rivals.append(0 if eliminated[i]>=2 else v or None)
 # A single obscured frame before entering the shop used to erase
 # last known rival health. Keep only observations from this battle.
 if getattr(c,'health_epoch',None)!=c.epoch or getattr(c,'health_new',True):
  c.health_memory=[None]*3
  c.health_epoch=c.epoch
  c.health_new=False
 for i,v in enumerate(rivals):
  if v is not None:c.health_memory[i]=v
 c.rival_hp=rivals
 c.stage=stage(hp,rivals)
 if hp:
  c.last_table=(c.epoch,hp,tuple(c.health_memory))
 return ' '.join(SEATS[i]+(str(v) if v else '?')+('停' if c.stopped[i+1] else '') for i,v in enumerate(rivals) if v!=0)

def market(c,s):
 # No rival hearts on the shop screen. Keep the last observed values labelled.
 prev=getattr(c,'last_table',None)
 c.health_new=True
 mine=s.get('hp')
 rivals=()
 loss=0
 if prev and prev[0]==c.epoch:
  _,(old,loss),values=prev
  rivals=tuple(v for v in values if v!=0)
  if mine and mine>old+1:rivals=();loss=0
  if not mine:mine=old
 danger=bool(mine and mine<=(loss or 3)) if mine else getattr(c,'last_critical',False)
 finish=bool(rivals and all(v is not None and v<=loss for v in rivals))
 duel=len(rivals)==1
 late=bool(rivals and loss==3 and all(v is not None and v<=2*loss for v in rivals))
 # A vulnerable opponent can be eliminated with one win even if
 # another opponent is still healthy. Also contest a potential finish
 # when previous hearts were within two penalties and our HP held.
 vulnerable=any(v is not None and v<=loss for v in rivals)
 close=bool(rivals and mine and mine>=old and all(v is not None and v<=2*loss for v in rivals))
 push=danger or finish or late or duel or vulnerable or close
 c.finish_window=finish or duel or close
 c.market_pressure='保命' if danger else '收官' if finish else '单挑' if duel else '争取淘汰' if vulnerable else '残局' if push else '常规'
 label='决胜准备' if danger and finish else '保命优先' if danger else '赢可收官' if finish else '单挑补强' if duel else '争取淘汰' if vulnerable else '残局补强' if late or close else ''
 if label and rivals:label+=' · 上轮敌血'+'/'.join(str(v or '?') for v in rivals)
 c.end_shop=push
 c.end_label=label
 return push
