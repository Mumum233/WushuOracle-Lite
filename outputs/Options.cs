using System;
using System.Drawing;
using System.Windows.Forms;
using System.IO;

class Options:Form{
 public int Mode;
 public string Model="",Endpoint="",Token="",LocalModel="qwen3.5:9b-q4_K_M",LocalUrl="http://127.0.0.1:11434";
 public bool PreferLeft; public int Alpha=96;
 RadioButton[] modes=new RadioButton[3];
 TextBox address,model,password;
 Label note;
 CheckBox side,full; public bool Full;
 TrackBar opacity;
 int current;
 string file=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"preferences.ini");
 void Caption(string name,int y){Controls.Add(new Label{Text=name,Bounds=new Rectangle(25,y,108,32),ForeColor=Brand.Dim});}
 TextBox Input(string name,int y){
  Caption(name,y);
  var b=new TextBox{Bounds=new Rectangle(140,y-2,362,30),BackColor=Brand.Tile,ForeColor=Brand.White,BorderStyle=BorderStyle.FixedSingle};Controls.Add(b);return b;
 }
 const string DeepUrl="https://api.deepseek.com";
 readonly string keyFile=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"WushuOracle","DeepSeek.bin");
 public Options(){
  Text="巫数先知  /  偏好设置";ClientSize=new Size(530,535);BackColor=Brand.Ink;ForeColor=Brand.White;Font=new Font("Microsoft YaHei UI",11);
  FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=MinimizeBox=false;StartPosition=FormStartPosition.CenterParent;

  try{
   var lines=File.ReadAllLines(file);if(lines.Length==6){
    LocalUrl=lines[0];LocalModel=lines[1];PreferLeft=lines[2]=="1";Alpha=Math.Max(65,Math.Min(100,int.Parse(lines[3])));Mode=lines[4]=="1"?1:0;Full=lines[5]=="full";
   }
  }catch{}
  if(File.Exists(keyFile))try{
   var bytes=System.Security.Cryptography.ProtectedData.Unprotect(File.ReadAllBytes(keyFile),null,System.Security.Cryptography.DataProtectionScope.CurrentUser);
   Token=System.Text.Encoding.UTF8.GetString(bytes);
   Endpoint=DeepUrl;Model="deepseek-flash";Mode=2;
  }catch{MessageBox.Show("无法读取 DeepSeek 密钥，请在设置中重新填写。");}
  Caption("分析方式",26);
  int i=0;
  foreach(string n in new[]{"本地规则","Ollama","API"}){
   int id=i;
   modes[i]=new RadioButton{Text=n,Bounds=new Rectangle(140+i*125,20,118,32),ForeColor=Brand.Key};Controls.Add(modes[i]);
   modes[i].CheckedChanged+=(s,e)=>{if(modes[id].Checked)Switch(id);};i++;
  }
  address=Input("服务地址",78);model=Input("模型名称",125);password=Input("API Key",172);password.UseSystemPasswordChar=true;
  note=new Label{Bounds=new Rectangle(25,215,480,68),ForeColor=Brand.Key};Controls.Add(note);
  Caption("悬浮窗",296);
  side=new CheckBox{Text="优先放左侧，空间不足时自动换边",Bounds=new Rectangle(140,290,368,34)};Controls.Add(side);
  Caption("不透明度",345);
  opacity=new TrackBar{Minimum=65,Maximum=100,TickFrequency=5,Bounds=new Rectangle(135,340,364,50)};Controls.Add(opacity);
  full=new CheckBox{Text="显示完整面板（对手明细、祝福和构筑）",Bounds=new Rectangle(25,383,483,32)};Controls.Add(full);
  var ok=new Button{Text="保存设置",FlatStyle=FlatStyle.Flat,ForeColor=Brand.Ink,BackColor=Brand.Key,Bounds=new Rectangle(351,422,151,44)};
  ok.FlatAppearance.BorderSize=0;ok.Click+=(s,e)=>SaveMode();Controls.Add(ok);
  Controls.Add(new Label{Text="DeepSeek 密钥加密保存，切换模式保存后清除",Bounds=new Rectangle(25,432,325,35),ForeColor=Brand.Dim});
  var help=new Button{Text="重看使用教程",FlatStyle=FlatStyle.Flat,BackColor=Brand.Tile,Bounds=new Rectangle(25,482,151,37)};
  help.FlatAppearance.BorderSize=0;help.Click+=(s,e)=>QuickGuide.Open(this,false);Controls.Add(help);
  FormClosing+=(s,e)=>{if(DialogResult!=DialogResult.OK)DialogResult=DialogResult.Cancel;};
 }
 string[] urls=new string[3],models=new string[3];
 void Switch(int id){
  if(current>=0){urls[current]=address.Text;models[current]=model.Text;}
  current=id;address.Text=urls[id];model.Text=models[id];address.Enabled=model.Enabled=id!=0;password.Enabled=id==2;
  note.Text=new[]{"不需要 AI 或联网。使用本地规则给出抽牌、购物和构筑建议。","填写本机 Ollama 地址和已安装的模型名。模型离线时自动使用本地规则。","填兼容 Chat Completions 的地址（含 /v1）。开启建议后会自动发送牌局数据，不发截图。服务商可能按次收费。"}[id];
 }
 public void Setup(Form owner){
  current=-1;urls=new[]{"",LocalUrl,Endpoint};models=new[]{"",LocalModel,Model};
  password.Text=Token;full.Checked=Full;side.Checked=PreferLeft;opacity.Value=Alpha;
  if(modes[Mode].Checked)Switch(Mode);else modes[Mode].Checked=true;
  ShowDialog(owner);password.Clear();
 }
 void SaveMode(){
  string url=address.Text.Trim().TrimEnd('/'),name=model.Text.Trim();Uri u;
  if(current!=0&&(!Uri.TryCreate(url,UriKind.Absolute,out u)||u.UserInfo!=""||u.Query!=""||u.Fragment!=""||name==""||
    (u.Scheme!="https"&&!(u.IsLoopback&&u.Scheme=="http"))||(current==1&&!u.IsLoopback))){
   MessageBox.Show(this,"请检查服务地址和模型名。远程地址须使用 HTTPS，本地 Ollama 仅连接本机。");return;
  }
  try{
   if(current==2 && url!=DeepUrl && Token!="" && password.Text.Trim()==Token && Endpoint==DeepUrl){
    MessageBox.Show(this,"更换服务地址时请更换密钥。");return;
   }
   if(current==2 && url==DeepUrl && name=="deepseek-flash" && password.Text.Trim()!=""){
    var bytes=System.Text.Encoding.UTF8.GetBytes(password.Text.Trim());
    Directory.CreateDirectory(Path.GetDirectoryName(keyFile));
    File.WriteAllBytes(keyFile,System.Security.Cryptography.ProtectedData.Protect(bytes,null,System.Security.Cryptography.DataProtectionScope.CurrentUser));
   }else if(File.Exists(keyFile))File.Delete(keyFile);
  }catch{MessageBox.Show(this,"密钥保存失败。");return;}
  if(current==1){LocalUrl=url;LocalModel=name;}
  if(current==2){Endpoint=url;Model=name;Token=password.Text.Trim();}else Token="";
  Mode=current;Full=full.Checked;PreferLeft=side.Checked;Alpha=opacity.Value;
  try{File.WriteAllLines(file,new[]{LocalUrl,LocalModel,PreferLeft?"1":"0",Alpha.ToString(),Mode==1?"1":"0",Full?"full":""});}catch{MessageBox.Show(this,"设置仅在本次启动有效。");}
  DialogResult=DialogResult.OK;Hide();
 }
 public void Apply(System.Diagnostics.ProcessStartInfo info){
  if(Mode==0)return;
  info.EnvironmentVariables["ORACLE_MODE"]=Mode==2?"api":"local";
  info.EnvironmentVariables["ORACLE_URL"]=Mode==2?Endpoint:LocalUrl;
  info.EnvironmentVariables["ORACLE_MODEL"]=Mode==2?Model:LocalModel;
  if(Mode==2)info.EnvironmentVariables["ORACLE_TOKEN"]=Token;
 }
}


