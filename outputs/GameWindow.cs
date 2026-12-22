using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

// One instance per live session. Only bind to the named process's main window.
sealed class GameWindow : IDisposable {
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out int pid);
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h,out Rectangle r);
 [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h,ref Point p);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h,int n);
 [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out Rectangle r);

 readonly string name;
 int pid;
 IntPtr window;
 long verifyAt;
 readonly WindowFrames frames=new WindowFrames();
 internal GameWindow(string processName){name=processName;}
 internal bool Background {get{return window!=GetForegroundWindow();}}
 internal string Channel {get;private set;}
 internal string Status {get;private set;}

 public void Dispose(){
  frames.Reset();window=IntPtr.Zero;pid=0;verifyAt=0;
 }

 bool Locate(long now){
  int id;
  if(window!=IntPtr.Zero && GetWindowThreadProcessId(window,out id)!=0 && id==pid && now<verifyAt)return true;
  if(window==IntPtr.Zero && now<verifyAt)return false;
  IntPtr chosen=IntPtr.Zero,front=GetForegroundWindow();
  int chosenId=0;
  // A previously verified game stays bound across Alt+Tab. Prefer the active
  // game when there is more than one instance, never the active app itself.
  foreach(var process in Process.GetProcessesByName(name)){
   using(process){
    try{
     var h=process.MainWindowHandle;
     if(h==IntPtr.Zero||GetWindowThreadProcessId(h,out id)==0||id!=process.Id)continue;
     if(chosen==IntPtr.Zero||h==front||(chosen!=front&&h==window)){
      chosen=h;chosenId=id;
     }
    }catch(InvalidOperationException){}catch(System.ComponentModel.Win32Exception){}
   }
  }
  if(chosen!=window||chosenId!=pid)frames.Reset();
  window=chosen;pid=chosenId;
  verifyAt=now+Stopwatch.Frequency/(window==IntPtr.Zero?2:1);
  return window!=IntPtr.Zero;
 }

 internal bool Find(out IntPtr w,out Rectangle area){
  w=IntPtr.Zero;area=Rectangle.Empty;
  Point p=Point.Empty;
  if(!Locate(Stopwatch.GetTimestamp())){
   Status="等待终末地窗口";return false;
  }
  if(!IsWindowVisible(window)||IsIconic(window)){
   frames.Reset();Status="游戏已最小化或隐藏，恢复后自动继续";return false;
  }
  if(!GetClientRect(window,out area)||!ClientToScreen(window,ref p)
     ||area.Width<960||area.Height<=0||Math.Abs((double)area.Width/area.Height-16.0/9)>.03){
   frames.Reset();Status="等待 16:9 游戏窗口";return false;
  }
  w=window;
  area.Location=p;
  return true;
 }

 // Desktop fallback is only safe for a completely visible client rectangle.
 static bool Uncovered(IntPtr w,Rectangle area,IntPtr ignore){
  if(!System.Windows.Forms.SystemInformation.VirtualScreen.Contains(area))return false;
  int n=0;
  for(IntPtr h=GetWindow(w,3);h!=IntPtr.Zero;h=GetWindow(h,3)){
   if(++n>512)return false;
   if(h==ignore||!IsWindowVisible(h)||IsIconic(h))continue;
   Rectangle b;
   if(!GetWindowRect(h,out b)||area.IntersectsWith(Rectangle.FromLTRB(b.X,b.Y,b.Width,b.Height)))return false;
  }
  return true;
 }

 internal Bitmap Grab(IntPtr w,Rectangle area,IntPtr hud,Rectangle hudBounds){
  // The compositor isolates a covered window from every foreground application.
  if(Background||!Uncovered(w,area,hud)){
   Bitmap captured=frames.Read(w,area.Size);
   if(captured!=null){Channel="窗口捕获";return captured;}
   Status=frames.Active?"等待游戏更新画面":"后台捕获暂不可用，等待游戏窗口可见";
   if(!Uncovered(w,area,hud))return null;
  }else frames.Reset();
  Bitmap image=new Bitmap(area.Width,area.Height,PixelFormat.Format24bppRgb);
  try{
   using(var g=Graphics.FromImage(image)){
    g.CopyFromScreen(area.Location,Point.Empty,area.Size);
    if(hudBounds.IntersectsWith(area))
     g.FillRectangle(Brushes.Black,hudBounds.X-area.X,hudBounds.Y-area.Y,hudBounds.Width,hudBounds.Height);
   }
   if(!Uncovered(w,area,hud))return null;
   Channel="桌面可见区域";Bitmap result=image;image=null;return result;
  }catch(System.ComponentModel.Win32Exception){
   Status="等待桌面恢复";return null;
  }finally{if(image!=null)image.Dispose();}
 }
}

sealed class WindowFrames {
 [DllImport("OracleWindow.dll",ExactSpelling=true)]
 [DefaultDllImportSearchPaths(DllImportSearchPath.AssemblyDirectory|DllImportSearchPath.System32)]
 static extern IntPtr OpenWindowFrames(IntPtr window,int width,int height);
 [DllImport("OracleWindow.dll",ExactSpelling=true)]
 [DefaultDllImportSearchPaths(DllImportSearchPath.AssemblyDirectory|DllImportSearchPath.System32)]
 static extern int ReadWindowFrame(IntPtr source,IntPtr pixels,int pitch);
 [DllImport("OracleWindow.dll",ExactSpelling=true)]
 [DefaultDllImportSearchPaths(DllImportSearchPath.AssemblyDirectory|DllImportSearchPath.System32)]
 static extern void CloseWindowFrames(IntPtr source);
 IntPtr source;
 Size size;
 long retryAt;
 internal bool Active {get{return source!=IntPtr.Zero;}}
 internal void Reset(){
  if(Active)CloseWindowFrames(source);
  source=IntPtr.Zero;
  retryAt=0;
 }

 internal Bitmap Read(IntPtr window,Size current){
  if(Active&&size!=current)Reset();
  if(!Active){
   long now=Stopwatch.GetTimestamp();
   if(now<retryAt)return null;
   try {source=OpenWindowFrames(window,current.Width,current.Height);}
   catch(DllNotFoundException){}catch(EntryPointNotFoundException){}catch(BadImageFormatException){}
   if(!Active){retryAt=now+5*Stopwatch.Frequency;return null;}
   size=current;
  }
  var bitmap=new Bitmap(size.Width,size.Height,PixelFormat.Format32bppRgb);
  try{
   int status;
   var data=bitmap.LockBits(new Rectangle(Point.Empty,size),ImageLockMode.WriteOnly,bitmap.PixelFormat);
   try {status=ReadWindowFrame(source,data.Scan0,data.Stride);}
   finally{bitmap.UnlockBits(data);}
   if(status<0){Reset();retryAt=Stopwatch.GetTimestamp()+Stopwatch.Frequency;}
   if(status!=1)return null;
   Bitmap result=bitmap;bitmap=null;return result;
  }finally{if(bitmap!=null)bitmap.Dispose();}
 }
}
