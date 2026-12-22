"""Only small structured results leave the live process. No screenshot files."""
import json
import adaptive,scouting
from rules import ROOT, RULES, PROTECT, SUIT, CHOICE

def save(path,data):
 temp=path.with_suffix('.tmp')
 temp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
 temp.replace(path)
def _card_label(value):
 if isinstance(value,str):
  return {'S':'♠','D':'♦','C':'♣','H':'♥'}.get(value[:1], '')+value[1:] if len(value)>1 and value[:1] in 'SDCH' else value
 if isinstance(value,(list,tuple)) and len(value)>=2:
  suit=value[0]
  if isinstance(suit,int) and suit in range(4):suit=SUIT[suit]
  return _card_label(str(suit)+str(value[1]))
 return '?'

def _points(row):
 if row.get('爆牌'):return ' · 已爆牌'
 base=row.get('点数')
 settled=row.get('停牌估分',row.get('估分'))
 if settled is None or base is None:return ''
 if row.get('上限') and base>row['上限']:return ' · 已爆牌'
 bonus=row.get('已计加分',0)
 return ' · '+(f'{base}+{bonus}={settled}' if bonus and base+bonus==settled else
             f'{base}→{settled}' if settled!=base else f'{base}分')

def deck_records(tracker):
 result=[]
 for i,a in enumerate(tracker.archive):
  snap=getattr(tracker,'snapshots',[None]*3)[i]
  cards=snap['cards'] if snap else a['deck'] or []
  if not cards:
   result.append({})
   continue
  current=a['deck'] is not None
  number=snap['number'] if snap else None
  trash=snap['trash'] if snap else 0
  source=('商店' if getattr(tracker,'mode','')=='shop' else '本轮') if current else '上次'
  if number:source+=f'·第{number}轮'
  groups=[[] for _ in range(4)]
  for j,(s,n,t,h) in enumerate(cards):
   mark=('弃' if j>=len(cards)-trash else '抽' if h else '') if current else ''
   groups[s].append(n+{'多彩':'彩','黄金':'金','王国':'王','回溯':'溯'}.get(t,t or '')+mark)
  result.append({'来源':source,'张数':len(cards),'牌面':'  '.join('♠♦♣♥'[s]+' '.join(g) for s,g in enumerate(groups) if g),
                 '查看时可抽':sum(not h for s,n,t,h in cards)-trash if current else None})
 return result

def _known_rows(c,tracker):
 shopping=getattr(tracker,'mode','')=='shop'
 facts={} if shopping else getattr(c,'turn_facts',{}) or {}
 own_deck=c.deck or c.build_deck or []
 def count(deck):return str(len(deck))+'张' if deck else '未记录'
 rows=[]
 own_hand=[_card_label(x) for x in facts.get('手牌',[])]
 if not own_hand and not shopping:
  own_hand=[_card_label([j,n]) for j,n,t,held in (c.deck or []) if held]
 own_bless=sorted(c.effective())
 own_hand_text=' '.join(own_hand) if own_hand else '未记录'
 own_hand_text+=_points(facts)
 own_bless_text='、'.join(own_bless) if own_bless else '未记录'
 rows.append(f'自己 | 手牌 {own_hand_text} | 牌库 {count(own_deck)} | 祝福 {own_bless_text}')
 current={row.get('位置'):row for row in (getattr(c,'table_rows',None) or getattr(c,'opponents',[]) or []) if isinstance(row,dict)}
 for i,seat in enumerate(('上家','左家','右家')):
  record=tracker.archive[i] if i<len(tracker.archive) else {'owned':set(),'deck':None}
  if getattr(tracker,'eliminated',(0,0,0))[i]>=2:
   rows.append(f'{seat} | 已淘汰')
   continue
  row={} if shopping else current.get(seat,{})
  hand=row.get('手牌快照') or row.get('可见部分') or []
  if not hand and not shopping and record.get('deck'):
   hand=[_card_label([j,n]) for j,n,t,held in record['deck'] if held]
  hand_text=' '.join(_card_label(x) for x in hand) if hand else '未记录'
  hand_text+=_points(row)
  deck=record.get('deck') or []
  blessings='、'.join(sorted(record.get('owned') or row.get('祝福') or [])) or '未记录'
  rows.append(f'{seat} | 手牌 {hand_text} | 牌库 {count(deck)} | 祝福 {blessings}')
 return rows

def _directions(c,tracker):
 actual=adaptive.current(c)
 plan=c.book.plan if c.in_shop and getattr(c,'market',None) else None
 if plan:
  own=plan.preview.label
  if plan.reason:own=plan.message
  elif plan.alternative:own+=' · 备选'+plan.alternative
  elif plan.targets:own+=' · 找'+'、'.join(plan.targets)
  if plan.critical:own=actual.label+' · '+c.end_label.split(' · ')[0]
 elif actual.route=='未定':own='方向未定 · 先看牌库和首购'
 elif not c.effective():
  own=('开局倾向'+actual.label+' · 等首购' if c.deck or c.build_deck else '仅见手牌 · 等牌库确认方向')
 else:own=actual.label+' · '+actual.note
 return [own]+[r.text for r in scouting.read_all(tracker)]

def load(path):
 try:return json.loads(path.read_text('utf8'))
 except (OSError,ValueError):return {}
class Session:
 def __init__(self,args):
  self.write_error=None
  self.enabled='--session' in args
  if self.enabled:
   key=args[args.index('--session')+1]
   assert key.isalnum()
   root=ROOT.parent/'work'
   self.config=root/('edit-'+key+'.json')
   self.status=root/('status-'+key+'.json')
  self.revision=None
  self.previous=None
 def sync(self,c):
  if not self.enabled:return
  d=load(self.config)
  if d.get('revision')==self.revision:return
  self.revision=d.get('revision')
  if d.get('epoch')!=c.epoch:return
  c.manual=set(d.get('on',[]))&RULES.keys()
  c.excluded=set(d.get('off',[]))&RULES.keys()
  c.choice=dict(c.suits.observed)
  c.choice.update({k:v for k,v in d.get('choice',{}).items() if k in CHOICE and v in list(SUIT)})
  c.ready=set(d.get('ready',[]))&PROTECT
 def publish(self,c,tracker):
  if not self.enabled:return
  data=dict(deckRecords=deck_records(tracker),known=_known_rows(c,tracker),directions=_directions(c,tracker),owned=sorted(c.owned),manual=sorted(c.manual),excluded=sorted(c.excluded),epoch=c.epoch,choice=dict(c.choice),recommended=dict(c.suits.recommended),last_suit=c.suits.last_recommendation,ready=sorted(c.ready),
            rivals=[dict(owned=sorted(a['owned']),deck=a['deck']) for a in tracker.archive],deck=c.deck)
  if data!=self.previous:
   try:save(self.status,data);self.previous=data;self.write_error=None
   except OSError as ex:self.write_error='四家记录写入失败 '+type(ex).__name__
