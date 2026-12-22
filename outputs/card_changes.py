"""Visible shop choices. A sample of seven cards is never a draw pile."""
from collections import Counter
import cv2 as cv
import numpy as np
import builds, rules, chinese_ocr as ocr
from handrules import D
with np.load(rules.ROOT/'shop19.npz') as _cards:
    def _shape(a):
        m=(a<146).astype('uint8')
        x,y,w,h=cv.boundingRect(m)
        if min(w,h)<10:return None
        return cv.resize(m[y:y+h,x:x+w].astype('float32'),(22,26),interpolation=cv.INTER_AREA)
    SUIT_SYMBOLS={k:_shape(_cards[k]) for k in rules.SUIT}

ENCHANTS={'回溯','黄金','王国','多彩'}
with np.load(rules.ROOT/'enchant_selection.npz') as bank:
    T=dict(bank)


def _modal_card(im):
    g=im[:,:,1]
    title,confidence=ocr.checked(g[360:420,150:520])
    clean=''.join(title.split()).replace('·','')
    if confidence<.8 and '附术卡牌' in clean:
        title,confidence=ocr.checked(g[367:430,188:386])
        clean=''.join(title.split()).replace('·','')
    if confidence<.72 or '附术卡牌' not in clean or '回' not in clean:
        return None
    # Rings on a grey card split a white-only mask. Locate the outer edge
    # against the black panel instead, then separate foreground ink by color.
    mask=(g[260:535,430:850]>75).astype('uint8')
    candidates=[]
    for x,y,w,h,area in cv.connectedComponentsWithStats(mask)[2][1:].tolist():
        if 115<=w<=134 and 162<=h<=180 and area>9000:
            candidates.append((x+430,y+260,w,h))
    if len(candidates)!=1:return ('?','?')
    x,y,w,h=candidates[0]
    return special_face(im[y:y+h,x:x+w])[0]


def special_face(crop):
    from shopguide import norm,symbols
    card=cv.resize(crop,(123,171),interpolation=cv.INTER_AREA).astype('int16')
    b,g,r=cv.split(card)
    gold=((r-b>95)&(g-b>50)&(r>155)).mean()>.32
    # Dark print, or magenta print. Ignore the grey time rings, the crown,
    # the reflective gold texture and the microprint alongside the rank.
    red=(r-g>75)&(r-b>48)
    black=np.maximum.reduce([b,g,r])<77
    ink=red if red[4:55,2:51].sum()>150 else black
    gray=np.where(ink,0,255).astype('uint8')
    rank=norm(gray[4:56,1:52])
    suit=norm(gray[62:112,1:49])
    n=s='?'
    if rank is not None:
        err,key=min((np.abs(t-rank).mean(),k[1]) for k,t in D.items() if k.startswith('r'))
        if err<.18:n='10' if key=='T' else key
    if suit is not None:
        err,key=min((np.abs(t-suit).mean(),k) for k,t in symbols.items() if (k in 'HD')==(ink is red))
        if err<.20:s=key
    # Reuse the deck-reader palette. Require both the grey field and
    # the darker neutral curves for rewind, never just a dimmed white face.
    blue,green,red_level=np.median(card[5:65,55:101],axis=(0,1))
    tag=''
    if gold:tag='黄金'
    elif blue>red_level+70:tag='王国'
    elif blue>green+17 and blue>red_level+8:tag='多彩'
    elif 180<green<225:
        neutral=(np.abs(b-r)<15)&(np.abs(g-r)<15)
        if (neutral&(g>83)&(g<135)).mean()>.035 and (neutral&(g>180)&(g<225)).mean()>.35:
            tag='回溯'
    return (n,s),tag

def rewind_modal(im):
    result=_modal_card(im)
    if result is None:return
    rank,suit=result
    label=('♠♦♣♥'[rules.SUIT.index(suit)] if suit in rules.SUIT else '?')+rank if rank!='?' else '未识别牌'
    return ['回溯选择界面 · '+label,'当前可选牌 '+label,'丢弃可移出这张牌，确认选择或超时则保留']

def options(im):
    cyan=im[140:375,5:55]
    rows=np.flatnonzero(((cyan[:,:,0]>140)&(cyan[:,:,1]>110)&(cyan[:,:,2]<100)).mean(1)>.65)
    if not 36<=len(rows)<=56 or rows[-1]-rows[0]>56:
        return (),None
    mid=140+int(np.median(rows))
    selected=round((mid-198)/47.5)
    if selected not in range(4) or abs(mid-198-47.5*selected)>7:
        return (),None
    g=im[:,:,1]
    result=[]
    for i in range(4):
        # The active row is taller. Centers of its neighbors move 12 pixels.
        offset=i-selected
        y=round(mid+offset*47.5+12*np.sign(offset))
        name=ocr.effect(g,y,i==selected)
        if name=='?':
            a=g[y-22:y+22,55:265]
            ranked=sorted(((max(cv.minMaxLoc(cv.matchTemplate(a,t,5))[1] for t in (v,255-v)),k)
                           for k,v in T.items() if a.shape[0]>=v.shape[0]),reverse=True)
            if ranked and ranked[0][0]>.82 and (len(ranked)==1 or ranked[0][0]-ranked[1][0]>.055):
                name=ranked[0][1]
        result.append(name)
    return tuple(result),selected


