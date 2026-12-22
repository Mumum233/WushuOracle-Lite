using System;
using System.Collections;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;
using System.Web.Script.Serialization;

sealed class KnowledgeHud : Form {
 readonly JavaScriptSerializer json=new JavaScriptSerializer();
 string statusPath="";
 internal string[] Rows=new string[0], Directions=new string[0];
 readonly string[] deckText=new string[4],deckTitle=new string[4];
 readonly int[] extra=new int[4];
 int natural=353,limit=int.MaxValue;
 internal void FitHeight(int available){
  limit=available;
  int fit=available>=natural*2/3?Math.Min(natural,available):natural;
  if(Height!=fit)Height=fit;
 }
 long stamp=-1;
 internal bool Hot;
 public KnowledgeHud(){
  FormBorderStyle=FormBorderStyle.None;ShowInTaskbar=false;TopMost=true;
  BackColor=Brand.Ink;Size=new Size(412,353);StartPosition=FormStartPosition.Manual;
  DoubleBuffered=true;
 }
 protected override bool ShowWithoutActivation {get{return true;}}
 protected override CreateParams CreateParams {
  get {var p=base.CreateParams;p.ExStyle|=0x080800A0;return p;}
 }
 internal Rectangle Position(Rectangle anchor,Rectangle work){
  const int gap=8;
  int x=anchor.Left,y=anchor.Bottom+gap;
  if(y+Height>work.Bottom && anchor.Top-work.Top>=Height+gap)y=anchor.Top-gap-Height;
  if(y+Height>work.Bottom){
   x=anchor.Right+gap;
   if(x+Width>work.Right)x=anchor.Left-gap-Width;
   y=anchor.Top;
  }
  return new Rectangle(Math.Max(work.Left,Math.Min(x,work.Right-Width)),Math.Max(work.Top,Math.Min(y,work.Bottom-Height)),Width,Height);
 }
 static string[] ReadArray(Dictionary<string,object> data,string key){
  object values;
  if(data==null||!data.TryGetValue(key,out values)||!(values is IEnumerable)||values is string)return new string[0];
  return ((IEnumerable)values).OfType<string>().Take(4).ToArray();
 }
 internal void RefreshStatus(string path){
  try{
   var info=new FileInfo(path);
   long next=info.Exists?info.LastWriteTimeUtc.Ticks:-1;
   if(next==stamp&&path==statusPath)return;
   var data=info.Exists?json.DeserializeObject(File.ReadAllText(path)) as Dictionary<string,object>:null;
   Rows=ReadArray(data,"known");
   Directions=ReadArray(data,"directions");
   Array.Clear(deckText,0,4);Array.Clear(deckTitle,0,4);Array.Clear(extra,0,4);
   object raw;
   if(data!=null&&data.TryGetValue("deckRecords",out raw)&&raw is object[]){
    int i=0;
    foreach(var item in (object[])raw){
     if(++i>=Rows.Length||i>3)break;
     var row=item as Dictionary<string,object>;
     if(row==null||!row.ContainsKey("牌面")||Rows[i].Contains("已淘汰"))continue;
     deckTitle[i]=row["来源"]+" "+row["张数"]+"张";
     deckText[i]=(string)row["牌面"];
     extra[i]=DeckLines(null,i,0)*19;
    }
   }
   natural=353+extra.Sum();FitHeight(limit);
   stamp=next;statusPath=path;Invalidate();
  }catch(IOException){}catch(UnauthorizedAccessException){}catch(ArgumentException){}catch(InvalidOperationException){}
 }
 void Line(Graphics g,string s,Font f,int x,int y,int w,Color color){
  TextRenderer.DrawText(g,s,f,new Rectangle(x,y,w,21),color,
      TextFormatFlags.NoPadding|TextFormatFlags.NoPrefix|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis);
 }
 int DeckLines(Graphics g,int i,int y){
  if(String.IsNullOrEmpty(deckText[i]))return 0;
  using(var f=new Font("Microsoft YaHei UI",13,FontStyle.Regular,GraphicsUnit.Pixel)){
   int x=57,line=0;
   Color color=Brand.White;
   string suit="";
   if(g!=null)Line(g,"牌库",f,19,y,36,Brand.Dim);
   foreach(string value in deckText[i].Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries)){
    string token=value;
    bool group="♠♦♣♥".Contains(token[0]);
    if(group){
     suit=token.Substring(0,1);
     color="♥♦".Contains(token[0])?Color.FromArgb(255,137,162):Brand.White;
     if(x>57)x+=3;
    }
    int width=TextRenderer.MeasureText(token,f,Size.Empty,TextFormatFlags.NoPadding|TextFormatFlags.SingleLine).Width+2;
    if(x+width>394){
     x=57;line++;
     if(!group){token=suit+token;width+=18;}
    }
    if(g!=null)Line(g,token,f,x,y+19*line,width,color);
    x+=width;
   }
   return line+1;
  }
 }
 protected override void OnPaint(PaintEventArgs e){
  if(Height>=natural){PaintRows(e.Graphics);return;}
  using(var bitmap=new Bitmap(Width,natural)){
   using(var canvas=Graphics.FromImage(bitmap))PaintRows(canvas);
   e.Graphics.InterpolationMode=System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
   e.Graphics.DrawImage(bitmap,ClientRectangle);
  }
 }
 void PaintRows(Graphics g){
  g.Clear(Brand.Ink);
  Brand.Box(g,Brand.Key,0,0,Width,3);
  using(var head=new Font("Microsoft YaHei UI",15,FontStyle.Bold,GraphicsUnit.Pixel))
  using(var title=new Font("Microsoft YaHei UI",14,FontStyle.Bold,GraphicsUnit.Pixel))
  using(var normal=new Font("Microsoft YaHei UI",13,FontStyle.Regular,GraphicsUnit.Pixel))
  using(var small=new Font("Microsoft YaHei UI",12,FontStyle.Regular,GraphicsUnit.Pixel)){
   Line(g,"牌桌记录   /   构筑判断",head,16,11,220,Brand.White);
   Line(g,Hot?"Ctrl + Alt + K   隐藏":"流派仅供参考",small,278,13,130,Brand.Dim);
   if(Rows.Length==0)Line(g,"等待识别记录",title,18,55,360,Brand.Dim);
   for(int i=0;i<Rows.Length;i++){
    int y=40+i*77+extra.Take(i).Sum();
    var cells=Rows[i].Split('|').Select(s=>s.Trim()).ToArray();
    string note=i<Directions.Length?Directions[i]:"";
    Brand.Box(g,Brand.Tile,9,y,Width-18,71+extra[i]);
    Brand.Box(g,i==0?Brand.Key:Brand.Line,9,y,3,71+extra[i]);
    Line(g,cells[0],title,19,y+4,45,i==0?Brand.Key:Brand.White);
    Line(g,note,title,65,y+4,330,note.StartsWith("未定")||note=="已淘汰"?Brand.Dim:Brand.Green);
    if(cells.Length<4)continue;
    Line(g,cells[1],cells[1].Length>30?small:normal,19,y+27,deckTitle[i]==null?278:245,Brand.White);
    Line(g,deckTitle[i]??cells[2],small,deckTitle[i]==null?301:267,y+28,deckTitle[i]==null?100:129,Brand.Dim);
    DeckLines(g,i,y+47);
    Line(g,cells[3],cells[3].Length>26?small:normal,19,y+48+extra[i],377,Brand.Dim);
   }
  }
 }
}
