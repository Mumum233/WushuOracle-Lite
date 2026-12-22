"""Local event store and display protocol regressions, no window or network access."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import io
import json
import os
import unittest
import numpy as np
import review_log as log
import review_view as viewer
import live


class ReviewTest(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        env=patch.dict(os.environ,{'WUSHU_REVIEW':'20261220-131415-abcdef01','ORACLE_TOKEN':'private-key-secret'})
        env.start()
        self.addCleanup(env.stop)
        self.frame=np.zeros((720,1280,3),np.uint8)

    def test_disabled(self):
        (self.root/log.OFF).touch()
        self.assertIsNone(log.Review.start(True,True,self.root))
        self.assertEqual(log.sessions(self.root),[])

    def test_events_repeat_and_recovery(self):
        r=log.Review.start(True,False,self.root)
        out=io.StringIO()
        with patch.object(live,'display',side_effect=[ValueError('private-message'),['正确']*3,['正确']*3]):
            live.serve(io.BytesIO(self.frame.tobytes()*3),out,r)
        self.assertEqual(out.getvalue().splitlines(),['识别异常|ValueError','正确|正确|正确','正确|正确|正确'])
        events,bad=viewer.load_events(r.folder)
        self.assertEqual(bad,0)
        self.assertEqual(events[1]['详情']['异常类型'],'ValueError')
        self.assertTrue(events[1]['详情']['位置'])
        self.assertNotIn('private-',log.compact(events))
        self.assertEqual(events[-1]['上条后重复帧'],1)

    def test_log_failure_preserves_protocol(self):
        r=log.Review.start(True,False,self.root)
        out=io.StringIO()
        with patch.object(live,'display',return_value=['OK','正常','测试']),patch.object(r,'write',side_effect=OSError()):
            live.serve(io.BytesIO(self.frame.tobytes()*2),out,r)
        self.assertEqual(out.getvalue(),'OK|正常|测试\n'*2)
        self.assertEqual(r.failures,1)

    def test_truncated_tail(self):
        r=log.Review.start(True,False,self.root)
        with log.parts(r.folder)[0].open('ab') as f:f.write(b'{"bad":')
        events,bad=viewer.load_events(r.folder)
        self.assertEqual((len(events),bad),(1,1))

    def test_rotation_and_scoped_cleanup(self):
        a=self.root/'20261218-001122-00000000'
        a.mkdir()
        (a/'我的笔记.txt').write_text('keep')
        (a/'识别-0.jsonl').write_text('discard')
        for i in range(20):
            (self.root/f'20261219-001122-{i:08d}').mkdir()
        r=log.Review.start(True,False,self.root)
        self.assertEqual((a/'我的笔记.txt').read_text(),'keep')
        self.assertFalse((a/'识别-0.jsonl').exists())
        with patch.object(log,'CHUNK',600):
            for i in range(40):
                r.write({'页面':'商店','摘要':str(i)*40})
        self.assertEqual(len(log.parts(r.folder)),3)
        self.assertEqual(viewer.load_events(r.folder)[1],0)

    def test_selected_frame_and_context(self):
        entries=[{'帧':i,'时间':f'2026-12-20T18:30:{i:02d}.100','页面':'对战','局':1,'轮':5,'回合':4,
                  '摘要':f'建议{i}','详情':{'手牌':['SJ']}} for i in range(21)]
        entries[11].update({'页面':'标记','已显示帧':3,'摘要':'手动标记','疑点':['标记']})
        self.assertEqual(viewer.reference(entries,11),3)
        self.assertTrue(viewer.matches(entries[11],'标记','标记'))
        self.assertTrue(viewer.matches(entries[0],'对战','5轮'))
        self.assertFalse(viewer.matches(entries[11],'资料',''))
        text=viewer.excerpt(entries,11)
        for word in ('建议3','建议6','建议16','手动标记'):
            self.assertIn(word,text)
        self.assertNotIn('建议17',text)

    def test_display_before_log_and_no_shown_frame(self):
        entries=[{'帧':1,'页面':'对战'}, {'帧':3,'已显示帧':2,'页面':'标记'},
                 {'帧':2,'页面':'对战'}, {'帧':3,'已显示帧':0,'页面':'标记'}]
        self.assertEqual(viewer.reference(entries,1),2)
        self.assertIsNone(viewer.reference(entries,3))

    def test_round_ocr_failure_keeps_event_and_sends_reply_first(self):
        r=log.Review.start(True,False,self.root)
        out=io.StringIO()
        def fail(image):
            self.assertEqual(out.getvalue(),'回溯|当前|测试\n')
            raise ValueError('private-message')
        with patch.object(live,'display',return_value=['回溯','当前','测试']),patch.object(
                live.context,'review_frame',{'页面':'回溯'}),patch.object(r,'header_at',side_effect=fail):
            live.serve(io.BytesIO(self.frame.tobytes()),out,r)
        event=viewer.load_events(r.folder)[0][1]
        self.assertEqual(event['详情']['轮次识别错误'],'ValueError')
        self.assertEqual(event['页面'],'回溯')
        self.assertNotIn('private-',log.compact(event))

    def test_invalid_position_not_retained(self):
        with patch('chinese_ocr.checked',return_value=('第3回合',.999)):
            self.assertEqual(log.position(None),(None,None))
        with patch('chinese_ocr.checked',return_value=('5轮 第4回合',.998)):
            self.assertEqual(log.position(None),(5,4))

    def test_no_identity_export(self):
        c=live.Context()
        c.review_frame={'页面':'资料'}
        t=live.Reminder()
        t.seat_ids=('private-1','private-2','private-3')
        t.pending=('private-player',)
        entry=log.describe(c,t,['左家 · 祝福','已查看','数值膨胀'])
        self.assertNotIn('private-',log.compact(entry))
