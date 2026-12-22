"""Compare feasible purchases on the same observed deck. No future shop odds."""
from functools import lru_cache
from math import comb
import rules

# The store already shows permanent cap increases. Round-start effects are separate.
PERMANENT={'歌利亚':5,'虚张声势':25,'容器扩张':4,'孤注一掷':6,'命结':3,
           '忌惮':-5,'变形':1,'食腐者':2,'新兵训练':-4,'玫瑰回应':3}
# Only evaluate effects that do not need guessing a replacement card or a future purchase.
IMMEDIATE=set('歌利亚 虚张声势 容器扩张 孤注一掷 命结 忌惮 数值膨胀 簇拥 双生子 换血 夺城 复生 暴君 联姻 传承 三位魔王 列王 7的解放 7的挽歌 兵源完备 消耗战 集群 壮大 同化 分支 积累 花车游行 绯色之形 黑色幽默'.split()) | rules.COLOR.keys()

def base_limit(own,observed=None):
    return observed if observed is not None else 21+sum(PERMANENT.get(n,0) for n in own)

def portrait(own,deck,limit=None,slots=None):
    """Support first. Ordinary slots cannot be sold. No guessed pack contents."""
    ranks=[n for _,n,t,h in deck or () if n!='?']
    have=set(ranks)&rules.FACES
    faces=sum(n in rules.FACES for n in ranks)
    size=len(ranks)
    # Check all three prefixes. In particular bluff loses 15 cap over three draws.
    cap=base_limit(own,limit)+2*(size//5)*('兵源完备' in own)
    step=3*('列王' in own)-5*('虚张声势' in own)+2*('忌惮' in own)
    ceiling=all(cap+step*i>=10*i for i in (1,2,3))
    filters='裁军' in own or ('入伍检查' in own and size>=12)
    prepared=bool(own & {'联姻','授勋','众王之礼'} or filters)
    capacity=(4-max(len(own-rules.EXTRA),slots or 0))
    short=1+int(not ceiling)+int(not prepared and faces*3<size*2)
    if not ranks:return '未读牌库，先看肖像和上限'
    if size!=len(deck):return '牌库未读全，先看肖像占比'
    if capacity<short and '三位魔王' not in own and not ceiling:return '槽位不足，先补独立战力'
    if have!=rules.FACES:return '缺'+''.join(sorted(rules.FACES-have))+'，先补肖像'
    if not ceiling:return '三抽撑不到30，先补列王或上限'
    if not prepared and faces*3<size*2:return '缺提纯或筛牌，先补联姻等辅助'
    # Count physical triples, not just the presence of three distinct ranks.
    triples=ranks.count('J')*ranks.count('Q')*ranks.count('K')
    if not filters and triples*20<comb(size,3):return '肖像太散，先提纯或补筛牌'
    if filters and faces*3<size:return '肖像太少，先提高占比'
    return ''

def estimate(deck,own,choice,limit=None):
    """Best expected settlement up to the horizon. Bust scores zero.
    Stop vs draw is decided BEFORE seeing the next card. No held flags, no peek.
    Skip ambiguous ordering, missing selections and non-uniform draws.
    """
    if not deck or len(deck)>18 or any(n=='?' or t in ('多彩','回溯') for _,n,t,h in deck):
        return None
    if (own & {'裁军','一即为三'} or '入伍检查' in own and len(deck)>=12
        or len(own & rules.PROTECT)>1 or own >= {'换血','夺城'}
        or any(choice.get(k) not in tuple(rules.SUIT) for k in own & {'分支','壮大'})):
        return None
    key=tuple(sorted((i,n,t or '') for i,n,t,h in deck))
    return _solve(key,frozenset(own),tuple(sorted(choice.items())),base_limit(own,limit))

@lru_cache(maxsize=512)
def _solve(deck,own,chosen,limit):
    choice=dict(chosen)
    size=len(deck)
    fresh=[(*row,False) for row in deck]
    opening=rules.opening(own,fresh,choice)
    if '兵源完备' in own:limit+=2*(size//5)
    if '分支' in own:limit+=sum(rules.SUIT[i]==choice['分支'] for i,_,_ in deck)//2
    # Bound cold work on large decks. Every branch at a given depth is included.
    horizon=min(size,4 if size<=11 else 3)
    cards=tuple((n,rules.SUIT[i]) for i,n,t in deck)
    values=tuple(rules.face(n)+10*('歌利亚' in own and n.isdigit())
                 -int('换血' in own and n.isdigit() and int(n)>=5) for n,s in cards)
    caps=tuple(3*(tag=='王国')-5*('虚张声势' in own)
               +4*('夺城' in own and n in ('8','9','10')) for i,n,tag in deck)
    guard=own & rules.PROTECT
    ordered=bool(own & {'积累','传承'})
    memo={}
    def walk(mask,hand,points,cap,aces,used):
        count=len(hand)
        key=(mask,points,cap,aces,used,tuple(hand) if ordered else ())
        if key in memo:return memo[key]
        score=0
        if count:
            bonus=opening+rules.earned(own,hand)
            score=rules.settle(own,points,hand,bonus,size-count)[0]
        if count<horizon:
            hand_aces=sum(n=='A' for n,s in hand)
            total=0
            for j,(n,s) in enumerate(cards):
                if mask & (1<<j):continue
                lim=cap+caps[j]+rules.limit_delta(own,hand,n,s,choice)
                # Remove previous 11-point upgrades before recomputing soft aces.
                low=points-10*aces+values[j]
                count_a=hand_aces+int(n=='A')
                high=min(count_a,max(0,(lim-low)//10))
                raw=low+10*high
                if raw>lim:
                    if used or not guard:continue
                    raw,lim=rules.rescue(raw,lim,guard)
                    if raw>lim:continue
                    spent=True
                    high=0
                else:spent=used
                total+=walk(mask|(1<<j),hand+[(n,s)],raw,lim,high,spent)
            score=max(score,total/(size-count))
        memo[key]=score
        return score
    return walk(0,[],0,limit,0,False)