class QuickGuide:Form{
 static string Marker {get{return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"WushuOracle","guide.seen");}}
 public static void Open(Form owner,bool first){
  if(first&&File.Exists(Marker))return;
  using(var f=new QuickGuide())f.ShowDialog(owner);
  try{Directory.CreateDirectory(Path.GetDirectoryName(Marker));File.WriteAllText(Marker,"1");}
  catch(IOException){}catch(UnauthorizedAccessException){}
 }
 void TextAt(string text,int x,int y,int w,int h,int size,Color color,bool bold){
  Controls.Add(new Label{Bounds=new Rectangle(x,y,w,h),Text=text,ForeColor=color,Font=new Font("Microsoft YaHei UI",size,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel)});
 }
 void Step(int i,string title,string note){
  int y=89+i*87;
  TextAt("0"+(i+1),27,y,42,32,18,Brand.Key,true);
  TextAt(title,76,y,460,28,17,Brand.White,true);
  TextAt(note,76,y+30,464,54,15,Brand.Dim,false);
 }
 public QuickGuide(){
  Text="巫数先知   /   使用教程";ClientSize=new Size(556,448);BackColor=Brand.Ink;
  FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=MinimizeBox=false;StartPosition=FormStartPosition.CenterParent;
  TextAt("第一局，先看这三处",25,22,490,48,25,Brand.White,true);
  Step(0,"先给侧栏留点位置","游戏用 16∶9 窗口，旁边留约 430 像素。安装窗口采集组件后可后台识别，游戏最小化时暂停，恢复后自动继续。Ctrl + Alt + K 可显示或隐藏识别器已知资料。");
  Step(1,"进商店，先看买什么，再看避开什么","金色代表已拥有，灰色代表待补。精简侧栏按 Ctrl + Alt + G 切换备选。购买后等价格更新再看下一件。");
  Step(2,"摸牌前，打开一次自己的牌库","换牌后再打开一次，更新剩余牌估算。祝福或花色识别有误时，可在「祝福与牌库」校正。");
  TextAt("关闭后不再自动弹出，可在设置里重看。",26,349,501,30,14,Brand.Dim,false);
  var skip=new Button{Text="跳过",Bounds=new Rectangle(26,385,105,41),DialogResult=DialogResult.Cancel,FlatStyle=FlatStyle.Flat,ForeColor=Brand.White,BackColor=Brand.Tile};
  var ok=new Button{Text="知道了",Bounds=new Rectangle(385,385,144,41),DialogResult=DialogResult.OK,FlatStyle=FlatStyle.Flat,ForeColor=Brand.Ink,BackColor=Brand.Key};
  foreach(var b in new[]{skip,ok}){b.FlatAppearance.BorderSize=0;b.Font=new Font("Microsoft YaHei UI",15,FontStyle.Bold,GraphicsUnit.Pixel);Controls.Add(b);}
  AcceptButton=ok;CancelButton=skip;
 }
}
