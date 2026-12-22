"""Project the three table rows into upright cards before reading corner and pip."""
from functools import lru_cache
import cv2 as cv
import numpy as np
from handrules import D, is_eight, soft_count
from pathlib import Path
with np.load(Path(__file__).with_name('corner_ink.npz')) as bank:
    ref=dict(bank)

RANKS = [(k[1],v) for k,v in D.items() if k.startswith("r")]

def quad(seat,offset):
    if seat==3:
        x=648+101.5*offset
        return np.float32([(x-40.5,513),(x+40.5,513),(648+(x-607.5)*1.046,616),(648+(x-688.5)*1.046,616)])
    if seat==0:
        x=648+80*offset
        return np.float32([(x-32,141),(x+32,141),(648+(x-616)*1.035,205),(648+(x-680)*1.035,205)])
    def project(t,inner):
        y=357.8+70*t/(1-.046*t)
        x=462-.13*(y-205) if inner else 367.5-.194*(y-205)
        return (x if seat==1 else 1295.5-x,y)
    a,b=offset-.4,offset+.4
    if seat==2:a,b=b,a
    return np.float32([project(a,1),project(b,1),project(b,0),project(a,0)])

def rect(im,q):
    target=np.float32([(0,0),(62,0),(62,86),(0,86)])
    return cv.warpPerspective(im,cv.getPerspectiveTransform(q,target),(62,86))

def quads(seat,count):
    pitch=min(1,4.2/count)
    return [quad(seat,(k-(count-1)/2)*pitch) for k in range(count)]
@lru_cache(None)
def edge_samples(seat,count):
    # Sample a strip on both sides of each projected boundary, avoiding
    # the central decision banner. Cache coordinates across video frames.
    q=np.stack(quads(seat,count))
    t=np.linspace(.04,.95,30)[None,:,None]
    left=q[:,0,None]*(1-t)+q[:,3,None]*t
    right=q[:,1,None]*(1-t)+q[:,2,None]*t
    edge=np.stack([left,right],axis=1)
    inward=(right-left)[:,None]*np.array([1.,-1.])[None,:,None,None]
    points=edge[:,:,:,None,:]+inward[:,:,:,None,:]*np.array([-.055,.04,.18,.3,.55,.76])[None,None,None,:,None]
    x,y=np.rint(points).astype(int).transpose(4,0,1,2,3)
    return y,x

def layout(im,seat):
    best=(0,0)
    for count in range(1,6):
        y,x=edge_samples(seat,count)
        vals=im[y,x,1].astype('float32')
        light=(vals[:,:,:,1:]>140).mean(axis=(1,2,3))
        bright=light.mean()
        if bright<.38 or light.min()<.26:continue
        edges=np.clip((vals[:,:,:,1]-vals[:,:,:,0])/145,0,1).mean(axis=2)
        # Outer edges determine width even with five cards touching.
        boundary=(edges[0,0]+edges[-1,1])/2 if seat!=2 else (edges[0,1]+edges[-1,0])/2
        if boundary<.12 and edges.mean()<.3:continue
        best=max(best,(bright+.6*edges.mean()+.55*boundary+.125*count,count))
    return best[1]

def masks(tile):
    b,g,r=cv.split(tile.astype('int16'))
    # Avoid the black writing and blue outline of the action label.
    return ((g<106)&(r<110)&(b<119)&(r>23)).astype('uint8'), ((r-g>40)&(r-b>28)&(b>25)&(g>15)).astype('uint8')

def normalized(ink):
    x,y,w,h=cv.boundingRect(ink)
    if w<7 or h<10:return None
    return cv.resize(ink[y:y+h,x:x+w].astype('float32'),(22,26),interpolation=cv.INTER_AREA)

def ranks(tile):
    answers=[]
    for red,ink in enumerate(masks(tile)):
        part=ink[1:28,2:27]
        _,labels,stats,_=cv.connectedComponentsWithStats(part)
        keep=(stats[:,2]>=4)&(stats[:,4]>=15)&(stats[:,3]>=14)&(stats[:,1]<9)
        keep[0]=False
        q=normalized(keep[labels].astype('uint8'))
        if q is None:continue
        losses=sorted((float(np.abs(v-q).mean()),r) for r,v in RANKS)
        err,n=losses[0]
        gap=next(d for d,r in losses if r!=n)-err
        if n in ("8","3") and err<.23 and is_eight(q):n,gap="8",.1
        answers.append((round(err,3),n,round(gap,3),red))
    return min(answers,default=(1,'?',0,None))

