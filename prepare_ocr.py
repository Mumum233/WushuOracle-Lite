"""Copy a verified local OCR model without importing third-party binaries."""
from pathlib import Path
import hashlib
import shutil
import sys

MODEL = Path(__file__).resolve().parent / 'outputs' / 'ocr_local'

def check_model(source):
    lines = (MODEL / 'version.txt').read_text('utf8').splitlines()
    for name, line in zip(('inference.onnx', 'keys.txt'), lines[1:3]):
        expected = line.split(': ', 1)[1]
        if hashlib.sha256((source / name).read_bytes()).hexdigest() != expected:
            raise ValueError('校验失败 ' + name)

if __name__ == '__main__':
    source = Path(sys.argv[1]).resolve()
    check_model(source)
    if source != MODEL:
        for name in ('inference.onnx', 'keys.txt'):
            shutil.copy2(source / name, MODEL / name)
    print('中文识别模型和字典校验通过')
