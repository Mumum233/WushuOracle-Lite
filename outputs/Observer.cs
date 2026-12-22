using System;
using System.IO;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using System.Linq;
class Hud:Form {
 protected override bool ShowWithoutActivation {get{return true;}}
 protected override CreateParams CreateParams { get{var p=base.CreateParams;p.ExStyle|=0x080800A0;return p;} }
 public Hud(){FormBorderStyle=FormBorderStyle.None;ShowInTaskbar=false;TopMost=true;Opacity=.92;BackColor=Brand.Ink;Size=new Size(240,54);StartPosition=FormStartPosition.Manual;Font=new Font("Microsoft YaHei UI",10);DoubleBuffered=true;}
 public bool Expanded;public string StopKey="Ctrl + Alt + F10";
 static Color Mint=Brand.Key,Muted=Brand.Dim;
 void LabelAt(Graphics g,string t,int x,int y,int width,int size,Color color,bool bold){
  using(var f=new Font("Microsoft YaHei UI",size,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel))
   TextRenderer.DrawText(g,t,f,new Rectangle(x,y,width,size+13),color,TextFormatFlags.NoPadding|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix);
 }
 public const int ShortHeight=348;
 static string Pick(params string[] rows){
  foreach(var row in rows)if(!String.IsNullOrWhiteSpace(row))return row;
  return "";
 }
 public bool More,CanToggle;
 void PaintMarket(Graphics g,Func<int,string> line){
  string action=line(1).Replace("考虑买 ","优先买 "),next=line(12),warning=line(25);
  bool check=line(14).StartsWith("待核对");
  if(check)warning=line(14);
  string route=Pick(line(22),line(10).Split('·')[0].Trim(),"未定");
  string[] owned=(line(8)+" "+line(9)).Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
  bool alt=More&&line(24)!="";
  string[] names=Pick(alt?line(24):line(23),line(8)).Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
  Brand.Mark(g,19,13,24);
  LabelAt(g,"商店",54,12,72,15,Brand.White,true);
  LabelAt(g,line(0).Replace("商店  ","余额  "),143,12,252,15,Muted,false);
  Color signal=action.Contains("核对")?Brand.Key:Brand.Green;
  Brand.Box(g,Brand.Tile,16,50,380,85);
  Brand.Box(g,signal,16,50,4,85);
  LabelAt(g,action,31,53,357,action.Length>17?17:action.Length>14?20:23,signal,true);
  LabelAt(g,line(2),31,96,354,line(2).Length>21?14:16,Brand.White,false);
  if(next==line(1)||next=="")next=line(11);
  LabelAt(g,"下一步",21,147,64,15,Muted,true);
  LabelAt(g,next,84,146,312,next.Length>19?14:16,Brand.White,true);
  string tip=warning!=""?warning:line(11)!=next?line(11):line(16);
  LabelAt(g,tip,21,183,375,tip.Length>23?14:16,warning==""?Muted:warning.StartsWith("避开")?Brand.Red:Color.FromArgb(255,182,102),warning!="");
  string plan=Pick(line(21).StartsWith("备选")?line(21):"",line(11),line(16));
  if(plan!=tip&&plan!=line(2)&&plan!=next)LabelAt(g,plan,21,204,375,13,Brand.Dim,false);
  Brand.Box(g,Brand.Line,20,227,372,1);
  LabelAt(g,(route=="未定"?"流派未定":route)+"   /   "+(alt?"备选与附加":"构筑核心"),21,239,204,15,Brand.White,true);
  if(CanToggle&&line(24)!="")LabelAt(g,"Ctrl + Alt + G   "+(alt?"收起":"看备选"),224,239,174,14,Muted,false);
  if(names.Length==0)LabelAt(g,"拿到核心祝福后，这里会显示搭配",21,282,370,16,Muted,false);
  for(int i=0;i<Math.Min(4,names.Length);i++){
   int x=20+i*95;bool have=owned.Contains(names[i]);
   Color ink=have?Brand.Key:Muted;
   Brand.Box(g,have?Color.FromArgb(55,50,27):Brand.Tile,x,277,88,49);
   using(var f=new Font("Microsoft YaHei UI",names[i].Length>4?14:16,FontStyle.Bold,GraphicsUnit.Pixel))
    TextRenderer.DrawText(g,names[i],f,new Rectangle(x,277,88,47),ink,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
   if(have)Brand.Box(g,ink,x,323,88,3);
  }
 }
 void PaintFocus(Graphics g,Func<int,string> line){
  bool battle=line(3).StartsWith("对战")||line(3).StartsWith("发牌预判")||line(3)=="演示对局";
  string action=line(0),facts=line(1);
  if(line(3).StartsWith("发牌预判"))action=action.Replace("预判 · ","");
  string[] risk=battle?line(2).Split(new[]{"  /  "},StringSplitOptions.None):new[]{line(2)};
  string ace=risk.Length>1?risk[1]:"";
  bool urgent=action.Contains("已超限")||action.Contains("必超限")||action.Contains("待确认");
  Color signal=urgent?Brand.Red:action.Contains("停牌")?Brand.Key:action.Contains("抽牌")||action.Contains("买 ")?Brand.Green:Brand.Key;
  Brand.Mark(g,20,14,24);
  LabelAt(g,Pick(line(3),"实时建议"),54,13,335,14,Muted,true);
  Brand.Box(g,Brand.Tile,16,51,380,91);
  Brand.Box(g,signal,16,51,4,91);
  LabelAt(g,action,32,55,354,action.Length>17?18:action.Length>14?20:24,signal,true);
  LabelAt(g,facts,32,101,352,16,Brand.White,false);
  string midTitle=battle?"下一抽":"当前状态";
  string main=risk[0],sub="",bottom="",title="";
  string detail=line(14),strategy=line(16);
  if(battle){
   main=main.Replace("普通抽牌爆牌","爆牌率 ").Replace("按祝福爆牌","计入祝福  ·  爆牌率 ").Replace("牌库估算爆牌","按牌库估算  ·  爆牌率 ").Replace("基础爆牌","基础爆牌率 ").Replace("基础 · 超限未知","暂时无法估算爆牌率");
   var ac=System.Text.RegularExpressions.Regex.Match(ace,@"^(\d+)张A · 11点×(\d+)  1点×(\d+)$");
   if(ac.Success){
    int high=int.Parse(ac.Groups[2].Value),low=int.Parse(ac.Groups[3].Value);
    ace="A × "+(high+low)+"    "+(high+low<=5?string.Join(" + ",Enumerable.Repeat("11",high).Concat(Enumerable.Repeat("1",low))):"11点×"+high+"  1点×"+low);
   }
  }
  if(battle){
   sub=ace;
   if(sub==""&&!line(10).StartsWith("当前威胁"))sub=line(10).Contains("分")?line(10):"";
   bool alert=detail.Contains("核对")||detail.Contains("保护")||detail.Contains("触发")||detail.Contains("选择花色")||detail.Contains("需查看");
   string next=line(21);
   if(next.StartsWith("暂时无需")||next.StartsWith("分差较大"))next="";
   if(next.StartsWith("打开自己的牌库")&&main.Contains(" 0%"))next="";
   bottom=Pick(alert?detail:"",detail.Contains("还需")?detail:"",detail.StartsWith("单抽")?detail:"",next,detail,line(11),strategy);
   title=bottom==strategy?"构筑方向":"重点提醒";
   if(action.Contains("已超限")){midTitle="本轮结果";sub="";bottom="";}
  }else{
   title="构筑方向";bottom=strategy;
   if(action.StartsWith("正在核对")){main="";bottom="";}
  }
  if(main!=""){
   LabelAt(g,midTitle,22,152,365,14,Muted,false);
   LabelAt(g,main,22,178,369,main.Length>23?15:18,Brand.White,true);
   if(sub!="")LabelAt(g,sub,22,211,370,16,ace!=""?Brand.Green:Muted,false);
  }
  if(bottom!=""){
   Brand.Box(g,Brand.Line,21,251,370,1);
   LabelAt(g,title,22,262,370,14,Muted,false);
   LabelAt(g,bottom,22,290,370,bottom.Length>21?15:17,Brand.White,true);
  }
 }

 string markerText="";
 readonly Timer markerTimer=new Timer{Interval=1350};
 public void Marker(string message){
  markerText=message;markerTimer.Stop();
  markerTimer.Tick-=ClearMarker;markerTimer.Tick+=ClearMarker;
  markerTimer.Start();Invalidate();
 }
 void ClearMarker(object sender,EventArgs args){markerTimer.Stop();markerText="";Invalidate();}
 protected override void OnPaint(PaintEventArgs e){
  PaintAdvice(e.Graphics);
  if(markerText!=""){
   Brand.Box(e.Graphics,Brand.Key,Width-134,6,128,29);
   LabelAt(e.Graphics,markerText,Width-126,7,119,14,Brand.Ink,true);
  }
 }
 void PaintAdvice(Graphics g){
  if(!Expanded){g.FillRectangle(Brushes.Turquoise,0,0,4,Height);g.DrawString(Text,Font,Brushes.White,10,5);return;}
  string[] a=Text.Split('\n');
  Func<int,string> line=i=>i<a.Length?a[i]:"";
  int w=Width-40;
  g.Clear(Brand.Ink);
  using(var pen=new Pen(Brand.Line)){
   g.DrawRectangle(pen,0,0,Width-1,Height-1);
   if(Height!=ShortHeight)foreach(int y in new int[]{163,293,378,558})g.DrawLine(pen,20,y,Width-20,y);
  }
  using(var brush=new SolidBrush(Mint))g.FillRectangle(brush,0,0,Width,4);
  if(Height==ShortHeight){if(line(3)=="商店")PaintMarket(g,line);else PaintFocus(g,line);return;}
  Brand.Mark(g,18,13,25);
  LabelAt(g,"巫数先知   /   "+(line(3)==""?"实时建议":line(3)),51,14,w-35,14,Muted,true);
  Brand.Stripes(g,351,20,4,Brand.Key);
  bool shop=line(3)=="商店";
  var action=line(shop?1:0);
  var risk=System.Text.RegularExpressions.Regex.Match(line(2),@"(爆牌|超限)([0-9]{1,3})%");
  int pct=risk.Success?Math.Min(100,int.Parse(risk.Groups[2].Value)):-1;
  Color signal=action.Contains("必超限")||action.Contains("已超限")?Brand.Red:action.Contains("抽牌")||action.Contains("买 ")?Brand.Green:Brand.Key;
  Brand.Box(g,Brand.Tile,14,48,384,107);
  Brand.Box(g,signal,14,48,4,107);
  LabelAt(g,action,28,52,w-12,action.Length>14?19:23,signal,true);
  if(pct>=0){
   Brand.Box(g,Brand.Line,18,152,380,4);
   Brand.Box(g,pct>60?Brand.Red:pct>25?Brand.Key:Brand.Green,18,152,380*pct/100,4);
  }
  LabelAt(g,line(shop?0:1),28,90,w-14,16,Color.White,true);
  var riskParts=shop?new[]{line(2)}:line(2).Split(new[]{"  /  "},StringSplitOptions.None);
  LabelAt(g,riskParts[0],28,120,w-14,14,Muted,false);
  if(riskParts.Length>1)LabelAt(g,riskParts[1],190,304,204,14,Brand.Green,true);
  LabelAt(g,line(4)==""?"当前画面暂无更多信息":line(4),20,176,w,15,Muted,false);
  for(int i=0;i<3;i++){
   string row=line(i+5);if(row.Length==0)continue;
   int y=202+29*i;
   if(shop&&row.Length>=3){
    var c=i==0?Brand.Key:i==1?Brand.Green:Muted;
    Brand.Box(g,c,20,y+3,21,20);
    LabelAt(g,"SAB"[i].ToString(),25,y,18,14,Brand.Ink,true);
    LabelAt(g,row.Substring(3),50,y,w-30,14,Brand.White,i==0);
   }else LabelAt(g,row,20,y,w,15,Brand.White,false);
  }
  LabelAt(g,"我的祝福  ·  已识别",20,304,w,14,Muted,false);
  LabelAt(g,line(8)==""?"暂未识别到祝福":line(8),20,330,w,15,Color.White,false);
  LabelAt(g,line(9),20,352,w,14,Color.White,false);
  Color gold=Brand.Key;
  if(a.Length>=22&&Height>=850){
   using(var pen=new Pen(Brand.Line))g.DrawLine(pen,20,603,Width-20,603);
   Brand.Box(g,Brand.Tile,0,605,412,245);Brand.Box(g,Brand.Key,0,605,4,245);
   LabelAt(g,"整局方向    /    "+line(15),20,616,w,14,Muted,true);
   LabelAt(g,line(16),20,645,w,21,Mint,true);
   LabelAt(g,line(17),20,681,w,15,Color.White,false);
   LabelAt(g,line(18),20,710,w,16,gold,true);
   LabelAt(g,line(19),20,741,w,15,Muted,false);
   LabelAt(g,line(20),20,772,w,15,Color.White,false);
   LabelAt(g,line(21),20,807,w,15,Brand.Green,false);
  }
  if(line(3)=="商店"){
   LabelAt(g,"构筑方向   /   "+line(10),20,392,w,16,Mint,true);
   LabelAt(g,line(11),20,429,w,15,Muted,false);
   LabelAt(g,line(12),20,467,w,15,gold,false);
   LabelAt(g,Height<850&&a.Length>=22?line(16)+" · "+line(18):"本排复核  ·  "+line(13),20,507,w,15,Color.White,false);
   LabelAt(g,Pick(line(25),line(14)),20,569,w,14,Brand.Red,true);
   return;
  }
  LabelAt(g,line(10),20,392,w,16,Mint,true);
  for(int i=0;i<3;i++)LabelAt(g,line(11+i),20,427+i*33,w,15,i==0?gold:Color.White,false);
  LabelAt(g,Height<850&&a.Length>=22?line(16)+" · "+line(18):"资料选看  ·  接近时优先核对领先者的祝福",20,530,w,14,Muted,false);
  LabelAt(g,line(14)==""?StopKey+"    停止建议":line(14),20,569,w,14,line(14)==""?Muted:Mint,false);
 }
 public static Rectangle Place(Rectangle game,Rectangle work,Rectangle client,bool preferLeft=false,bool simple=false){
  const int gap=12,w=412;
  int h=simple?ShortHeight:(work.Height>=850?850:604);
  int y=Math.Max(work.Top,Math.Min(client.Top+(client.Height-h)/2,work.Bottom-h));
  if(work.Height>=h){
   if(preferLeft&&game.Left-work.Left>=w+gap)return new Rectangle(game.Left-gap-w,y,w,h);
   if(work.Right-game.Right>=w+gap)return new Rectangle(game.Right+gap,y,w,h);
   if(game.Left-work.Left>=w+gap)return new Rectangle(game.Left-gap-w,y,w,h);
  }
  h=simple?ShortHeight:604;
  int cx=Math.Max(work.Left,Math.Min(client.Left+(client.Width-w)/2,work.Right-w));
  if(work.Bottom-game.Bottom>=h+gap)return new Rectangle(cx,game.Bottom+gap,w,h);
  if(game.Top-work.Top>=h+gap)return new Rectangle(cx,game.Top-gap-h,w,h);
  int x=client.Left+(client.Width-320)/2;
  if(game.Top-work.Top>=86)return new Rectangle(x,game.Top-86,320,74);
  if(work.Bottom-game.Bottom>=86)return new Rectangle(x,game.Bottom+12,320,74);
  return new Rectangle(x,client.Top+2,320,74);
 }

}
class Desk:Form{
 [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out Rectangle r);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint m,uint key);
 [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
 Hud hud=new Hud(); KnowledgeHud knowledge=new KnowledgeHud(); Timer tick=new Timer(); Label status;bool hot,knowledgeHot,showKnowledge;string shortcut="Ctrl + Alt + F10";
 Button ActionButton(string s,int x,int y,int width,Action act){var b=new Button{Text=s,Bounds=new Rectangle(x,y,width,38),FlatStyle=FlatStyle.Flat,BackColor=Color.FromArgb(51,55,62),ForeColor=Color.White};b.FlatAppearance.BorderSize=0;b.Cursor=Cursors.Hand;b.Click+=(a,e)=>act();Controls.Add(b);return b;}
 #if PORTABLE
 static readonly string app=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"app");
 const string PythonPath=@"..\runtime\python.exe";
#else
 static readonly string app=AppDomain.CurrentDomain.BaseDirectory;
 const string PythonPath=@"..\work\venv\Scripts\python.exe";
#endif
 Options prefs=new Options();
 ReviewTrail review=new ReviewTrail();
 bool markerHot;
 Button config;
 Label modeLabel;

