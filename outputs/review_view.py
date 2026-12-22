"""Read-only local replay timeline. Only explicit exports leave the log directory."""
from pathlib import Path
import os
import json
import re
from review_log import ROOT, OFF, sessions, parts, compact

CATEGORIES=('全部页面','标记','疑点','对战','商店','资料','选牌','回溯','采集','显示','异常','未识别','系统')
SOURCE={'采集','显示','标记','系统'}


def load_events(folder):
    events=[]
    damaged=0
    for path in parts(folder):
        with path.open('rb') as f:
            for line in f:
                try:
                    row=json.loads(line)
                    if (not isinstance(row,dict) or not isinstance(row.get('帧'),int)
                            or not all(isinstance(row.get(k),str) for k in ('时间','页面','摘要'))):
                        raise ValueError()
                    events.append(row)
                except (ValueError,UnicodeError):
                    damaged+=1
    events.sort(key=lambda e:(e['时间'],e['帧']))
    return events,damaged


def reference(events,index):
    row=events[index]
    if '已显示帧' not in row and row['页面'] not in SOURCE:return index
    frame=row.get('已显示帧',0) if row['页面']=='标记' else row['帧']
    if not frame:return None
    # Recognition can be written after a hotkey or a display event. A merged
    # repeat is represented by the most recent earlier frame, even across files.
    return max((j for j,e in enumerate(events) if '已显示帧' not in e
                and e['页面'] not in SOURCE and e['帧']<=frame),
               key=lambda j:events[j]['帧'],default=None)


def turn(row):
    return ' '.join(f"{row[k]}{label}" for k,label in [('局','局'),('轮','轮'),('回合','回合')] if row.get(k))


def show_value(v):
    if v is None:return '未知'
    if isinstance(v,bool):return '是' if v else '否'
    if isinstance(v,dict):return compact(v) if v else '无'
    if isinstance(v,list):
        if not v:return '无'
        sep='\n    ' if isinstance(v[0],(list,dict)) else '  '
        return sep.join(show_value(s) for s in v)
    if isinstance(v,(int,float)) and v==-1:return '未知'
    return str(v)


def format_row(row):
    lines=[f"{row['时间'].replace('T',' ')}    第 {row['帧']} 帧    {turn(row)}",
           f"【{row['页面']}】 {row['摘要']}"]
    if row.get('疑点'):lines.append('留意  '+show_value(row['疑点']))
    for key,value in row.items():
        if key in ('帧','时间','局','轮','回合','页面','摘要','疑点','详情'):continue
        if key=='上条后重复帧' and value==0:continue
        lines.append(key+'    '+show_value(value))
    info=row.get('详情',{})
    if not isinstance(info,dict):return '\n'.join(lines+[str(info)])
    for key,v in info.items():
        if key=='识别与决策过程' and isinstance(v,dict):
            lines.append('\n【识别与决策过程】')
            lines.extend(k+'    '+show_value(value) for k,value in v.items())
        elif key=='三家记录':
            lines.append('\n【对手】')
            for p in v:
                hand=p.get('手牌快照',p.get('可见部分',[]))
                status='爆牌或已淘汰' if p.get('爆牌') else '停牌' if p.get('停牌') else '在场'
                lines.append(f"{p['位置']}    {status}    {show_value(p.get('点数'))}/{show_value(p.get('上限'))}    估分 {show_value(p.get('估分'))}")
                lines.append('手牌    '+show_value(hand)+'    祝福    '+(show_value(p.get('祝福')) if p.get('祝福') else '未记录'))
                if p.get('牌库快照'):lines.append('牌库    '+show_value(p['牌库快照']))
            lines.append('')
        else:
            lines.append(key+'    '+show_value(v))
    return '\n'.join(lines)


def excerpt(events,index):
    chosen=set(range(max(0,index-5),min(len(events),index+6)))
    anchor=reference(events,index)
    if anchor is not None:chosen.add(anchor)
    # Include the latest capture transition even for a long stable hand.
    for j in range(index,-1,-1):
        if events[j]['页面']=='采集':
            chosen.add(j)
            break
    start=next((e for e in events if e.get('版本')),None)
    version=start['版本'] if start else '未记录'
    text=['巫数先知  /  对局片段    版本 '+version,'S 黑桃    D 方片    C 梅花    H 红桃    ? 未读清',
          '采集与识别共用帧号。相同画面合并，估分按当时可见信息计算。']
    for i in sorted(chosen):
        text.append(('▶ 选中记录\n' if i==index else '')+format_row(events[i]))
    return '\n\n'.join(text)


