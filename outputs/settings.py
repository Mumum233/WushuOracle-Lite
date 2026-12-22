"""Local rule browser and corrections for the current live session."""
import sys,time,tkinter as tk
from tkinter import ttk
from session15 import Session,save,load
from rules import RULES,PROTECT,EXTRA,SUIT,CHOICE
import ctypes
ctypes.windll.user32.SetProcessDPIAware()
session=Session(sys.argv)
root=tk.Tk()
try:root.iconbitmap(str(__import__('pathlib').Path(__file__).with_name('Oracle.ico')))
except tk.TclError:pass
if '--managed' in sys.argv:
 guard=session.config.with_name(session.config.name.replace('edit-','window-',1))
 def check_window():
  try:
   if guard.read_text('utf8')=='1':
    guard.write_text('0','utf8')
    root.deiconify()
    root.lift()
    root.focus_force()
  except FileNotFoundError:
   root.destroy()
   return
  except OSError:pass
  root.after(300,check_window)
 root.after(100,check_window)
root.title('巫数先知  /  祝福与牌库')
root.geometry('970x690')
root.minsize(890,620)
root.configure(bg='#eef3f6')
font='Microsoft YaHei UI'
root.option_add('*Font',(font,10))
style=ttk.Style()
style.theme_use('clam')
style.configure('Treeview',rowheight=32,font=(font,10),background='white',fieldbackground='white',borderwidth=0)
style.map('Treeview',background=[('selected','#292d33')],foreground=[('selected','white')])
style.configure('Treeview.Heading',font=(font,10,'bold'),background='#dce8ec')
top=tk.Frame(root,bg='#111316',padx=18,pady=12)
top.pack(fill='x')
tk.Label(top,text='祝福与牌库',font=(font,15,'bold'),fg='#ffdf24',bg='#111316').pack(side='left')
tk.Label(top,text='实时建议  /  本次会话  ·  55 项规则',fg='white',bg='#111316').pack(side='right')
tabs=ttk.Notebook(root)
tabs.pack(fill='both',expand=True,padx=14,pady=12)
main=ttk.Frame(tabs,padding=10)
tabs.add(main,text='  祝福校正  ')
box=ttk.Frame(main);box.pack(fill='x')
search=tk.StringVar()
ttk.Label(box,text='搜索').pack(side='left')
ttk.Entry(box,textvariable=search,width=19).pack(side='left',padx=6)
only=tk.BooleanVar()
ttk.Label(box,text='按名字、流派或效果筛选').pack(side='left')
auto=set()
states={}
suits={}
epoch=0
def button(parent,text,fn,primary=False):
 return tk.Button(parent,text=text,command=fn,fg='white' if primary else '#19394c',bg='#24272c' if primary else '#dee9ec',relief='flat',padx=10,pady=4)
def refresh(*args):
 tree.delete(*tree.get_children())
 for n,(fam,weight,stage,info) in RULES.items():
  if search.get().strip() not in n+fam+stage+info:continue
  if only.get() and n not in auto and not states.get(n):continue
  state=states.get(n) or ('已识别' if n in auto else '自动')
  tree.insert('', 'end',iid=n,values=(n,fam,stage,state,info),tags=('lit',) if state in ('已识别','补入') else ())
ttk.Checkbutton(box,text='只看已识别和已校正',variable=only,command=refresh).pack(side='right')
frame=ttk.Frame(main);frame.pack(expand=True,fill='both',pady=8)
tree=ttk.Treeview(frame,show='headings',columns=['n','f','s','state','note'],selectmode='browse')
for key,title,width in zip(tree['columns'],['祝福','流派','时点','状态','计算与使用说明'],[112,78,72,85,486]):
 tree.heading(key,text=title);tree.column(key,width=width,stretch=key=='note')
tree.tag_configure('lit',foreground='#483800',background='#fff5bd')
scroll=ttk.Scrollbar(frame,command=tree.yview);scroll.pack(side='right',fill='y')
tree.configure(yscrollcommand=scroll.set);tree.pack(side='left',fill='both',expand=True)
search.trace_add('write',refresh)
msg=tk.StringVar()
def edit(state):
 if not tree.selection():msg.set('请先选中列表里的一项');return
 n=tree.selection()[0]
 states[n]=state
 refresh()
 if tree.exists(n):tree.selection_set(n);tree.see(n)
 msg.set(n+' · '+(state or '恢复自动')+'，点击应用后生效')
bar=ttk.Frame(main);bar.pack(fill='x')
for label,s in [('补入漏识别','补入'),('排除误识别','排除'),('恢复自动','')]:
 button(bar,label,lambda v=s:edit(v)).pack(side='left',padx=3)