 const int W=568,H=374;
 protected override void OnPaint(PaintEventArgs e){
  base.OnPaint(e);
  var g=e.Graphics;
  Brand.Box(g,Brand.Key,0,0,W,3);
  Brand.Mark(g,23,22,56);
  Brand.Type(g,"巫数先知",92,16,210,27,Brand.White,true);
  Brand.Type(g,"W U S H U   O R A C L E",94,54,250,12,Brand.Dim,true,true);
  Brand.Stripes(g,326,43,5,Brand.Line);
  Brand.Type(g,"LITE",384,35,67,15,Brand.Key,true,true);
  Brand.Box(g,Brand.Tile,24,98,520,145);
  Brand.Box(g,Brand.Key,24,98,3,25);
  Brand.Type(g,"实时建议",44,112,140,18,Brand.White,true);
  Brand.Box(g,Brand.Line,24,311,520,1);
  Brand.Type(g,"复盘只记本机文字，不保存图片和视频  ·  Ctrl + Alt + M 标记",25,340,485,13,Brand.Dim);
 }
 Label Txt(string s,int x,int y,int w,Color back,Color fore,int size=14){
  var l=new Label{Text=s,Bounds=new Rectangle(x,y,w,26),AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft,BackColor=back,ForeColor=fore,Font=new Font("Microsoft YaHei UI",size,FontStyle.Regular,GraphicsUnit.Pixel)};Controls.Add(l);return l;
 }
 void RefreshMode(){
  modeLabel.Text=new[]{"●  本地规则","●  Ollama 本地模型","●  API  ·  按服务商计费"}[prefs.Mode];
  hud.Opacity=prefs.Alpha/100.0;
 }
 void Demo(){
  if(live){MessageBox.Show("请先停止实时建议。");return;}
  using(var f=new Form()){
   int dh=prefs.Full?850:Hud.ShortHeight;
   f.Text="巫数先知  /  演示数据";f.BackColor=Brand.Ink;f.ClientSize=new Size(840,Math.Min(dh,Screen.FromControl(this).WorkingArea.Height-55));f.StartPosition=FormStartPosition.CenterParent;
   f.AutoScroll=true;f.MaximizeBox=false;f.FormBorderStyle=FormBorderStyle.FixedDialog;
   foreach(string name in new[]{"battle","market"}){
    var path=Path.Combine(app,name+".demo");
    if(!File.Exists(path)){MessageBox.Show("缺少演示文件 "+name+".demo");return;}
    var picture=new PictureBox{Bounds=new Rectangle(name=="battle"?0:428,0,412,dh)};
    using(var p=new Hud{Expanded=true,Size=new Size(412,dh)}){
     p.Text=File.ReadAllText(path).Trim().Replace('|','\n');
     var image=new Bitmap(412,dh);
     p.DrawToBitmap(image,new Rectangle(0,0,412,dh));
     picture.Image=image;picture.Disposed+=(s,e)=>image.Dispose();
    }
    f.Controls.Add(picture);
   }
   f.ShowDialog(this);
  }
 }
 void LayoutMain(){
  Text="巫数先知    /    Wushu Oracle Lite";Font=new Font("Microsoft YaHei UI",14,FontStyle.Regular,GraphicsUnit.Pixel);ClientSize=new Size(W,H);FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;BackColor=Brand.Ink;ForeColor=Brand.White;DoubleBuffered=true;
  Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
  config=ActionButton("设置",463,30,81,()=>{prefs.Setup(this);RefreshMode();});
  modeLabel=Txt("",315,114,209,Brand.Tile,Brand.Green);
  modeLabel.TextAlign=ContentAlignment.MiddleRight;
  status=Txt("就绪   ·   16:9 窗口，切换到其他应用也能继续识别",44,144,480,Brand.Tile,Brand.Dim);
  liveButton=ActionButton("开启实时建议   ›",44,180,480,46,ToggleLive);
  liveButton.BackColor=Brand.Key;liveButton.ForeColor=Brand.Ink;
  liveButton.Font=new Font("Microsoft YaHei UI",17,FontStyle.Bold,GraphicsUnit.Pixel);
  ActionButton("祝福与牌库",24,257,140,OpenSettings);
  ActionButton("祝福速查",174,257,120,()=>Process.Start(Path.Combine(app,"55项祝福说明.html")));
  ActionButton("对局复盘",304,257,132,OpenReview).ForeColor=Brand.Key;
  ActionButton("演示",446,257,98,Demo);
  RefreshMode();
 }
 Button ActionButton(string s,int x,int y,int width,int height,Action act){var b=ActionButton(s,x,y,width,act);b.Height=height;return b;}