def matches(row,category,needle):
    if category=='疑点':
        if not row.get('疑点'):return False
    elif category!=CATEGORIES[0] and row['页面']!=category:return False
    return not needle or needle.casefold() in (turn(row)+' '+compact(row)).casefold()


def main():
    import ctypes
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    ctypes.windll.user32.SetProcessDPIAware()
    win=tk.Tk()
    win.withdraw()
    win.title('巫数先知  /  对局复盘')
    try:win.iconbitmap(str(Path(__file__).with_name('Oracle.ico')))
    except tk.TclError:pass
    win.geometry('1170x720')
    win.minsize(960,570)
    win.configure(bg='#eef1f4')
    font='Microsoft YaHei UI'
    win.option_add('*Font',(font,10))
    style=ttk.Style(win)
    style.theme_use('clam')
    style.configure('Treeview',rowheight=32,background='white',fieldbackground='white',borderwidth=0,font=(font,10))
    style.configure('Treeview.Heading',background='#dfe5ea',font=(font,10,'bold'),padding=6)
    style.map('Treeview',background=[('selected','#1e3940')],foreground=[('selected','white')])
    top=tk.Frame(win,bg='#15181d',padx=18,pady=12)
    top.pack(fill='x')
    tk.Label(top,text='对局复盘',font=(font,16,'bold'),fg='#ffe129',bg='#15181d').pack(side='left')
    tk.Label(top,text='Ctrl + Alt + M   对局中标记疑点',fg='#e1e8ea',bg='#15181d').pack(side='left',padx=25)
    def button(parent,text,fn,yellow=False):
        return tk.Button(parent,text=text,command=fn,bg='#ffe129' if yellow else '#313741',
                         fg='#14181c' if yellow else 'white',relief='flat',bd=0,padx=14,pady=6,cursor='hand2')
    bar=tk.Frame(win,bg='#eef1f4',padx=15,pady=12)
    bar.pack(fill='x')
    choice=ttk.Combobox(bar,state='readonly',width=27)
    choice.pack(side='left')
    kind=ttk.Combobox(bar,state='readonly',values=CATEGORIES,width=11)
    kind.current(0)
    kind.pack(side='left',padx=10)
    tk.Label(bar,text='搜索',bg='#eef1f4').pack(side='left')
    query=ttk.Entry(bar,width=18)
    query.pack(side='left',padx=6)
    status=tk.StringVar()
    footer=tk.Frame(win,bg='#eef1f4',padx=14,pady=10)
    footer.pack(side='bottom',fill='x')
    tk.Label(footer,textvariable=status,fg='#334550',bg='#eef1f4').pack(side='left')
    enabled=tk.BooleanVar(value=not (ROOT/OFF).exists())
    def switch():
        try:
            ROOT.mkdir(exist_ok=True)
            if enabled.get():(ROOT/OFF).unlink(missing_ok=True)
            else:(ROOT/OFF).touch()
        except OSError:
            enabled.set(not enabled.get())
            messagebox.showerror('未能保存','请检查对局日志目录是否可写。')
    tk.Checkbutton(footer,text='下次开启建议时记录复盘',variable=enabled,command=switch,
                   bg='#eef1f4',activebackground='#eef1f4').pack(side='right')
    pane=tk.PanedWindow(win,orient='horizontal',bg='#dde3ea',sashwidth=5,bd=0)
    pane.pack(fill='both',expand=True,padx=15)
    left=tk.Frame(pane)
    right=tk.Frame(pane)
    pane.add(left,width=655,minsize=475)
    pane.add(right,minsize=325)
    table=ttk.Treeview(left,columns=('时间','局 / 轮 / 回合','页面','建议与事件'),show='headings',selectmode='browse')
    for name,w in zip(table['columns'],(88,136,76,320)):
        table.heading(name,text=name,anchor='w')
        table.column(name,width=w,minwidth=55,stretch=(w==320))
    table.tag_configure('warn',foreground='#af420b',background='#fff5e9')
    table.tag_configure('mark',foreground='#161817',background='#fff4a3')
    table.tag_configure('dim',foreground='#74828d')
    detail=tk.Text(right,wrap='char',padx=16,pady=14,relief='flat',spacing3=6,bg='#1d2128',fg='#ecf2f6',font=(font,10))
    for widget,parent in ((table,left),(detail,right)):
        scroll=ttk.Scrollbar(parent,command=widget.yview)
        widget.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        widget.pack(fill='both',expand=True)
    events=[]
    folders=[]
    broken=0
    def show(text):
        detail.configure(state='normal')
        detail.delete('1.0','end')
        detail.insert('1.0',text)
        detail.configure(state='disabled')
    def select(*_):
        if not table.selection():return
        i=int(table.selection()[0])
        j=reference(events,i)
        text=format_row(events[i])
        if j is not None and j!=i:
            text+='\n\n【对应识别记录】\n'+format_row(events[j])
        elif events[i]['页面']=='标记':
            text+='\n\n当时浮窗没有显示建议。' if not events[i].get('已显示帧') else '\n\n未找到对应识别记录，请刷新最新。'
        show(text)
    def render(*_):
        table.delete(*table.get_children())
        needle=query.get().strip()
        count=issues=marks=0
        for i,e in enumerate(events):
            if not matches(e,kind.get(),needle):continue
            count+=1
            issues+=bool(e.get('疑点'))
            marks+=e['页面']=='标记'
            tag='mark' if e['页面']=='标记' else 'warn' if e.get('疑点') else 'dim' if e['页面'] in SOURCE else 'normal'
            table.insert('','end',iid=str(i),values=(e['时间'][11:19],turn(e),e['页面'],e['摘要']),tags=(tag,))
        status.set(f'显示 {count} 条    疑点 {issues}    标记 {marks}    '+(f'跳过 {broken} 条不完整记录' if broken else '只保留本机文字记录，最多 15 次会话'))
        ids=table.get_children()
        if ids:
            last=next((v for v in reversed(ids) if events[int(v)]['页面'] not in ('系统','显示','采集')),ids[-1])
            table.selection_set(last)
            table.see(last)
            select()
        else:
            show('没有符合筛选的记录。' if events else '暂无对局记录\n\n开启实时建议后，这里会显示识别和决策过程。\n\n发现问题时按 Ctrl + Alt + M，随后筛选「标记」，选中记录即可导出前后片段。\n\n不会保存画面、玩家编号和密钥。')
    def load(*_):
        nonlocal broken
        events.clear()
        broken=0
        if choice.current()>=0:
            try:
                rows,broken=load_events(folders[choice.current()])
                events.extend(rows)
            except OSError:broken=1
        render()
    def refresh():
        try:folders[:]=sessions()
        except OSError:
            messagebox.showerror('复盘','无法读取对局日志目录。')
            return
        choice['values']=[f'{s.name[:4]}-{s.name[4:6]}-{s.name[6:8]}   {s.name[9:11]}:{s.name[11:13]}:{s.name[13:15]}   · {s.name[-4:]}' for s in folders]
        if folders:choice.current(0)
        else:choice.set('')
        load()
    def export():
        if not table.selection():return
        i=int(table.selection()[0])
        name='对局片段-'+folders[choice.current()].name[:15]+'-帧'+str(events[i]['帧'])+'.txt'
        path=filedialog.asksaveasfilename(title='保存选中记录及前后片段',initialfile=name,defaultextension='.txt',filetypes=[('文本文件','*.txt')])
        if not path:return
        try:
            Path(path).write_text(excerpt(events,i),encoding='utf-8-sig')
            status.set('已导出所选片段及前后各 5 条记录')
        except OSError:messagebox.showerror('导出失败','请换到可写文件夹。')
    def reveal():
        try:
            ROOT.mkdir(exist_ok=True)
            os.startfile(folders[choice.current()] if choice.current()>=0 else ROOT)
        except OSError:messagebox.showerror('复盘','无法打开目录，请刷新。')
    table.bind('<<TreeviewSelect>>',select)
    choice.bind('<<ComboboxSelected>>',load)
    kind.bind('<<ComboboxSelected>>',render)
    query.bind('<Return>',render)
    button(bar,'筛选',render).pack(side='left')
    button(bar,'刷新最新',refresh).pack(side='right')
    button(top,'导出问题片段',export,True).pack(side='right')
    button(top,'打开目录',reveal).pack(side='right',padx=10)
    refresh()
    win.deiconify()
    win.mainloop()


if __name__=='__main__':
    main()
