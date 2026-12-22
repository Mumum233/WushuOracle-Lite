"""Local structured replay. No images, nameplates, raw OCR, network data or exception messages."""
from datetime import datetime
from pathlib import Path
import json
import os
import re
import stat
import time
import traceback

ROOT = Path(__file__).resolve().parents[1] / '对局日志'
OFF = '关闭记录.flag'
SESSION = re.compile(r'[0-9]{8}-[0-9]{6}-[0-9a-f]{8}')
PART = re.compile(r'识别-[0-2]\.jsonl|采集-[01]\.jsonl')
VERSION = '20261221.1'
CHUNK = 2 * 1024 * 1024
LIMIT = 72 * 1024 * 1024


def safe(path):
    meta = path.lstat()
    return not (getattr(meta, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or path.is_symlink())


def sessions(root=ROOT):
    if not root.is_dir() or not safe(root):
        return []
    return sorted((p for p in root.iterdir() if SESSION.fullmatch(p.name) and safe(p) and p.is_dir()),reverse=True)


def parts(path):
    if not safe(path):
        return []
    return [p for p in path.iterdir() if PART.fullmatch(p.name) and safe(p) and p.is_file()]


def cleanup(root, current):
    # Only our own filenames. A user's exports, notes and links are never removed.
    total = 7 * 1024 * 1024
    kept = 1
    for folder in sessions(root):
        if folder == current:
            continue
        files = parts(folder)
        size = sum(p.stat().st_size for p in files)
        if kept < 15 and total+size <= LIMIT:
            total += size
            kept += 1
            continue
        for path in files:
            path.unlink()
        try:
            folder.rmdir()
        except OSError:
            pass


def position(image):
    # Accept only the game's numeric header. Unknown is safer than reusing
    # a previous turn during an animation.
    import chinese_ocr
    title, confidence = chinese_ocr.checked(image)
    m = re.fullmatch(r'([1-9][0-9]?)轮(?:第([1-9][0-9]?)回合)?',''.join(title.split()))
    if confidence >= .91 and m:
        return int(m[1]), int(m[2]) if m[2] else None
    return None, None


def stack(exc):
    # Stack locations only, never filenames outside the application, paths,
    # locals, source text, exception text or the service response.
    root = Path(__file__).parent
    return {'异常类型':type(exc).__name__,
            '位置':[f'{Path(s.filename).name} 第{s.lineno}行 {s.name}' for s in
                 traceback.extract_tb(exc.__traceback__)[-10:] if Path(s.filename).parent == root]}


def plain(v):
    if isinstance(v,(tuple,set,frozenset)):
        return sorted(v) if isinstance(v,(set,frozenset)) else list(v)
    if type(v).__module__=='numpy' and getattr(v,'ndim',1)==0:
        return v.item()
    raise TypeError('unsupported event data')


def compact(data):
    return json.dumps(data,ensure_ascii=False,default=plain,separators=(',',':'),allow_nan=False)


class Review:
    def __init__(self,folder,mode):
        self.folder=folder
        self.index=0
        self.size=0
        self.frame=0
        self.last=None
        self.skipped=0
        self.worst=0
        self.retry=0
        self.header=None
        self.round=(None,None)
        self.last_change=0
        self.failures=0
        self.write({'页面':'系统','摘要':'识别启动','模式':mode,'版本':VERSION})

    @classmethod
    def start(cls,enabled,ai,root=ROOT):
        if not enabled or os.environ.get('WUSHU_REVIEW')=='off':
            return None
        try:
            if (root/OFF).exists():
                return None
            root.mkdir(exist_ok=True)
            if not safe(root):
                return None
            key=os.environ.get('WUSHU_REVIEW','')
            if not SESSION.fullmatch(key):
                key=datetime.now().strftime('%Y%m%d-%H%M%S-')+os.urandom(4).hex()
            folder=root/key
            folder.mkdir(exist_ok=True)
            if not safe(folder):
                return None
            try:
                cleanup(root,folder)
            except OSError:
                pass
            return cls(folder,'本地规则' if not ai else '远程模型' if os.environ.get('ORACLE_MODE')=='api' else '本地模型')
        except Exception:
            return None

    def write(self,record):
        entry={'时间':datetime.now().isoformat(timespec='milliseconds'),'帧':self.frame,**record}
        if self.failures:
            entry['日志恢复前失败次数']=self.failures
        data=(compact(entry)+'\n').encode('utf8')
        if len(data)>65536:
            data=(compact({**entry,'详情':'单条过大，已略去详情'})+'\n').encode('utf8')
        if self.size+len(data)>CHUNK:
            self.index=(self.index+1)%3
            self.size=0
        path=self.folder/f'识别-{self.index}.jsonl'
        if path.exists() and not safe(path):
            raise OSError('unsafe')
        with path.open('ab' if self.size else 'wb') as out:
            out.write(data)
        self.size+=len(data)
        self.failures=0

    def event(self,kind,summary,info,flags,epoch,elapsed=0,where=(None,None)):
        signature=(kind,summary,epoch,where,compact(flags),compact(info))
        now=time.monotonic()
        self.worst=max(self.worst,elapsed)
        if self.last==signature and now-self.last_change<15:
            self.skipped+=1
            return
        self.write({'局':epoch+1,'轮':where[0],'回合':where[1],'页面':kind,'摘要':summary,
                    '疑点':flags,'耗时毫秒':elapsed,'上条后重复帧':self.skipped,
                    '区间最长毫秒':self.worst,'详情':info})
        self.last=signature
        self.skipped=self.worst=0
        self.last_change=now

    def header_at(self,im):
        import numpy as np
        # Standard live input is the unpadded 1280x720 frame. Avoid running
        # the text reader on an unchanged header with animated background.
        crop=im[13:44,138:246,1]
        key=(crop>196)
        if self.header is None or np.count_nonzero(self.header!=key)>28:
            self.round=position(crop)
            if not self.round[0]:
                self.round=position(im[21:52,146:254,1])
            self.header=key
        return self.round

    def record(self,im,c,tracker,lines,elapsed,exc=None,errors=()):
        self.frame+=1
        if time.monotonic()<self.retry:
            return
        try:
            if exc:
                self.event('异常','识别异常 · '+type(exc).__name__,stack(exc),['识别异常'],c.epoch,elapsed)
                return
            kind,summary,info,flags=describe(c,tracker,lines)
            if errors:
                info['模块异常']=list(errors)
                flags.append('模块异常')
            if elapsed>=450:
                flags.append('计算超过显示时限')
            where=(None,None)
            if kind in ('对战','商店','回溯'):
                try:
                    where=self.header_at(im)
                except Exception as err:
                    info['轮次识别错误']=type(err).__name__
                    flags.append('轮次识别异常')
            self.event(kind,summary,info,flags,c.epoch,elapsed,where)
        except Exception:
            # A read-only directory or a full drive must never interrupt play.
            self.retry=time.monotonic()+5
            self.failures+=1

    def close(self):
        try:
            self.write({'页面':'系统','摘要':'识别结束','上条后重复帧':self.skipped,'区间最长毫秒':self.worst})
        except Exception:
            pass


def deck_text(deck):
    if not deck:return []
    return ['♠♦♣♥'[i]+n+tag+('·手中' if held else '') for i,n,tag,held in deck]


def describe(c,tracker,lines):
    import chinese_ocr
    flags=[]
    primary=lines[0]
    data=c.review_frame.copy()
    kind=data.pop('页面','其他')
    info={'建议':lines[:3], '已识别祝福':sorted(c.owned),'手动加入':sorted(c.manual),
          '手动排除':sorted(c.excluded),'本次采用祝福':sorted(c.effective()),
          '已记录选色':c.choice,'仅建议选色':c.suits.recommended}
    summary=primary
    if kind in ('对战','商店','资料','回溯','选牌'):
        from session15 import deck_records
        import scouting
        records=deck_records(tracker)
        info['对手牌库记录']={k:v for k,v in zip(scouting.SEATS,records) if v}
        info['对手构筑判断']=[r.text for r in scouting.read_all(tracker)]
        if getattr(tracker,'change',None):info['牌库变化']=tracker.change
    if kind=='对战':
        if data.get('已计算'):
            facts=c.turn_facts
            info.update({k:v for k,v in facts.items() if k not in ('对手','祝福','选色','曾推荐花色')})
            info['当前牌库']=deck_text(c.deck)
            info['理由']=c.detail
            if any('?' in p for p in facts['手牌']):flags.append('自己手牌缺字')
            if facts['概率依据'] in ('需核对手牌','请重读牌库','壮大花色未记录'):
                flags.append(facts['概率依据'])
            summary+=f" · 我{facts['点数']}/{facts['上限']} 估{facts['停牌估分']}分"
        else:
            flags.append('点数或上限缺失' if primary.startswith('点数未读全') else '手牌与读数不符')
        for row in c.table_rows:
            if row.get('爆牌'):continue
            cards=row.get('可见部分',row.get('手牌快照',[]))
            if any('?' in p for p in cards):flags.append(row['位置']+'手牌缺字')
            if row.get('点数') is None:flags.append(row['位置']+'点数未知')
        info['三家记录']=c.table_rows
        info['座位顺序']=['自己','上家','左家','右家']
        info['已决策']=bool(c.decided)
        info['各家停牌']=c.stopped
    elif kind=='商店':
        market=c.market or {}
        summary=lines[1]
        fields={'gold':'余额','fee':'刷新费','slots':'祝福槽','hp':'血量','cap':'上限',
                'items':'商品（编号、名称、价格、锁定）','outlook':'构筑判断','route':'路线','goal':'目标','stage':'阶段'}
        info.update({label:market[key] for key,label in fields.items() if key in market})
        info['构筑牌库']=deck_text(c.shopdeck or c.build_deck)
        info['花色统计']=c.suit_totals
        if any(n=='?' or not p.isdigit() for i,n,p,locked in market.get('items',())):flags.append('商品或价格缺失')
        if any(market.get(k,'?')=='?' for k in ('gold','fee','slots')):flags.append('商店数字缺失')
    elif kind=='资料':
        info['我的牌库']=deck_text(c.deck)
        info['已归档']={seat:{'祝福':sorted(a['owned']),'牌库':deck_text(a['deck'])}
                    for seat,a in zip(('上家','左家','右家'),tracker.archive)}
        summary+=' · '+lines[1][:38]
        if '未读全' in lines[1] or '未确认' in lines[1]:
            info['未更新原因']=lines[1]
    elif kind=='选牌':
        info['效果']=c.effect_options
        info['花色统计']=c.change_summary
        if '?' in c.effect_options or '?' in lines[1]:flags.append('候选牌或效果缺字')
    for text in ('未识别','未读全','未读到','座位未确认','暂缓判断','暂不可用','未看清'):
        if text in ' '.join(lines[:3]) and text not in flags:flags.append(text)
    if chinese_ocr.error:
        flags.append('文字识别异常')
        info['文字识别异常类型']=chinese_ocr.error
    if len(lines)>=15:
        info['侧栏提示']=lines[10:15]
    if len(lines)>=22:
        info['构筑提示']=lines[15:22]
    if data:info['识别与决策过程']=data
    return kind,summary,info,flags
