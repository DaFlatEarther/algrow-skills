"""Strip of frames -2..+3 around every cut of a rendered film, 12 cuts per sheet, for the by-eye cut review.
usage: python qa_gate.py cut-strips final.mp4 OUT_DIR"""
import sys, subprocess, numpy as np, pathlib
from PIL import Image, ImageDraw
try:
    import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import priority as _prio; _prio.apply()
except Exception:  # noqa: BLE001
    pass
V, OUT = sys.argv[1], pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
W, H = 192, 108
p = subprocess.Popen(["ffmpeg","-v","error","-i",V,"-vf",f"scale={W}:{H},format=rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE)
fr=[]
while True:
    b=p.stdout.read(W*H*3)
    if len(b)<W*H*3: break
    fr.append(np.frombuffer(b,np.uint8).reshape(H,W,3))
fps=30.0
d=[0]+[np.abs(fr[i].astype(np.int16)-fr[i-1].astype(np.int16)).mean() for i in range(1,len(fr))]
cuts=[i for i in range(2,len(fr)-3) if d[i]>18 and d[i]>3*max(d[i-1],d[i+1],1)]
print(len(fr),"frames",len(cuts),"cuts")
per=12
for s in range(0,len(cuts),per):
    sheet=Image.new("RGB",(6*W,per*(H+14)),(15,15,15)); dr=ImageDraw.Draw(sheet)
    for r,c in enumerate(cuts[s:s+per]):
        dr.text((4,r*(H+14)),f"cut {c/fps:.2f}s  ({int(c/fps)//60}:{c/fps%60:05.2f})",fill=(255,255,0))
        for k,o in enumerate(range(-2,4)):
            sheet.paste(Image.fromarray(fr[c+o]),(k*W,r*(H+14)+14))
    sheet.save(OUT/f"cuts_{s//per+1:02d}.jpg",quality=82)
