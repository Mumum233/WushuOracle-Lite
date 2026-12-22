"""One match, one record per blessing. A recommendation is not a confirmed bonus."""
import cv2 as cv
import numpy as np
import rules, builds


def marked_suit(im, symbols):
    """Read a suit inside a unique selected tile, away from the gold and confirm buttons."""
    image=im[125:563,90:1190]
    b,g,r=cv.split(image)
    yellow=((b<98)&(g>175)&(r>195)).astype('uint8')
    contours,_=cv.findContours(yellow,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
    tiles=[]
    for contour in contours:
        x,y,w,h=cv.boundingRect(contour)
        if not (75<=w<=290 and 90<=h<=405 and .42<w/h<1.5):continue
        border=yellow[y:y+h,x:x+w]
        if min(border[:7].max(0).mean(),border[-7:].max(0).mean(),
               border[:,:7].max(1).mean(),border[:,-7:].max(1).mean())<.6:continue
        tiles.append((x,y,w,h))
    if len(tiles)!=1:return None
    x,y,w,h=tiles[0]
    inside=g[y+6:y+h-6,x+6:x+w-6]
    hits=set()
    for mask in (inside<130,inside>190):
        # Suit art can be split into a stem and several lobes. Join nearby
        # components only for grouping, then measure the original ink.
        grouped=cv.morphologyEx(mask.astype('uint8'),cv.MORPH_CLOSE,np.ones((7,7),np.uint8))
        _,ids,stats,_=cv.connectedComponentsWithStats(grouped)
        for idx,(a,b,w,h,area) in enumerate(stats[1:],1):
            if min(w,h)<26 or not .65<w/h<1.48 or area<400:continue
            ink=((ids[b:b+h,a:a+w]==idx)&mask[b:b+h,a:a+w]).astype('float32')
            q=cv.resize(ink,(22,26),interpolation=cv.INTER_AREA)
            ranks=sorted((np.abs(q-template).mean(),s) for s,template in symbols.items())
            if ranks[0][0]<.14 and ranks[1][0]-ranks[0][0]>.06:
                hits.add(ranks[0][1])
    return next(iter(hits)) if len(hits)==1 else None


class SuitMemory:
    def __init__(self):
        self.recommended={}
        self.last_recommendation=None
        self.observed={}
        self.recent=set()
        self.pending=None
        self.branch_candidate=None
        self.branch_inferred=None

    def branch_suit(self,context):
        if '分支' in context.choice:return context.choice['分支']
        if self.branch_inferred and self.branch_inferred[0]==context.epoch:
            return self.branch_inferred[1]

    def check_branch(self,context,cards,extra):
        # Two different hand lengths must independently identify a unique suit.
        if '分支' in context.choice or extra<=0:return
        counts=[sum(i==j for i,_,_,_ in context.deck) for j in range(4)]
        matches=[s for s,n in zip(rules.SUIT,counts) if n//2==extra]
        if len(matches)!=1:
            self.branch_candidate=None
            return
        key=(context.epoch,matches[0])
        if self.branch_inferred!=key:self.branch_inferred=None
        prev=self.branch_candidate
        if prev and prev[0]==key and len(cards)>len(prev[1]) and tuple(cards[:len(prev[1])])==prev[1]:
            self.branch_inferred=key
        self.branch_candidate=(key,tuple(cards))

    def selection(self,owned,main,marked,visible):
        known=owned & rules.CHOICE
        if self.pending is None:
            self.pending=dict(before=known,added=set(self.recent),repeat=0,mark=None,wait=0)
        p=self.pending
        p['added'].update((visible & rules.CHOICE)-p['before'])
        p['recommend']=rules.SUIT[builds.SUITS.index(main)] if main in builds.SUITS else None
        if p['recommend']:self.last_recommendation=p['recommend']
        # One blank transition frame may follow a stable selection.
        if not marked and p['repeat']>=2 and not p.get('fading'):
            p['fading']=True
            return
        p['fading']=False
        if marked and marked==p['mark']:
            p['repeat']+=1
        else:
            p['repeat']=int(bool(marked))
        p['mark']=marked

    def after(self,context,previous=None):
        owned=context.effective() & rules.CHOICE
        if previous is not None and owned-previous:
            self.recent=owned-previous
        elif previous is None:
            self.recent.clear()
        if self.pending is None:return
        p=self.pending
        # Never assign a new selection to an older unrecorded blessing
        # simply because its icon was the only one readable on this frame.
        added=owned-p['before']
        visible_new=p['added']-p['before']
        conflict=bool(visible_new and added and added!=visible_new)
        if not added and not visible_new:
            added=owned & p['added']
        if conflict:
            self.pending=None
            self.recent.clear()
            return
        if len(added)==1:
            name=next(iter(added))
            if p['recommend']:self.recommended[name]=p['recommend']
            if p['repeat']>=2:
                self.observed[name]=p['mark']
                context.choice.setdefault(name,p['mark'])
        elif not added and p['wait']<3:
            p['wait']+=1
            return
        self.pending=None
        self.recent.clear()

    def for_build(self,context):
        active=context.effective() & rules.CHOICE
        known={k:v for k,v in context.choice.items() if k in active}
        if '分支' in active and self.branch_suit(context):
            known['分支']=self.branch_suit(context)
        # Only a fallback for direction. Confirmed choices always take precedence.
        return known or {k:v for k,v in self.recommended.items() if k in active}

    def note(self,context):
        active=context.effective() & rules.CHOICE
        def label(s):
            return builds.SUITS[rules.SUIT.index(s)]
        notes=[]
        for k in sorted(active):
            if k in context.choice:notes.append(k+'选'+label(context.choice[k]))
            elif k=='分支' and self.branch_suit(context):notes.append('分支推断'+label(self.branch_suit(context)))
            elif k in self.recommended:notes.append(k+'曾建议'+label(self.recommended[k]))
        if not notes and self.last_recommendation:
            return '上次建议花色 · '+label(self.last_recommendation)
        return ' · '.join(notes)
