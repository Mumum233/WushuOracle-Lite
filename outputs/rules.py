"""Local rules shared by live recommendations, the shop and the rule inspector."""
from collections import Counter
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
EXTRA={'裁军','命结','消费主义','孤注一掷'}
PROTECT={'命结','复生','暴君','7的挽歌'}
CHOICE={'汇聚','壮大','分支','变形'}
SUIT='SDCH'
FACES={'J','Q','K'}
COLOR=dict(zip(['昭示哀悼','昭示规则','昭示奔放','昭示赤诚'],SUIT))
DYNAMIC={'虚张声势','歌利亚','夺城','换血','忌惮','双生子','列王','裁军','绯色之形','黑色幽默','壮大'}
# Heuristic shop priorities, independent of actual shop prices.
DATA="""众魂|多抽|3|成长|四张起结算赋术，回牌库看实际结果
忌惮|多抽|4|抽牌|每抽全桌上限加2，初始减5已反映
簇拥|多抽|4|结算|基础加2，每五张再加2分和2金
一即为三|多抽|3|成长|每抽加入临时3，旧牌库需重新读取
双生子|多抽|4|抽牌|同点加分，不同点提高上限
末位之金|多抽|2|结算|满十五张再加10分
换血|多抽|4|抽牌|小数字赚金，五以上数字减1点
食腐者|上限|6|成长|进店加上限并添10，按新画面更新
歌利亚|上限|6|抽牌|仅数字牌加10，肖像和A不加
不义之财|经济|5|经济|轮初加9，每抽扣2，少抽更划算
玫瑰回应|上限|3|成长|上限加3，最大数字会送给对手
虚张声势|上限|6|抽牌|起始加25，每抽上限减5
夺城|上限|5|抽牌|抽到8至10的数字牌，上限加4
复生|上限|6|保护|超限后回血、上限加2并获3金
联姻|肖像|4|结算|两张肖像加3分和3金，否则改牌
授勋|肖像|4|轮初|全肖像按牌库加分，购入会删两张
众王之礼|肖像|5|经济|每张肖像赚2金，还会补两张肖像
暴君|肖像|3|保护|超出至少9点时上限加10
传承|肖像|4|抽牌|连抽肖像加3分，可能赋予黄金
三位魔王|肖像|4|结算|恰好J、Q、K变66点并回2血
列王|肖像|5|抽牌|全肖像时上限加3并获1金，限三次
7的执着|纯7|6|成长|进店改7，结算有7可赋回溯
7的赠物|纯7|4|经济|持7赚2金，两张起给7赋黄金
7的引力|纯7|5|成长|进店让数字向7靠拢，重读牌库
7的解放|纯7|6|结算|恰好21变42并加3金，再计额外分
7的挽歌|纯7|5|保护|不超过24的爆牌复位到21
7的膨胀|纯7|4|成长|纯7补两张，否则会删非7牌
扩军|扩军|4|成长|新牌复制，购入时获得回溯A
新兵训练|扩军|3|成长|起始减4，每获牌有一半机会加1
入伍检查|扩军|5|选择|牌库达到12时三选一，暂停随机估算
精英化|扩军|4|成长|牌库达到12时可换入三张A
兵源完备|扩军|5|轮初|每五张上限加2，以画面上限为准
消耗战|扩军|5|结算|未抽牌每三张加1分，需要牌库
变形|同花|5|成长|进店统一一张花色并加上限
汇聚|同花|0|成长|仅获得指定花色的新牌时上限和金块各加1
集群|同花|5|结算|全同花加6分和4金
壮大|同花|4|抽牌|指定花色加1上限和1金
同化|同花|4|轮初|整副同花加8分，需要牌库
分支|同花|4|轮初|指定花色每两张加1分和1上限
积累|同花|3|抽牌|连续同花加1分和1金
花车游行|花色|5|结算|每种花色加1分，进店可赋多彩
绯色之形|花色|4|抽牌|红桃或方片加1上限
黑色幽默|花色|4|抽牌|黑桃或梅花加1上限
昭示赤诚|花色|3|抽牌|红桃加1分，三张起可能赋多彩
昭示哀悼|花色|3|抽牌|黑桃加1分，三张起会改变数字
昭示规则|花色|3|抽牌|方片加1分，三张后结算加上限
昭示奔放|花色|3|抽牌|梅花加1分，三张起可获得多彩A
容器扩张|通用|5|常驻|上限加4，使用屏幕数值
数值膨胀|通用|5|常驻|额外加3分，不占用上限
金块增殖|经济|6|经济|每次结算增加3金，优先早买
永续支票|经济|3|成长|进店赋黄金，抽到才产生收益
裁军|通用|4|抽牌|第四张进入时移除最早一张
命结|通用|7|保护|将超出上限的部分作为新点数
消费主义|经济|6|成长|每次购买一半机会加1分，读实际加分
孤注一掷|通用|8|常驻|上限和额外分各加6，后续收入归零"""
RULES={}
for line in DATA.splitlines():
 name,fam,weight,stage,note=line.split('|')
 RULES[name]=(fam,int(weight),stage,note)

