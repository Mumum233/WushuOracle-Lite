from pathlib import Path
import sys,os,shutil,zipfile,tempfile,subprocess
root=Path(__file__).resolve().parent
out=root/'outputs'
dest=Path(sys.argv[1]).resolve()
dest.mkdir(exist_ok=True,parents=True)
base=Path(sys.base_prefix)
site=Path(sys.argv[2]).resolve() if len(sys.argv)>2 and sys.argv[2]!='--with-ocr' else Path(sys.prefix)/'Lib/site-packages'
assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32
tmp=tempfile.TemporaryDirectory()
stage=Path(tmp.name)
d=stage/'WushuOracle-Lite'
app=d/'app'
rt=d/'runtime'
app.mkdir(parents=True)
rt.mkdir()
shutil.copyfile(root/'LICENSE',d/'LICENSE')
# Use an explicit manifest so local tools, credentials and test fixtures stay out.
assets = '''Oracle.ico battle.demo market.demo 55项祝福说明.html
adaptive.py backs.npz blessings.npz builds.py card_changes.py
chinese_ocr.py corner_ink.npz deckreader.py enchant_selection.npz endgame.npz
endgame.py extra_badges.npz features.npz goldocr.py hand11.npz
hand_overlay.npz handrules.py live.py opening.py opponents.py
planner.py profile_reader.py ranks.npz recognition.py remind.npz
reminder.py review_log.py review_view.py rules.py scouting.py
session15.py settings.py shop19.npz shop_icons_v2.npz shopguide.py
status15.npz strategy.py suit_memory.py table.npz table_faces.py
tactics.py turns.npz wiki_shapes.npz
'''
for n in assets.split():
 shutil.copyfile(out/n,app/n)
if (out/'OracleWindow.dll').is_file():
 shutil.copyfile(out/'OracleWindow.dll',d/'OracleWindow.dll')
if '--with-ocr' in sys.argv:
 from prepare_ocr import check_model
 model=out/'ocr_local'
 check_model(model)
 for n in ('inference.onnx','keys.txt','version.txt'):
  (app/'ocr_local').mkdir(exist_ok=True)
  shutil.copy2(model/n,app/'ocr_local'/n)
 for name in ('onnxruntime','flatbuffers','google/protobuf','google/_upb','packaging'):
  shutil.copytree(site/name,rt/'Lib/site-packages'/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 for name in ('onnxruntime','flatbuffers','protobuf','packaging'):
  info=next(site.glob(name+'-*.dist-info'))
  shutil.copytree(info,rt/'Lib/site-packages'/info.name,ignore=shutil.ignore_patterns('direct_url.json'))
guide=(root/'使用说明.txt').read_text('utf-8-sig').splitlines()
guide[2:4]=['1. Windows 10 / 11 x64。完整解压到可写目录，保留 app 和 runtime 文件夹。','2. 双击「巫数先知.exe」。无需安装 Python 或 OBS，首次启动也可离线使用。']
(d/'快速开始.txt').write_text('\r\n'.join(guide),'utf-8-sig',newline='')
sources='Observer.cs Brand.cs Options.cs GameWindow.cs KnowledgeHud.cs ReviewTrail.cs'.split()
csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
cmd=[csc,'/nologo','/codepage:65001','/target:winexe','/platform:x64','/define:PORTABLE',
     '/r:System.Security.dll','/r:System.Web.Extensions.dll','/win32icon:'+str(app/'Oracle.ico'),
     '/out:'+str(d/'巫数先知.exe')]
subprocess.run(cmd+sources,cwd=out,check=True)
for n in 'LICENSE.txt python.exe python3.dll python312.dll vcruntime140.dll vcruntime140_1.dll'.split():
 shutil.copyfile(base/n,rt/n)
(rt/'python312._pth').write_text('python312.zip\n.\nDLLs\nLib/site-packages\n../app\n','ascii')
with zipfile.ZipFile(rt/'python312.zip','w',zipfile.ZIP_DEFLATED) as z:
 for folder,dirs,files in os.walk(base/'Lib'):
  dirs[:]=[i for i in dirs if i not in 'site-packages __pycache__ tests test idlelib ensurepip turtledemo venv'.split()]
  for i in files:
   p=Path(folder)/i
   if i.endswith('.py'): z.write(p,p.relative_to(base/'Lib'))
shutil.copytree(base/'DLLs',rt/'DLLs',ignore=shutil.ignore_patterns('*test*','_msi.pyd'))
for n in ['tcl8.6','tk8.6','tcl8']:
 shutil.copytree(base/'tcl'/n,rt/'tcl'/n,ignore=shutil.ignore_patterns('demos','*.lib'))
for n in ['numpy','numpy.libs','cv2']:
 shutil.copytree(site/n,rt/'Lib/site-packages'/n,ignore=shutil.ignore_patterns('__pycache__','tests','*.pyi','opencv_videoio_ffmpeg*.dll','*.xml'))
licenses=next(site.glob('numpy-*.dist-info/licenses'),site.parents[1]/'numpy-licenses')
shutil.copytree(licenses,rt/'numpy-licenses')
zipname=dest/'WushuOracle-Lite-win-x64.zip'
with zipfile.ZipFile(zipname,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for p in sorted(d.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(stage))
with zipfile.ZipFile(zipname) as z:
 assert z.testzip() is None
 print(len(z.namelist()),zipname.stat().st_size,sum(i.file_size for i in z.infolist()))
tmp.cleanup()
