"""Visible opponent ranks are partial evidence. Never infer covered faces from points."""
import cv2 as cv
import numpy as np
import rules
from handrules import D, soft_count, remember_faces, tally

SEATS = ('上家','左家','右家')
RANKS = [(k[1],v) for k,v in D.items() if k.startswith('r')]

def read_faces(im,seat,points=None,cap=None,tags=frozenset()):
    from table_faces import read
    cards=read(im,seat,points,cap,tags)
    if cards and any(n!='?' for n,s in cards):return cards
    # Unusual layouts (e.g. a large hand) still get a local glyph scan.
    return scan(im,seat)

def scan(im,seat):
    if seat==0:
        region = im[135:201,425:866]
    elif seat==1:
        region = cv.rotate(im[205:502,288:481],cv.ROTATE_90_COUNTERCLOCKWISE)
    else:
        region = cv.rotate(im[205:502,810:1005],cv.ROTATE_90_CLOCKWISE)
    ink = (region[:,:,1]<114).astype('uint8')
    boxes = sorted(cv.connectedComponentsWithStats(ink)[2][1:].tolist())
    parts = [(x,y,w,h) for x,y,w,h,count in boxes if 5<=w<=31 and
             ((seat==0 and 5<=y<=12 and 14<=h<=18) or (seat!=0 and 16<=y<=62 and 23<=h<=33))]
    cards = []
    while parts:
        x,y,w,h = parts.pop(0)
        if w<h*.5 and parts:
            u,v,z,t = parts[0]
            if 0<=u-x-w<=3 and abs(y-v)<=2 and abs(t-h)<=3:
                w=u+z-x
                parts.pop(0)
        norm = cv.resize(ink[y:y+h,x:x+w].astype('float32'),(22,26),interpolation=cv.INTER_AREA)
        losses = sorted((float(np.abs(q-norm).mean()),r) for r,q in RANKS)
        err,n = losses[0]
        if err>.18 or next(d for d,r in losses if r!=n)-err<.04:
            continue
        # Require a distinct suit glyph below the face. A badge may obscure it.
        suit='?'
        for a,b,c,d,_ in boxes:
            if abs(a+c/2-x-w/2)>7 or not (h*1.12<=b-y<=h*1.56 and .70*h<d<1.18*h and 10<=c<=30):
                continue
            from shopguide import symbols
            glyph = ink[b:b+d,a:a+c]
            region_color=region[b:b+d,a:a+c].astype('int16')
            red=np.median((region_color[:,:,2]-region_color[:,:,1])[glyph>0])>65
            q=cv.resize(glyph.astype('float32'),(22,26),interpolation=cv.INTER_AREA)
            fits=sorted((float(np.abs(v-q).mean()),s) for s,v in symbols.items() if (s in 'HD')==red)
            if fits[0][0]<.155 and fits[1][0]-fits[0][0]>.05:
                suit=fits[0][1]
        cards.append(('10' if n=='T' else n,suit))
    return cards

def snapshot_agrees(held,visible):
    rest=held.copy()
    for rank,suit in sorted(visible,key=lambda pair:pair.count('?')):
        index=next((i for i,(r,s) in enumerate(rest) if rank in ('?',r) and suit in ('?',s)),None)
        if index is None:return False
        rest.pop(index)
    return True

def describe(im,c,archive,opp,bust,bonus):
    # Keep the busted hand on the record panel, outside the decision pool.
    rows=[]
    for i,n in enumerate(opp):
        tags=archive[i]['owned']
        deck=archive[i]['deck'] or []
        cap=c.rival_caps[i]
        visible=remember_faces(c,i,read_faces(im,i,n,cap,tags),n)
        held=[(r,rules.SUIT[j]) for j,r,t,h in deck if h]
        matched=bool(n and cap and held and soft_count(held,n,cap,tags) is not None
                     and snapshot_agrees(held,visible))
        faces=visible
        if matched:
            if len(held)!=len(visible) or any('?' in pair for pair in visible):
                faces=held
        printed=bonus[i+1]
        score=None
        extra=printed
        if not bust[i] and n is not None:
            score,_,_,extra,_=tally(tags,n,cap,faces,printed,deck,ordered=faces is visible)
        row={'位置':SEATS[i],'点数':n,'上限':cap,'血量':c.rival_hp[i],
             '停牌':bool(c.stopped[i+1]),'爆牌':bool(bust[i]),'估分':score,'已计加分':extra,
             '祝福':sorted(tags),'手牌快照' if matched else '可见部分':[s+r for r,s in faces]}
        if deck:
            row['牌库快照']=[rules.SUIT[j]+r+(t or '') for j,r,t,h in deck]
        rows.append(row)
    return rows
