"""Match the local nameplates to the open opponent page. No identity data is published."""
import re
import cv2 as cv
import numpy as np
import chinese_ocr as ocr
import rules

# Normalized 1280x720 frame after the same alignment used for ranks and points.
NAMEPLATES = ((743,50,856,70), (80,415,186,435), (1118,415,1226,435))
SUFFIX = re.compile(r'#([0-9]{4})(?![0-9])')


def table_strips(im):
    return tuple(im[y:b,x:r,1].copy() for x,y,r,b in NAMEPLATES)


def read_id(strip,profile=False):
    """Keep leading zeroes. Ignore the badges immediately after the profile name."""
    if strip.size==0 or np.count_nonzero(strip>180)<24:
        return None
    if profile:
        xs=np.flatnonzero((strip>190).any(axis=0))
        if xs.size:
            gap=np.flatnonzero(np.diff(xs)>8)
            if gap.size and xs[gap[0]]>30:
                strip=strip[:,:xs[gap[0]]+7]
    for image in (strip,255-strip):
        text,confidence=ocr.checked(image)
        hits=SUFFIX.findall(''.join(text.split()))
        if len(hits)==1 and confidence>=.90:
            return hits[0]
    return None


def portrait_scores(faces,im):
    patch=im[186:231,112:157]
    crops=[cv.resize(patch,(n,n),interpolation=cv.INTER_AREA) for n in (25,27,28,29,30)]
    return [max(cv.minMaxLoc(cv.matchTemplate(f,t,cv.TM_CCOEFF_NORMED))[1] for t in crops)
            for f in faces]


def identify(player,ids,scores,eliminated):
    """ID chooses the seat. Similar artwork is allowed, contradictory artwork is not."""
    if len(scores)!=3 or len(ids)!=3:
        return None
    best,second,_=sorted(range(3),key=scores.__getitem__,reverse=True)
    if player is not None:
        hits=[i for i,code in enumerate(ids) if code==player]
        if len(hits)>1:
            return None
        if hits:
            i=hits[0]
            if eliminated[i]>=2 or scores[i]<.62 or scores[best]-scores[i]>.105:
                return None
            return i
        if ids[best] is not None:
            return None
    # A missing or unreadable number must never break a same-avatar tie.
    if eliminated[best]>=2 or scores[best]<.71 or scores[best]-scores[second]<.105:
        return None
    return best


def blocks(mask,gap):
    rows=np.flatnonzero(mask)
    for block in np.split(rows,np.where(np.diff(rows)>gap)[0]+1):
        if block.size:
            yield int(block[0]),int(block[-1])


def blessings(im):
    """Locate bright headings independently of icon shapes and grey description rows."""
    from recognition import glyph
    g=im[:,:,1]
    names=set()
    headings=[]
    # Title text is white, body text is grey. Rows move when the list scrolls.
    start=259
    for first,last in blocks((g[start:556,502:632]>190).sum(axis=1)>=2,3):
        if not 10<=last-first<=19:
            continue
        y=start+first
        end=start+last
        name=ocr.title(g[y-6:end+7,500:630],rules.RULES)
        if name!='?':
            headings.append((y+end)//2)
            names.add(name)
    # A recognized title wins over the corresponding icon. Other rows still
    # have a local fallback if text is clipped or the OCR model is unavailable.
    a=g[267:548,447:489]
    # A scrolled list can cut off the top title and most of its icon.
    # Accept only an exact, unique rule text in that clipped first row.
    if (a[:4]>178).sum()>4:
        text,conf=ocr.checked(g[269:294,500:655])
        if conf>=.94 and ''.join(text.split()).rstrip('。.')=='结算时,巫术金块+3':
            names.add('金块增殖')
    for first,last in blocks((a>178).any(axis=1),12):
        if not 15<=last-first<=46 or first==0 or last==len(a)-1:
            continue
        center=267+(first+last)//2
        if any(-6<=center-y<=46 for y in headings):
            continue
        name=glyph(a[first:last+1])
        if name in rules.RULES:
            names.add(name)
    return names
