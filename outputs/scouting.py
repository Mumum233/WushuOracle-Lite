"""One independent read per seat. Inferences never become observed blessings."""
from collections import Counter
from dataclasses import dataclass
import builds, rules

SEATS=('上家','左家','右家')

@dataclass(frozen=True)
class Read:
    label:str
    basis:str
    strong:bool=False
    style:str=''
    pressure:bool=False

    @property
    def text(self):
        return self.label+(' · '+self.basis if self.basis else '')

def infer(tags,deck=None,old=False):
    tags=set(tags)
    deck=[c for c in deck or () if c[1]!='?']
    ranks=[x[1] for x in deck]
    count=len(ranks)
    votes={}
    # Only explicit concentration supports a color guess. The enemy's chosen suit
    # is never visible and should not be copied from our build or a tied majority.
    colors=Counter(i for i,n,t,h in deck if t!='多彩')
    face=sum(n in rules.FACES for n in ranks)
    seven=ranks.count('7')
    low=sum(n in ('A','2','3') for n in ranks)
    color=''
    if colors:
        i,n=colors.most_common(1)[0]
        if n>=3 and n*2>=count and list(colors.values()).count(n)==1:
            color=builds.SUITS[i]
    wild=count-sum(colors.values())
    facts={'同花': (color+str(n)+(f'+{wild}彩' if wild else '')+'/'+str(count)) if color else '',
           '肖像':f'肖像{face}/{count}' if face>=3 and face*2>=count else '',
           '纯7':f'{seven}张7' if seven>=3 else '',
           '多抽':f'{low}张低点' if low>=4 and low*2>=count else '',
           '手牌数量':f'{low}张低点' if low>=4 and low*2>=count else '',
           '扩军':f'牌库{count}张' if count>=12 else ''}
    keys={'同花':builds.FLUSH | rules.COLOR.keys(),
          '纯7':builds.SEVEN if tags & (builds.SEVEN-{'7的挽歌','7的赠物'}) else set(),
          '肖像':builds.PORTRAIT,'快速冲分':builds.BURST,
          '扩军':builds.ARMY,'多抽':builds.DRAW,
          '手牌数量':builds.SIZE | (builds.DRAW if tags & builds.SIZE else set()),
          '爆牌':({'暴君','复生','命结'} | builds.BURST) if tags & {'暴君','复生','命结'} and tags & builds.BURST else set()}
    groups={k:tags & pool for k,pool in keys.items()}
    # Blessings decide the family. Deck composition breaks ties and supports
    # feasibility, but no number of coincidental cards establishes a route.
    for k,v in groups.items():
        votes[k]=(5*len(v)+int(bool(facts.get(k) and not old))
                  +2*int(bool(v & {'三位魔王','7的解放','分支','变形','兵源完备'}))) if v else 0
    if not max(votes.values()):
        if {'容器扩张','数值膨胀'}<=tags:
            return Read('倾向通用加分','容器扩张、数值膨胀',True,'通用')
        income=tags & {'金块增殖','永续支票','不义之财'}
        if len(income)>=2 and '孤注一掷' not in tags:
            return Read('倾向经济','、'.join(sorted(income)[:2]),True,'经济')
        hint=next((facts[k] for k in ('纯7','肖像','同花','多抽','扩军') if facts[k]),'')
        if hint:return Read('未定',('上次' if old else '')+hint+'，缺关键祝福')
        return Read('未定','仅见通用或辅助祝福' if tags else '祝福未记录')
    top,second=sorted(votes,key=votes.get,reverse=True)[:2]
    fixed={rules.COLOR[n] for n in groups[top] if n in rules.COLOR}
    if top=='同花' and fixed:
        color=builds.SUITS[rules.SUIT.index(next(iter(fixed)))] if len(fixed)==1 else ''
    label=(color if top=='同花' and (fixed or not old) else '')+top
    clues=groups[top]
    strong=len(clues)>=2
    if groups[second] and votes[second]>=votes[top]-1 and not groups[second]<=clues:
        label+='或'+second
        strong=False
    detail='、'.join(sorted(clues)[:2])
    if '或' in label:detail=sorted(clues)[0]+'、'+sorted(groups[second])[0]
    if top=='纯7' and '7的解放' in tags:detail='7的解放 · 21翻倍'
    if top=='肖像' and '三位魔王' in tags:
        detail='列王+魔王 · 防JQK' if '列王' in tags else '三位魔王 · 配套待定'
    # A possible route alone is not a reason to change our economy.
    pressure=strong and bool(
        {'7的解放','7的挽歌'}<=tags or ('7的解放' in tags and seven>=3 and not old)
        or ({'三位魔王','列王'}<=tags and tags & {'联姻','授勋','众王之礼','裁军','入伍检查'})
        or {'分支','集群'}<=tags
        or {'虚张声势','歌利亚'}<=tags)
    # Require a complete payoff engine, independent of stale deck snapshots.
    formed=strong and (
        (top=='纯7' and {'7的执着','7的引力','7的挽歌','7的解放'}<=tags)
        or (top=='同花' and len(fixed)<=1 and {'分支','壮大','变形','集群'}<=tags)
        or (top=='肖像' and {'列王','三位魔王'}<=tags and len(clues)>=4))
    if formed:
        return Read(label+'已成型',detail,True,top,pressure)
    if label=='扩军':
        return Read(('倾向' if strong else '可能是')+'牌堆数量流派','',strong,top,pressure)
    label=label.replace('扩军','牌堆数量流派')
    return Read(('倾向' if strong else '可能')+label,detail,strong,top,pressure)

def read_all(tracker):
    reads=[]
    for i in range(3):
        if getattr(tracker,'eliminated',(0,0,0))[i]>=2:
            reads.append(Read('已淘汰',''))
            continue
        rec=tracker.archive[i]
        last=getattr(tracker,'previous_decks',(None,)*3)[i]
        reads.append(infer(rec['owned'],rec['deck'] or last,bool(last and not rec['deck'])))
    return tuple(reads)

def summary(reads):
    data=[s[0]+r.label for s,r in zip(SEATS,reads) if r.label!='已淘汰']
    return '  '.join(data) or '暂无在场对手'
