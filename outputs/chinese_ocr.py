"""Offline single-line PP-OCRv6 for the already located UI fields."""
from pathlib import Path
import threading, unicodedata
from functools import lru_cache
import numpy as np
import cv2 as cv

root=Path(__file__).resolve().parent/'ocr_local'
error=None
engine=None
lock=threading.Lock()

def init():
 global engine,error
 with lock:
  if engine is not None or error:return
  try:
   if not (root/'inference.onnx').is_file():
    error='未安装可选模型'
    return
   import onnxruntime as ort
   params=ort.SessionOptions()
   params.intra_op_num_threads=2
   params.inter_op_num_threads=1
   params.add_session_config_entry("session.intra_op.allow_spinning","0")
   session=ort.InferenceSession(str(root/'inference.onnx'),params,providers=['CPUExecutionProvider'])
   chars=['']+(root/'keys.txt').read_text('utf8').rstrip('\n').split('\n')+[' ']
   if len(chars)!=session.get_outputs()[0].shape[-1]:raise ValueError('dictionary')
   engine=session,session.get_inputs()[0].name,chars
  except Exception as exc:error=type(exc).__name__

@lru_cache(maxsize=192)
def infer(raw,h,w):
 if engine is None:init()
 if not engine:return '',0.
 session,key,chars=engine
 a=np.frombuffer(raw,np.uint8).reshape(h,w)
 width=min(640,round(w*48/h))
 a=cv.resize(a,(width,48),interpolation=cv.INTER_CUBIC)
 data=np.zeros((1,3,48,max(64,(width+15)//16*16)),np.float32)
 data[0,:,:,:width]=a.astype(np.float32)/127.5-1
 y=session.run(None,{key:data})[0][0]
 ids=y.argmax(axis=1)
 keep=(ids!=0)&(ids!=np.r_[-1,ids[:-1]])
 if not keep.any():return '',0.
 text=''.join(chars[i] for i in ids[keep])
 return unicodedata.normalize('NFKC',text).strip(),float(y[keep,ids[keep]].mean())

def read(a):
 if a.ndim==3:a=cv.cvtColor(a,cv.COLOR_BGR2GRAY)
 return infer(a.tobytes(),*a.shape)

def warmup():
 def start():
  init()
  if engine:checked(np.zeros((28,128),np.uint8))
 threading.Thread(target=start,name='LocalChineseOCR',daemon=True).start()

def checked(a):
 global error
 if error:return '',0.
 try:return read(a)
 except Exception as exc:
  error=type(exc).__name__
  return '',0.

def title(image,allowed):
 value,conf=checked(image)
 value=''.join(value.split()).strip('“”‘’「」"')
 return value if conf>=.90 and value in allowed else '?'

def number(image,maximum=99):
 text,conf=checked(image)
 if conf<.96 or not text.isascii() or not text.isdigit() or len(text)>2:return '?'
 if str(int(text))!=text or int(text)>maximum:return '?'
 return text

def price(image):
 # The struck-through list price is gray. Keep only the dark selling price.
 crop=image.copy()
 crop[crop>143]=255
 value=number(crop,10)
 return value if value in {'1','2','3','5','6','10'} else '?'

def effect(gray,y,highlighted):
 x=134 if highlighted else 84
 text,conf=checked(gray[y-11:y+11,x-4:x+68])
 clean=''.join(text.split()).replace('·','').replace('•','')
 if conf<.90:return '?'
 if clean=='删除':return clean
 if clean in ('附术回溯','附术黄金','附术王国','附术多彩'):return clean[2:]
 if clean.startswith('变为'):
  value=clean[2:]
  if value in ('黑桃','梅花','红桃','方片'):return clean
  if value.removesuffix('点') in ('A','2','3','4','5','6','7','8','9','10','J','Q','K'):return clean
 return '?'