def fits(tile,red):
    from shopguide import symbols
    ink=masks(tile)[red]
    result=[]
    for name,v in symbols.items():
        if (name in 'HD')!=red:continue
        areas=[]
        for x,y,w,h in [(13,43,23,23),(44,62,39,39)]:
            # Measure shape even when the stem is separate or the card is clipped.
            shape=cv.resize(v,(w,h))
            patch=ink[max(0,y-h//2-3):y+h//2+4,max(0,x-w//2-4):x+w//2+5]
            padded=cv.copyMakeBorder(patch,0,2,3 if x==13 else 0,5,0)
            areas.append(round(cv.minMaxLoc(cv.matchTemplate(padded.astype('float32'),shape,5))[1],2))
        result.append((name,*areas))
    return result

def partial(tile,seat,count):
    # Side banners cover the same central strip of the table. Compare
    # only the outer strokes still visible in the rank corner.
    results={}
    for red,ink in enumerate(masks(tile)):
        patch=ink[4:26,:28].astype('float32')
        view=slice(3,10) if seat==1 else slice(18 if count==2 else 14,24)
        if patch[:,view].sum()<18:continue
        for k,v in RANKS:
            w=24 if k=='T' else 20
            a=np.zeros((24,30),np.float32)
            a[:,(15-w//2):(15+w//2)]=cv.resize(v,(w,24))
            loss=min(np.abs(patch[:,view]-a[y:y+22,x:x+28][:,view]).mean() for y in range(3) for x in range(3))
            results[k,red]=min(loss,results.get((k,red),1))
    return sorted((round(float(v),3),k,r) for (k,r),v in results.items())

def symbol(tile,n,red,seat):
    if red is None:return '?'
    a,b=fits(tile,red)
    if max(a[1],b[1])>=.60 and abs(a[1]-b[1])>=.065 or max(a[1],b[1])>=.55 and abs(a[1]-b[1])>.12:
        return max(a,b,key=lambda r:r[1])[0]
    if n in ('J','K','Q'):return '?'
    if max(a[2],b[2])>=.63 and abs(a[2]-b[2])>=.08:
        return max(a,b,key=lambda r:r[2])[0]
    # A banner often leaves only the base of the large suit in view.
    ink=masks(tile)[red]
    if red:
        low=ink[68:75,40:53]
        if low.mean()>.57 and ink[75:78,43:49].mean()>.44:
            if low[:,4:9].mean(axis=0).min()<.43:return 'D'
            if low.mean()>.86 and ink[46:51,52:59].mean()>.8:return 'H'
    elif seat==1:
        # The notch between two club leaves is deeper than a spade's.
        if ink[45:50,43:48].mean()>.6 and ink[62:68,51:56].mean()>.65:
            return 'C' if ink[53:58,42:49].mean()<.6 else 'S'
    elif seat==0 and ink[64:69,51:56].mean()>.7:
        if ink[65:70,36:41].mean()>.65 and ink[65:70,43:46].mean()<.3:return 'C'
    return '?'


def retry(tile,seat,count,index):
    # Search a few pixels around the projected corner. Where a side
    # banner cuts the digit, use only the half outside the banner.
    sl=slice(0,23)
    if seat==1 and count%2 and index==count//2:sl=slice(0,7)
    if seat==2 and count==4 and index==1:sl=slice(11,22)
    if seat==2 and count==2 and index==0:sl=slice(12,21)
    scores=[]
    for red,m in enumerate(masks(tile)):
        patch=m[:29,sl.start:sl.stop+6]
        if patch.sum()<20:continue
        for n,t in ref.items():
            match=cv.minMaxLoc(cv.matchTemplate(patch,t[:,sl],5))[1]
            scores.append((round(match,3),n,red))
    return sorted(scores,reverse=True)

def read(im,seat,points=None,cap=None,tags=frozenset()):
    count=layout(im,seat)
    if not count:return []
    cards=[]
    ambiguous=[]
    for i,q in enumerate(quads(seat,count)):
        tile=rect(im,q)
        err,n,gap,red=ranks(tile)
        if err>.225 or (gap<.033 and not (n=='8' and gap>.012 and err<.20)):
            n='?'
            if seat in (1,2) and i==(count-1)//2:
                choices=partial(tile,seat,count)
                if len(choices)>1 and choices[0][0]<.175 and choices[1][0]-choices[0][0]>.04:
                    err,n,red=choices[0]
        if n=='?':
            scores=retry(tile,seat,count,i)
            if len(scores)>=2:
                best,candidate,color=scores[0]
                if best>.58 and best-scores[1][0]>(.16 if seat==1 and count%2 and i==count//2 else .09):
                    n,red=candidate,color
                elif seat in (1,2) and best>.42:
                    # Use points only to disambiguate visible strokes, not
                    # to invent a hidden face or choose among 10, J, Q, K.
                    ambiguous.append((i,tile,[(r,c) for val,r,c in scores if val>max(.4,best-.15)]))
        cards.append(('10' if n=='T' else n,symbol(tile,n,red,seat)))
    if points and len(ambiguous)==1 and not tags&{'命结','裁军','换血','7的挽歌'}:
        i,tile,candidates=ambiguous[0]
        allowed=[]
        for name,color in candidates:
            rank='10' if name=='T' else name
            trial=cards[:i]+[(rank,'?')]+cards[i+1:]
            if soft_count(trial,points,cap or points,tags) is not None:
                allowed.append((rank,symbol(tile,name,color,seat)))
        if len(allowed)==1:cards[i]=allowed[0]
        elif len({color for _,color in candidates})==1:
            cards[i]=('?',symbol(tile,'?',candidates[0][1],seat))
    # The right-hand stack is read from the bottom of the screen up.
    return cards[::-1] if seat==2 else cards