 public Desk(){
 LayoutMain();
 Shown+=(s,e)=>QuickGuide.Open(this,true);
 Shown+=(s,e)=>{hot=RegisterHotKey(Handle,1,0x4003,0x79);if(!hot){hot=RegisterHotKey(Handle,1,0x4003,0x78);shortcut=hot?"Ctrl + Alt + F9":"面板";}hud.StopKey=shortcut;Txt(hot?shortcut+"    停止建议":"快捷键被占用，请用面板停止",25,315,470,Brand.Ink,Brand.White,13);};
 FormClosed+=(s,e)=>{EndLive();ClearSession();if(hot)UnregisterHotKey(Handle,1);if(knowledgeHot)UnregisterHotKey(Handle,3);knowledge.Close();hud.Close();prefs.Dispose();};
 tick.Interval=1000;tick.Tick+=(s,e)=>{try{if(live)LiveStep();}catch(Exception ex){review.Write("异常","采集异常 "+ex.GetType().Name,true);Stop("已暂停  ·  "+ex.Message);}};
 }
 protected override void WndProc(ref Message m){if(m.Msg==0x312){
   if(m.WParam.ToInt32()==2){
    if(hud.CanToggle&&hud.Expanded&&hud.Text.Contains("\n商店\n")&&hud.Text.Split('\n').Length>24){hud.More=!hud.More;hud.Invalidate();}
   }else if(m.WParam.ToInt32()==1)Stop("已停止");
   else if(m.WParam.ToInt32()==4&&live&&markerHot){
    bool saved=review.Write("标记","手动标记",true);
    hud.Marker(saved?"已标记复盘":"标记保存失败");
    status.Text=saved?"已标记本次画面":"标记失败，请检查对局日志目录";
   }
   else if(m.WParam.ToInt32()==3&&live){showKnowledge=!showKnowledge;UpdateKnowledge();}
  }base.WndProc(ref m);}
 void Stop(string msg){EndLive();status.Text=msg;}
 [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int width,int height,uint flags);
 bool HudVisible(){return hud.IsHandleCreated&&IsWindowVisible(hud.Handle);}
 void HideHud(){review.Shown=0;if(knowledge.Visible)knowledge.Hide();if(HudVisible())SetWindowPos(hud.Handle,IntPtr.Zero,0,0,0,0,0x97);}
 void ShowHud(Point pt,string s){
  if(HudVisible()&&hud.Location==pt&&hud.Text==s)return;
  hud.Text=s;
  if(!HudVisible()||hud.Location!=pt)SetWindowPos(hud.Handle,new IntPtr(-1),pt.X,pt.Y,hud.Width,hud.Height,0x50);
  hud.Invalidate();
 }
 string StatusFile(){return Path.Combine(app, @"..\work", "status-"+sessionId+".json");}
 void UpdateKnowledge(){
  if(!live||!showKnowledge||!HudVisible()){
   if(knowledge.Visible)knowledge.Hide();
   return;
  }
  knowledge.RefreshStatus(StatusFile());
  var anchor=hud.Bounds;
  var target=knowledge.Position(anchor,Screen.FromRectangle(anchor).WorkingArea);
  if(knowledge.Bounds!=target)knowledge.Bounds=target;
  if(!knowledge.Visible)knowledge.Show();
 }
 readonly GameWindow gameWindow=new GameWindow("Endfield");
 Button liveButton;
 bool live,busy;
 Process reader;
 string prior="";
 DateTime lastAccepted;
 string lastAction="";
 int generation;
 DateTime sent;
 string sessionId=Guid.NewGuid().ToString("N");
 Process settings;
 bool CheckRuntime(){
  if(File.Exists(Path.Combine(app,PythonPath)))return true;
  MessageBox.Show(this,"缺少运行文件，请完整解压后再启动。","文件不完整");return false;
 }
 void OpenReview(){
  if(!CheckRuntime())return;
  try{
   var info=new ProcessStartInfo(Path.GetFullPath(Path.Combine(app,PythonPath)),"-B -X utf8 review_view.py"){
    WorkingDirectory=app,UseShellExecute=false,CreateNoWindow=true};
   using(var p=Process.Start(info)){}
  }catch{MessageBox.Show(this,"复盘窗口启动失败，请检查程序是否完整解压。");}
 }
 void OpenSettings(){
  if(!CheckRuntime())return;
  if(settings!=null&&!settings.HasExited){
   try{File.WriteAllText(Path.Combine(app,@"..\work","window-"+sessionId+".json"),"1");}catch(IOException){}
   return;
  }
  try{
   var info=new ProcessStartInfo(Path.GetFullPath(Path.Combine(app,PythonPath)),"-B -X utf8 settings.py --session "+sessionId){
    WorkingDirectory=app,UseShellExecute=false,CreateNoWindow=true};
   File.WriteAllText(Path.Combine(app,@"..\work","window-"+sessionId+".json"),"0");
   info.Arguments+=" --managed";
   settings=Process.Start(info);
  }catch(Exception e){MessageBox.Show(e.Message);}
 }
 void ClearSession(){
  if(settings!=null){
   try{if(!settings.HasExited)settings.CloseMainWindow();}catch{}
   settings.Dispose();settings=null;
  }
  foreach(string prefix in new[]{"window-","edit-","status-"}){
   try{File.Delete(Path.Combine(app,@"..\work",prefix+sessionId+".json"));}catch{}
  }
  sessionId=Guid.NewGuid().ToString("N");
 }
 void EndLive(){
  bool wasLive=live;
  if(markerHot)UnregisterHotKey(Handle,4);markerHot=false;
  if(review.Enabled)review.Write("系统",wasLive?"停止实时建议":"未能启动");
  review=new ReviewTrail();
  if(hud.CanToggle)UnregisterHotKey(Handle,2);hud.CanToggle=false;hud.More=false;
  live=false;config.Enabled=true;generation++;busy=false;prior="";frameBytes=null;gameWindow.Dispose();
  tick.Stop();liveButton.Text="开启实时建议   ›";
  if(knowledgeHot){UnregisterHotKey(Handle,3);knowledgeHot=false;}knowledge.Hide();
  HideHud();hud.Expanded=false;hud.Size=new Size(240,54);
  if(reader!=null){
   try{
    if(!reader.HasExited){
     reader.StandardInput.Close();
     if(!reader.WaitForExit(350))reader.Kill();
    }
   }catch{try{if(!reader.HasExited)reader.Kill();}catch{}}
   reader.Dispose();reader=null;
  }
  if(wasLive)ClearSession();
 }
 void ToggleLive(){
  if(live){Stop("实时建议已关闭");return;}
  if(!CheckRuntime())return;
  Stop("准备中");
  try{
   var info=new ProcessStartInfo(Path.GetFullPath(Path.Combine(app,PythonPath)),"-B -X utf8 -u live.py --panel --coach --strategy --build-ui --bgr --session "+sessionId+(prefs.Mode!=0?" --qwen":"")){WorkingDirectory=app,UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,StandardOutputEncoding=System.Text.Encoding.UTF8};
   review.Start(Path.GetFullPath(Path.Combine(app,"..","对局日志")),info);
   prefs.Apply(info);reader=Process.Start(info);
   markerHot=review.Enabled&&RegisterHotKey(Handle,4,0x4003,0x4D);
   if(review.Enabled&&!markerHot)review.Write("系统","标记快捷键已被占用",true);
   hud.CanToggle=!prefs.Full&&RegisterHotKey(Handle,2,0x4003,0x47);
   live=true;config.Enabled=false;liveButton.Text="停止建议";tick.Interval=125;tick.Start();
   knowledgeHot=RegisterHotKey(Handle,3,0x4003,0x4B);
   knowledge.Hot=knowledgeHot;showKnowledge=true;knowledge.Opacity=hud.Opacity;
   hud.Size=new Size(300,74);var readyHandle=hud.Handle;status.Text="等待游戏窗口，切换应用可继续识别";
   if(review.Enabled&&!markerHot)hud.Marker("标记键被占用");
   WindowState=FormWindowState.Minimized;
  }catch(Exception e){review.Write("异常","启动失败 "+e.GetType().Name,true);Stop("启动失败 "+e.Message);}
 }
 static string CompactAdvice(string answer){
  var a=answer.Split('|');
  if(a.Length>=15&&a[3]=="商店")return a[1]+"|"+(a.Length>25&&a[25]!=""?a[25]:a[2])+"|"+(a[12]!=a[1]?a[12]:a[11]);
  if(a.Length>=22&&a[0].StartsWith("未识别"))return a[0]+"|"+a[16]+"|"+a[21];
  if(a.Length>=4&&(a[3].StartsWith("对战")||a[3].StartsWith("发牌预判"))&&a[2].Contains("  /  ")){
   var parts=a[2].Split(new[]{"  /  "},StringSplitOptions.None);
   return a[0]+"|"+a[1]+"|"+parts[0].Split(new[]{"  "},StringSplitOptions.RemoveEmptyEntries).FirstOrDefault(x=>x.Contains("%")||x.Contains("未知"))+"  "+parts[1];
  }
  return string.Join("|",a.Take(3));
 }
 // One fixed-size BGR frame per request. No BMP encoder or text conversion.
 byte[] frameBytes;
 internal static void SendFrame(Bitmap source,Stream stream,byte[] buffer){
  if(source.Width!=1280||source.Height!=720||source.PixelFormat!=PixelFormat.Format24bppRgb){
   using(var scaled=new Bitmap(1280,720,PixelFormat.Format24bppRgb)){
    using(var g=Graphics.FromImage(scaled))g.DrawImage(source,new Rectangle(0,0,1280,720));
    SendFrame(scaled,stream,buffer);
   }
   return;
  }
  var data=source.LockBits(new Rectangle(0,0,1280,720),ImageLockMode.ReadOnly,PixelFormat.Format24bppRgb);
  try{
   if(data.Stride==3840)Marshal.Copy(data.Scan0,buffer,0,buffer.Length);
   else for(int y=0;y<720;y++)Marshal.Copy(IntPtr.Add(data.Scan0,y*data.Stride),buffer,y*3840,3840);
  }finally{source.UnlockBits(data);}
  stream.Write(buffer,0,buffer.Length);
  stream.Flush();
 }
 internal static string DecisionKey(string answer){
  var a=answer.Split('|');
  if(a.Length<15)return answer;
  // Check the shelf, not Qwen's asynchronous tie-breaker or status.
  if(a[3]=="商店")return a[0]+"|"+string.Join("|",a.Skip(5).Take(5));
  if(a[3].StartsWith("对战")||a[3].StartsWith("发牌预判"))return string.Join("|",a.Take(2));
  return a[0];
 }
 void LiveStep(){
  IntPtr w;Rectangle r;
  if(reader.HasExited){review.Write("异常","识别进程退出 "+reader.ExitCode,true);Stop("识别进程已退出");return;}
  if(!gameWindow.Find(out w,out r)){review.Capture(gameWindow.Status,true);prior="";HideHud();tick.Interval=240;status.Text=gameWindow.Status;return;}
  if(busy){if((DateTime.UtcNow-sent).TotalMilliseconds>450){review.Result("等待识别超时，隐藏建议",(int)(DateTime.UtcNow-sent).TotalMilliseconds,true);HideHud();prior="";}if((DateTime.UtcNow-sent).TotalSeconds>5){review.Write("异常","等待识别超过5秒，已停止",true);Stop("识别超时，请重新启动建议");}return;}
  Rectangle wr;
  var outer=GetWindowRect(w,out wr)?Rectangle.FromLTRB(wr.Left,wr.Top,wr.Width,wr.Height):r;
  var target=Hud.Place(outer,Screen.FromHandle(w).WorkingArea,r,prefs.PreferLeft,!prefs.Full);
  var work=Screen.FromHandle(w).WorkingArea;
  knowledge.FitHeight(work.Height-target.Height-8);
  if(showKnowledge&&target.Width==412&&target.Height+knowledge.Height+8<=work.Height){
   // Stack the two panels in the same side margin, away from the table.
   if(target.Left>=outer.Right || target.Right<=outer.Left)
    target.Y=Math.Max(work.Top,Math.Min(target.Y,work.Bottom-target.Height-knowledge.Height-8));
  }
  var pos=target.Location;
  if(hud.Bounds!=target){
   HideHud();hud.Expanded=target.Height>100;hud.Size=target.Size;
  }
  var frame=gameWindow.Grab(w,r,hud.Handle,HudVisible()?hud.Bounds:Rectangle.Empty);
  if(frame==null){
   review.Capture(gameWindow.Status??"未取得画面",true);status.Text=gameWindow.Status;tick.Interval=125;
   if((DateTime.UtcNow-lastAccepted).TotalMilliseconds>1200){prior="";HideHud();}
   return;
  }
  IntPtr check;Rectangle bounds;
  if(!gameWindow.Find(out check,out bounds)||check!=w||bounds!=r){
   review.Capture("采集时窗口变化，丢弃画面",true);frame.Dispose();prior="";HideHud();return;
  }
  review.Frame++;
  review.Capture((gameWindow.Background?"后台 · ":"前台 · ")+gameWindow.Channel+" · "+r.Width+"×"+r.Height);
  var proc=reader;var token=generation;
  var pixels=frameBytes??(frameBytes=new byte[1280*720*3]);
  busy=true;sent=DateTime.UtcNow;
  System.Threading.ThreadPool.QueueUserWorkItem(delegate{
   string answer=null;
   try{
    using(frame){
     SendFrame(frame,proc.StandardInput.BaseStream,pixels);
    }
    answer=proc.StandardOutput.ReadLine();
   }catch{}
   try{BeginInvoke((Action)delegate{
    if(!live||token!=generation)return;
    busy=false;
    if(answer==null){review.Write("异常","识别服务已断开",true);Stop("识别服务已断开");return;}
    IntPtr now;Rectangle rect;
    int elapsed=(int)(DateTime.UtcNow-sent).TotalMilliseconds;
    if(!gameWindow.Find(out now,out rect)||now!=w||rect!=r||elapsed>450){
     review.Result(elapsed>450?"识别超时，未显示":"窗口已变化，未显示",elapsed,true);
     prior="";HideHud();return;
    }
    answer=answer.Replace("Ctrl + Alt + F10",shortcut);
    var key=DecisionKey(answer);
    bool stable=key.Length>0&&key==prior;
    var fields=answer.Split('|');
    bool shop=fields.Length>=15&&fields[3]=="商店";
    bool battle=fields.Length>=15&&(fields[3].StartsWith("对战")||fields[3].StartsWith("发牌预判"));
    bool unclear=answer.StartsWith("未识别")||answer.StartsWith("点数未读全")||answer.StartsWith("识别异常");
    int delay=stable?(shop?95:125):60;
    if(tick.Interval!=delay)tick.Interval=delay;
    // Keep the surface in place through animations. Never retain a changed
    // shelf's old buy decision while waiting for a second frame.
    var age=(DateTime.UtcNow-lastAccepted).TotalMilliseconds;
    bool accept=shop||stable||(!unclear&&(!battle||fields[0]==lastAction));
    if(unclear&&age<180&&HudVisible())accept=false;
    if(accept){
     if(battle)hud.More=false;
     lastAccepted=DateTime.UtcNow;lastAction=fields[0];
     ShowHud(pos,(hud.Expanded?answer:CompactAdvice(answer)).Replace('|','\n'));
    }else if(!HudVisible()||age>180||lastAction.StartsWith("商店")){
     string hold="正在核对画面…\n请稍候";
     if(hud.Expanded&&fields.Length>=22)hold+=new string('\n',14)+string.Join("\n",fields.Skip(15));
     review.Shown=0;ShowHud(pos,hold);
    }
    review.Result(accept?"已显示":review.Shown==0?"等待画面稳定":"保留上次建议",elapsed);
    UpdateKnowledge();
    prior=key;status.Text=(gameWindow.Background?"后台识别 · ":"")+(answer.Length==0?"等待商店或抽牌界面":answer.Split('|')[0]);
   });}catch(InvalidOperationException){}
  });
 }

 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern bool ShowWindowAsync(IntPtr h,int command);
 [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
 static void RestoreExisting(){
  using(var self=Process.GetCurrentProcess()){
   for(int i=0;i<30;i++){
    foreach(var other in Process.GetProcessesByName(self.ProcessName)){
     using(other){
      if(other.Id==self.Id)continue;
      try{
       if(other.SessionId!=self.SessionId||!String.Equals(other.MainModule.FileName,self.MainModule.FileName,StringComparison.OrdinalIgnoreCase))continue;
       var h=other.MainWindowHandle;
       if(h==IntPtr.Zero)continue;
       if(IsIconic(h))ShowWindowAsync(h,9);
       SetForegroundWindow(h);
       return;
      }catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}
     }
    }
    System.Threading.Thread.Sleep(50);
   }
  }
 }
 [STAThread]static void Main(string[] args){SetProcessDPIAware();Application.EnableVisualStyles();
 bool own;using(var m=new System.Threading.Mutex(true,"WushuObserverLiteV1",out own)){if(own){
 if(!File.Exists(Path.Combine(app,"live.py")) || !File.Exists(Path.Combine(app,PythonPath))){MessageBox.Show("请用 Start.cmd 初始化源码环境，或完整解压便携版。");return;}
 try{Directory.CreateDirectory(Path.Combine(app,"..","work"));}catch(Exception){MessageBox.Show("请使用可写目录。");return;}
 Application.Run(new Desk());}else RestoreExisting();}}
}