settings=ttk.Frame(main);settings.pack(fill='x',pady=9)
options=['未知','黑桃','方片','梅花','红桃']
for n in sorted(CHOICE):
 ttk.Label(settings,text=n).pack(side='left',padx=5)
 suits[n]=tk.StringVar(value='未知')
 ttk.Combobox(settings,textvariable=suits[n],values=options,width=5,state='readonly').pack(side='left')
ready=tk.StringVar(value='不假设')
ttk.Label(settings,text='本手可用保护').pack(side='left',padx=(20,5))
ttk.Combobox(settings,textvariable=ready,values=['不假设']+sorted(PROTECT),width=10,state='readonly').pack(side='left')
ttk.Label(main,text='复生按本轮牌面自动判断。手动指定只用于当前手牌，其他保护仍需手动选择。').pack(anchor='w')
def read():
 global epoch,auto
 data=load(session.status)
 epoch=data.get('epoch',0)
 auto=set(data.get('owned',[]))
 states.clear()
 config=load(session.config)
 if config.get('epoch')==epoch:
  data.update(manual=config.get('on',[]),excluded=config.get('off',[]),choice={**data.get('choice',{}),**config.get('choice',{})})
 for n in data.get('manual',[]):states[n]='补入'
 for n in data.get('excluded',[]):states[n]='排除'
 for n,var in suits.items():
  suit=data.get('choice',{}).get(n)
  var.set(options[SUIT.index(suit)+1] if suit in list(SUIT) else options[0])
 ready.set('不假设')
 refresh();msg.set('已读取当前会话' if data else '还未读取牌桌，可先浏览规则')
def apply():
 on=[n for n,v in states.items() if v=='补入']
 off=[n for n,v in states.items() if v=='排除']
 current=load(session.status)
 if epoch!=current.get('epoch',0):msg.set('已进入新局，请重新读取');return
 known=(set(current.get('owned',auto))|set(on))-set(off)
 if len(known-EXTRA)>4:msg.set('常规祝福超过四项，请先排除误识别');return
 if ready.get()!='不假设' and ready.get() not in known:msg.set('请先补入该保护祝福');return
 choice={k:SUIT[options.index(v.get())-1] for k,v in suits.items() if v.get()!='未知'}
 save(session.config,dict(revision=time.time_ns(),epoch=epoch,on=on,off=off,ready=[ready.get()],choice=choice))
 msg.set('已应用，请切回游戏。保持游戏画面无遮挡。')
button(bar,'应用校正',apply,True).pack(side='right')
button(bar,'重新读取',read).pack(side='right',padx=5)
tk.Label(main,textvariable=msg,anchor='w',fg='#453700',bg='#fff5bd',padx=8,pady=6).pack(fill='x',pady=(7,0))
players=ttk.Frame(tabs,padding=14);tabs.add(players,text='  四家资料  ')
ttk.Label(players,text='打开对应玩家的牌库和祝福页后更新。牌库为最后一次快照，可能缺牌。星号表示已抽。').pack(anchor='w')
cards=tk.Text(players,bg='#17191e',fg='white',font=(font,11),wrap='word',padx=16,pady=12,spacing3=5)
cards.pack(expand=True,fill='both',pady=8)
cards.tag_configure('who',foreground='#ffdf24',font=(font,12,'bold'))
def reload_cards():
 if tabs.index('current')==1:
  data=load(session.status);cards.config(state='normal');cards.delete('1.0','end')
  for n,d in zip(['自己','上家','左家','右家'],[data]+data.get('rivals',[{}]*3)):
   deck=d.get('deck') or []
   known=(set(d.get('owned',[]))|set(d.get('manual',[])))-set(d.get('excluded',[]))
   cards.insert('end',n+'   /   '+('、'.join(sorted(known)) or '暂未识别祝福')+'\n','who')
   if n=='自己':
    confirmed=data.get('choice',{})
    suggested=data.get('recommended',{})
    notes=[k+('已选' if k in confirmed else '曾建议')+options[SUIT.index(confirmed.get(k) or suggested.get(k))+1]
           for k in sorted(known & CHOICE) if (confirmed.get(k) or suggested.get(k)) in list(SUIT)]
    if not notes and data.get('last_suit') in list(SUIT):
     notes=['上次建议花色 · '+options[SUIT.index(data['last_suit'])+1]]
    if notes:cards.insert('end','、'.join(notes)+'\n')
   names=['♠♦♣♥'[i]+r+tag+('*' if h else '') for i,r,tag,h in deck]
   cards.insert('end',('   '.join(names) or '未读取牌库')+'\n\n')
  cards.config(state='disabled')
 root.after(1100,reload_cards)
read();reload_cards()
if '--test' in sys.argv:
 root.update()
 assert len(tree.get_children())==55
 tree.selection_set('歌利亚');edit('补入');apply()
 assert load(session.config)['on']==['歌利亚']
 tabs.select(1);root.update();reload_cards()
 root.destroy()
else:root.mainloop()