def quantities(gray,cards):
    # The quantity bar orders suits differently from the deck reader.
    total=ocr.number(gray[629:668,600:651])
    nums=[]
    for x,center in zip((1088,1124,1159,1195),(1087,1122,1157,1192)):
        # Counts are right-aligned. The tens digit used to fall outside
        # the crop. Validate a faint zero by its enclosed white outline.
        crop=gray[566:587,x-15:x+4]
        digit=ocr.number(crop)
        if digit=='?':
            # A two-digit count shifts earlier zeros left by several pixels.
            mask=(gray[566:587,x-21:x+4]>135).astype('uint8')
            a,b,w,h=cv.boundingRect(mask)
            if 8<=w<=11 and 10<=h<=14:
                holes=cv.connectedComponentsWithStats(1-mask)[2][1:]
                if any(u>a and v>b and z>=4 and t>=7 and size>=24 for u,v,z,t,size in holes):
                    digit='0'
        if digit=='?':
            digit=ocr.number(gray[566:589,center-8:center+9])
        nums.append(digit)
    if '?' in nums or total=='?' or sum(map(int,nums))!=int(total):
        return {}
    counts=dict(zip('SHCD',map(int,nums)))
    present=Counter(s for n,s in cards)
    if any(counts[s]<present[s] for s in counts):
        return {}
    return counts


def advise(context,im,cards,text,route,main,choice,tags=()):
    names,selected=options(im)
    context.effect_options=names
    if selected is None:return
    counts=quantities(im[:,:,1],cards)
    # Suit counts may guide the rest of this shop, never draw odds.
    if counts:
        context.suit_totals=counts
        context.morph_steps=0
    if counts:
        # A verified current tally supersedes an older majority for this screen.
        # Explicit suit selections and fixed-color blessings take precedence.
        most=max(counts,key=counts.get)
        if (not choice and not context.effective() & rules.COLOR.keys()
                and list(counts.values()).count(counts[most])==1 and counts[most]*5>=2*sum(counts.values())):
            if route=='未定':route='同花'
            if route=='同花':main=builds.SUITS[rules.SUIT.index(most)]
    current=names[selected]
    context.change_summary=''
    if main and route=='同花' and counts:
        code=rules.SUIT[builds.SUITS.index(main)]
        context.change_summary=f'{main}{counts[code]}/{sum(counts.values())}张'
    if any('?' in pair for pair in cards):
        return [current+' · 牌面未读全',text,'等待牌面稳定']
    flush=main if route=='同花' else ''
    actions=[]
    for i,effect in enumerate(names):
        if effect=='?':continue
        # Compare all effects. A highlighted row is not a committed choice.
        if route=='爆牌' and effect=='多彩':continue
        for j,(n,s) in enumerate(cards):
            if tags and tags[j] and effect in ENCHANTS:continue
            face=rules.face(n)
            suit=builds.SUITS[rules.SUIT.index(s)]
            label='♠♦♣♥'[rules.SUIT.index(s)]+n
            off=bool(flush and suit!=flush)
            if effect=='回溯':
                value=face+8*off
                reason='可弃异色大牌，保留同花机会' if off else '抽到大牌时可选择弃掉'
            elif effect=='多彩':
                if not off:continue
                value=22-face
                reason='异色牌也能配合同花'
            elif effect=='王国':
                value=12-face
                reason='抽到时本轮上限加3'
            elif effect=='黄金':
                if '孤注一掷' in context.effective():continue
                value=7-face
                reason='抽到时获得5金'
            elif effect=='删除':
                if not off or len(context.evidence() or [])<=10:continue
                value=face+9
                reason='移除异色牌，保留主花色'
            elif effect.startswith('变为'):
                target=effect[2:].removesuffix('点')
                if target in builds.SUITS:
                    if not off or target!=flush:continue
                    value=30+face
                    reason='把异色改为主花色，点数不变'
                elif target!=n and target=='7' and route=='纯7':
                    value=30+face
                    reason='优先改掉非7牌'
                elif target!=n and target in rules.FACES and route=='肖像':
                    if n in rules.FACES:continue
                    value=28-face
                    reason='增加肖像牌'
                elif target.isdigit() or target=='A':
                    if route in ('肖像','纯7','快速冲分','爆牌'):continue
                    if rules.face(target)>=face:continue
                    value=face-rules.face(target)+6*(target=='A')
                    reason='降低点数，保留花色'
                else:continue
            else:continue
            actions.append((value,i==selected,-i,label,reason))
    if not actions:
        if current=='?':return
        if current=='多彩' and flush:return ['跳过多彩',text,'候选中没有需要改色的牌']
        if route=='爆牌' and current=='多彩':return ['放弃多彩',text,'多彩只改花色，不能提高爆牌收益']
        return [current+' · 可放弃',text,'未看到匹配当前构筑的变化']
    _,same,neg,label,why=max(actions)
    i=-neg
    title=('' if same else f'选第{i+1}项 ')+names[i]+'给'+label
    if names[i]=='删除':title=('' if same else f'选第{i+1}项 ')+'删除'+label
    if names[i].startswith('变为'):title=('' if same else f'选第{i+1}项 ')+label+names[i]
    note=why if same or current=='?' else '当前'+current+' · '+why
    if current=='多彩' and flush and counts and counts[code]==sum(counts.values()):
        note='已全'+flush+'，多彩无收益 · '+why
    return [title,text,note]