def face(n):
 return 10 if n in FACES else 1 if n=='A' else int(n)
def opening(own,deck,choice):
 # Use only as a lower bound for the observed extra-points badge.
 if not deck:return 0
 suits=Counter(SUIT[i] for i,n,tag,h in deck)
 return (len(deck)*('授勋' in own and all(n in FACES for i,n,t,h in deck))
         +8*('同化' in own and len(suits)==1)
         +(suits[choice.get('分支')]//2 if '分支' in own else 0))

def earned(own,cards):
 ranks=[n for n,s in cards]
 ss=[s for n,s in cards]
 points=3*('数值膨胀' in own)+6*('孤注一掷' in own)+2*('簇拥' in own)
 if '传承' in own:points+=3*sum(a in FACES and b in FACES for a,b in zip(ranks,ranks[1:]))
 if '积累' in own:points+=sum(a==b!='?' for a,b in zip(ss,ss[1:]))
 if '双生子' in own:
  nums=[face(n) for n in ranks if n!='?']
  points+=len(nums)-len(set(nums))
 return points+sum(ss.count(s) for k,s in COLOR.items() if k in own)

def settle(own,raw,cards,bonus,unseen=None):
 ranks=[n for n,s in cards]
 suits={s for _,s in cards if s!='?'}
 count=len(cards)
 faces=sum(n in FACES for n in ranks)
 gold=3*('金块增殖' in own)
 heal=0
 if '簇拥' in own:
  bonus+=2*(count//5);gold+=2*(count//5)
 if '末位之金' in own and count==15:bonus+=10
 if '联姻' in own and faces>=2:bonus+=3;gold+=3
 if '众王之礼' in own:gold+=2*faces
 if '三位魔王' in own and count==3 and set(ranks)==FACES:raw=66;heal=2
 if '7的解放' in own and raw==21:raw=42;gold+=3
 if '7的赠物' in own and '7' in ranks:gold+=2
 if '消耗战' in own and unseen is not None:bonus+=max(0,unseen)//3
 if '集群' in own and len(suits)==1 and all(s!='?' for n,s in cards):bonus+=6;gold+=4
 if '花车游行' in own and count:bonus+=max(1,len(suits))
 return raw+bonus,0 if '孤注一掷' in own else gold,heal

def limit_delta(own,cards,n,s,choice):
 change=2*('忌惮' in own)
 if '双生子' in own and not any(r=='?' or face(r)==face(n) for r,_ in cards):change+=1
 if '列王' in own and n in FACES and len(cards)<3 and all(r in FACES for r,_ in cards):change+=3
 if '壮大' in own and s==choice.get('壮大'):change+=1
 if '绯色之形' in own and s in ('H','D'):change+=1
 if '黑色幽默' in own and s in ('S','C'):change+=1
 return change

def economy(own,cards,n,s,choice):
 if '孤注一掷' in own:return 0
 gold=-2*('不义之财' in own)
 if '换血' in own and n.isdigit() and int(n)<5:gold+=1
 if '列王' in own and n in FACES and len(cards)<3 and all(r in FACES for r,_ in cards):gold+=1
 if '积累' in own and cards and cards[-1][1]==s!='?':gold+=1
 if '壮大' in own and s==choice.get('壮大'):gold+=1
 return gold

def rescue(points,limit,ready):
 if points<=limit:return points,limit
 # Multiple simultaneous triggers have no verified priority.
 if len(ready)!=1:return points,limit
 if '命结' in ready:return points-limit,limit
 if '复生' in ready:return points,limit+2
 if '暴君' in ready and points-limit>=9:return points,limit+10
 if '7的挽歌' in ready and points<=24:return 21,max(21,limit)
 return points,limit

def shop_rank(n,owned,deck,choice):
 if n=='汇聚':return 0,'只在获得新牌时触发，补牌机会少'
 fam,weight,stage,note=RULES[n]
 reason=note.split('，')[0]
 if fam not in ('通用','经济') and any(RULES.get(x,[''])[0]==fam for x in owned):
  weight+=2;reason='强化'+fam+'流'
 ranks=[c[1] for c in deck or []]
 if n=='金块增殖':
  weight=8 if len(owned-EXTRA)<2 else 4;reason='每轮结算多3金'
 if n=='孤注一掷':
  weight=12 if len(owned-EXTRA)>=4 else 1;reason='上限和额外分各加6，断收入'
 if '孤注一掷' in owned and fam=='经济':weight=-1;reason='已无法获得金块'
 if n in ('虚张声势','歌利亚') and {'歌利亚','虚张声势'}&owned:
  weight+=3;reason='适合两三张冲高分'
 if n=='夺城' and '歌利亚' in owned:weight+=2
 if n=='命结' and '复生' in owned:reason='触发顺序待核对'
 if n=='裁军' and owned & {'众魂','簇拥','末位之金','消耗战'}:weight=-3;reason='与多抽冲突'
 if n=='7的膨胀' and not any(k.startswith('7的') for k in owned):
  weight=1;reason='可能删除非7牌'
 if n in ('新兵训练','精英化','入伍检查') and ranks and len(ranks)<12:
  weight-=2;reason='牌库不足12张' if n!='新兵训练' else '先准备补牌'
 if ranks:
  if fam=='肖像' and sum(x in FACES for x in ranks)>=len(ranks)/2:weight+=2
  if fam=='纯7' and ranks.count('7')>=3:weight+=2
  if fam=='扩军' and len(ranks)>=12:weight+=2
  if fam=='同花' and Counter(x[0] for x in deck).most_common(1)[0][1]>=len(deck)*.6:weight+=2
  if n=='三位魔王' and not FACES<=set(ranks):weight-=4;reason='还缺J、Q或K'
  if n=='夺城' and not any(x in ('8','9','10') for x in ranks):weight-=4
  if n=='授勋' and sum(x not in FACES for x in ranks)>2:weight-=3
  if n in COLOR and any(SUIT[i]==COLOR[n] for i,*_ in deck):weight+=1
 if n=='虚张声势' and '末位之金' in owned:weight=-3
 if n=='消费主义' and '孤注一掷' in owned:weight=0
 return weight,reason

def profile_icons(im):
 from recognition import glyph
 import numpy as np
 # Cards scroll vertically. Bound each symbol using empty scan lines.
 a=im[267:548,447:489,1]
 rows=np.flatnonzero((a>178).sum(axis=1)>0)
 names=set()
 for block in np.split(rows,np.where(np.diff(rows)>12)[0]+1):
  if not len(block) or not 15<=block[-1]-block[0]<=46:continue
  if block[0]==0 or block[-1]==len(a)-1:continue
  name=glyph(a[block[0]:block[-1]+1])
  if name in RULES:names.add(name)
 return names
