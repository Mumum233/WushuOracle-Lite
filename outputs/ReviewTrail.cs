using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Globalization;
using System.Web.Script.Serialization;

// Independent from the recognizer: when the pipe stalls we still know
// which frame was submitted, which was displayed, and why capture stopped.
sealed class ReviewTrail {
 string dir;
 int index,size;
 public int Frame,Shown;
 DateTime lastSample;
 string capture="",panel="";
 static readonly Encoding Utf8=new UTF8Encoding(false);
 public bool Enabled { get {return dir!=null;} }

 public void Start(string root,System.Diagnostics.ProcessStartInfo info) {
  info.EnvironmentVariables["WUSHU_REVIEW"]="off";
  try {
   if(File.Exists(Path.Combine(root,"关闭记录.flag")))return;
   Directory.CreateDirectory(root);
   if((File.GetAttributes(root)&FileAttributes.ReparsePoint)!=0)return;
   string id=DateTime.Now.ToString("yyyyMMdd-HHmmss-",CultureInfo.InvariantCulture)+Guid.NewGuid().ToString("N").Substring(0,8);
   dir=Path.Combine(root,id);
   Directory.CreateDirectory(dir);
   if((File.GetAttributes(dir)&FileAttributes.ReparsePoint)!=0){dir=null;return;}
   info.EnvironmentVariables["WUSHU_REVIEW"]=id;
   Write("系统","开启实时建议");
  }catch{dir=null;}
 }
 public void Capture(string state,bool problem=false){
  if(state==capture)return;
  capture=state;
  Write("采集",state,problem);
 }
 public void Result(string state,int ms,bool problem=false){
  if(state=="已显示")Shown=Frame;
  if(panel==state && (DateTime.UtcNow-lastSample).TotalSeconds<15)return;
  panel=state;lastSample=DateTime.UtcNow;
  Write("显示",state,problem,ms);
 }
 public bool Write(string kind,string note,bool problem=false,int elapsed=-1){
  if(!Enabled)return false;
  try {
   var row=new Dictionary<string,object>();
   row["时间"]=DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss.fff",CultureInfo.InvariantCulture);
   row["帧"]=Frame;row["已显示帧"]=Shown;row["页面"]=kind;row["摘要"]=note;
   row["疑点"]=problem?new[]{note}:new string[0];
   if(elapsed>=0)row["往返毫秒"]=elapsed;
   var line=new JavaScriptSerializer().Serialize(row)+"\n";
   if(size+Utf8.GetByteCount(line)>524288){size=0;index=1-index;}
   var path=Path.Combine(dir,"采集-"+index+".jsonl");
   if(File.Exists(path)&&(File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)return false;
   if(size==0)File.WriteAllText(path,line,Utf8);
   else File.AppendAllText(path,line,Utf8);
   size+=Utf8.GetByteCount(line);
   return true;
  }catch{return false;}
 }
}
