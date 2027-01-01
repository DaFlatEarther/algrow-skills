"""edit_numbers.py - how a video is edited, in numbers: cuts, soft changes, things that come in, camera, light, texts, pictures and places that come back, things that light up.

    edit_numbers.numbers(video, words=None, quick=False) -> {"seconds", "cuts", "soft", "arrivals", "shots", "lights", "places", "table": {name: value}}

Used by common_ground.py (analyze.py common): the videos of a channel and our own film are read by the same eye. Any channel: nothing here knows a subject or a style.
One decode at 640 x 360, 30 pictures a second, one thread: about a minute for 5 minutes of video, a quarter of that with quick (no texts, nothing about what is carried over a cut or comes back).
Exact to one picture: cuts, times, camera. Only a hint where to look: texts (signs in photos are read too), soft changes by movement, places (a board seen closer counts as another place), lights (a
strong colour in real footage counts too)."""
import os; [os.environ.setdefault(k,'1') for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')]
import re,subprocess,numpy as np,cv2
cv2.setNumThreads(1); FPS=30; W,H=640,360; w,h=128,72
def pipe(src,W,H,pix):
    n=W*H*(3 if pix=='bgr24' else 1); p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-threads','1','-i',src,'-vf',f'fps={FPS},scale={W}:{H}:flags=area','-pix_fmt',pix,'-f','rawvideo','-'],stdout=subprocess.PIPE,bufsize=1<<24,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    while True:
        b=p.stdout.read(n)
        if len(b)<n: break
        yield np.frombuffer(b,np.uint8).reshape((H,W,3) if pix=='bgr24' else (H,W))
def ncc(a,b): a=a-a.mean();b=b-b.mean(); return float((a*b).sum()/(np.sqrt((a*a).sum()*(b*b).sum())+200))
def P(x,q=(10,50,90),d=2): x=np.asarray(x,float); return [round(float(v),d) for v in np.percentile(x,q)] if len(x) else None
def share(x,d=3): return round(float(np.mean(x)),d) if len(x) else None
# ---------- 1. small pictures: cuts, soft changes, things that come in, light and colour
M3=np.full((1,3),1/3,np.float32)
def small(f,p,o):
    s=cv2.resize(f,(w,h),interpolation=cv2.INTER_AREA); x=cv2.transform(cv2.absdiff(s,p).astype(np.float32),M3) if p is not None else np.zeros((h,w),np.float32); l=cv2.transform(s.astype(np.float32),M3)
    A,B,D=cv2.split(s); o['RG'].append((float((cv2.subtract(D,cv2.max(B,A))>95).mean()),float((cv2.subtract(B,cv2.max(D,A))>60).mean()))); o['P'].append(cv2.resize(s,(24,14),interpolation=cv2.INTER_AREA).ravel() if len(o['d'])%15==0 else None); o['d'].append(cv2.mean(x)[0]); o['T'].append(cv2.resize(x,(16,9),interpolation=cv2.INTER_AREA)); o['L'].append(cv2.mean(l)[0]); o['C'].append(cv2.mean(cv2.subtract(cv2.max(cv2.max(A,B),D),cv2.min(cv2.min(A,B),D)))[0]); o['S'].append(cv2.resize(l,(32,18),interpolation=cv2.INTER_AREA))
    k=9; m=slice(28,44); v=slice(48,80); u=lambda q:cv2.mean(q)[0]; c=max(u(l[:k,:k*2]),u(l[:k,-2*k:]),u(l[-k:,:2*k]),u(l[-k:,-2*k:])); e=(u(l[:k,v])+u(l[-k:,v])+u(l[m,:k])+u(l[m,-k:]))/4; o['CR'].append((c+4)/(e+4)); return s
def cuts_of(a,lo=0):
    d,T,S=(np.array(a[k][lo:]) for k in 'dTS'); n=len(d); ch=(T>9).mean((1,2)); R=np.array([1]+[ncc(S[i-1],S[i]) for i in range(1,n)]); out=[]
    for i in range(1,n):
        b=max(d[max(0,i-3):i].max(initial=0),0); e=d[i+1:i+4].max(initial=0); m=np.median(d[max(0,i-6):i+7])
        if d[i]>=d[max(0,i-4):i+5].max() and d[i]>7 and ch[i]>.38 and d[i]>2.2*max(min(b,e),.6) and d[i]>3*m: ok=1
        elif d[i]>5 and ch[i]>.3 and R[i]<.8 and min(R[i-1],R[min(n-1,i+1)])>.85: ok=1
        else: ok=0
        if ok and (not out or i-out[-1]>3): out.append(i)
    return [i+lo for i in out]
def soft(a,cuts):
    """whole picture becomes another one without a cut: mix of both (dissolve), through light or dark, or by movement (flight, whip, wipe)"""
    S,L=a['S'],a['L']; n=len(L); out=[]; i=0; K=12; C=np.array(cuts+[-99])
    while i<n-K:
        if not ((C>i)&(C<=i+K)).any() and ncc(S[i],S[i+K])<.4 and np.abs(S[i]-S[i+K]).mean()>18:
            j=i
            while j+1<n-K and not ((C>j+1)&(C<=j+1+K)).any() and ncc(S[j+1],S[j+1+K])<.4: j+=1
            A,B=S[i].ravel(),S[min(n-1,j+K)].ravel(); m=(i+j+K)//2; M=S[m].ravel(); X=np.stack([A,B],1); q,_,_,_=np.linalg.lstsq(X,M,rcond=None); res=np.abs(M-X@q).mean()/(np.abs(A-B).mean()+1)
            st=a['d'][i+1:j+K+1]; act=int((st>.35*st.max()).sum()); seg=L[i:j+K+1]
            kind='through light' if seg.max()>max(L[i],L[min(n-1,j+K)])+45 else 'through dark' if seg.min()<min(L[i],L[min(n-1,j+K)])-35 else 'mix' if res<.16 else 'movement'
            if j-i<45: out.append(dict(t=round((i+int(st.argmax()))/FPS,2),kind=kind,frames=act))
            i=j+K+4
        else: i+=1
    return out
def arrivals(a,cuts):
    T,d=a['T'],a['d']; m=len(d); base=np.zeros_like(T)
    for i in range(1,m): base[i]=T[max(0,i-6):i].max(0)
    st=(T>5)&(T>2.5*np.maximum(base,.8)); s=st.mean((1,2)); near=np.zeros(m,bool); out=[]; cs=set(cuts)
    for c in cuts: near[max(0,c-3):c+4]=True
    i=1
    while i<m:
        if s[i]>=.03 and not near[i]:
            j=i;tot=st[i].copy()
            while j+1<m and j-i<20 and s[j+1]>=.01: j+=1;tot|=st[j]
            k=j
            while k+1<m and (T[k+1]>5).mean()>.012 and k+1 not in cs and k-i<150: k+=1
            y,x=np.where(tot); out.append(dict(t=round(i/FPS,2),area=round(float(tot.mean()),3),dur=round((k-i+1)/FPS,2),x=round(float(x.mean()+.5)/16,2),y=round(float(y.mean()+.5)/9,2))); i=max(j+1,i+4)
        else: i+=1
    return out
# ---------- 2. shot by shot in 640 x 360: camera, still or moving, text, the same thing again
sift=cv2.SIFT_create(350,contrastThreshold=.02); LK=dict(winSize=(19,19),maxLevel=3)
def step(a,b):
    p=cv2.goodFeaturesToTrack(a,160,.01,12)
    if p is None or len(p)<12: return None
    q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,None,**LK); r,s2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,**LK); ok=(s.ravel()==1)&(s2.ravel()==1)&(np.abs(p-r).max(2).ravel()<.7)
    if ok.sum()<10: return None
    M,I=cv2.estimateAffinePartial2D(p[ok],q[ok],method=cv2.RANSAC,ransacReprojThreshold=.7)
    if M is None: return None
    s=float(np.hypot(M[0,0],M[0,1])); c=M@np.array([W/2,H/2,1]); inl=float(I.mean())
    wa=cv2.warpAffine(a,M,(W,H),borderMode=cv2.BORDER_REPLICATE); res=float((cv2.absdiff(cv2.blur(wa,(5,5)),cv2.blur(b,(5,5)))>10).mean())
    return s,float(c[0]-W/2)/W,float(c[1]-H/2)/W,inl,res
def match(A,B):
    if A[1] is None or B[1] is None or len(A[0])<8 or len(B[0])<8: return None
    s=A[1]@B[1].T; j=s.argmax(1); i=np.where((s.max(1)>.9)&(s.argmax(0)[j]==np.arange(len(s))))[0]
    if len(i)<8: return None
    p,q=A[0][i],B[0][j[i]]; M,I=cv2.estimateAffinePartial2D(p,q,method=cv2.RANSAC,ransacReprojThreshold=4)
    if M is None or I.sum()<10: return None
    k=float(np.hypot(M[0,0],M[0,1])); I=I.ravel()==1; c0,c1=p[I].mean(0),q[I].mean(0)
    return dict(n=int(I.sum()),scale=round(k,2),shift=round(float(np.hypot(*(c1-c0)))/W,3),area=round(float(np.ptp(p[I][:,0])*np.ptp(p[I][:,1]))/(W*H),2)) if .15<k<6 else None
def feats(g):
    k,d=sift.detectAndCompute(cv2.resize(g,(480,270),interpolation=cv2.INTER_AREA),None)
    if d is None: return (np.zeros((0,2),np.float32),None)
    return (np.float32([x.pt for x in k])*(W/480),d/(np.linalg.norm(d,axis=1,keepdims=True)+1e-6))
OCR=None
def texts(img,F):
    """texts of the last picture of a shot; for each the picture in which its left and its right end stand as at the end"""
    global OCR
    if OCR is None:
        import onnxruntime as ort; K=ort.InferenceSession
        def one(*a,**k): so=k.get('sess_options') or ort.SessionOptions(); so.intra_op_num_threads=1; so.inter_op_num_threads=1; k['sess_options']=so; return K(*a,**k)
        import rapidocr_onnxruntime.utils as ru; ru.InferenceSession=one      # else it takes every core
        from rapidocr_onnxruntime import RapidOCR; OCR=RapidOCR(det_model_path=None,det_limit_side_len=416,det_limit_type='max')
    r,_=OCR(img,use_cls=False); out=[]; E=F[-1]; big=sorted([np.ptp(np.array(b)[:,1]) for b,_,_ in r or []])[-6:]
    for b,t,s in r or []:
        b=np.array(b); x0,y0=np.maximum(b.min(0),0).astype(int); x1,y1=b.max(0).astype(int); hh=y1-y0
        if float(s)<.6 or hh<7: continue
        if hh<big[0] or hh<.03*H: out.append(dict(text=t[:40],h=round(hh/H,3),x=round((x0+x1)/2/W,2),y=round((y0+y1)/2/H,2),wide=round((x1-x0)/W,2),left=None,right=None,shown=None,bright=[0,0,0],colour=0)); continue   # small print: no timing
        def since(xa,xb):
            z=E[y0:y1,xa:xb].astype(np.float32)
            if z.size<20 or z.std()<6: return None
            i=len(F)-1
            while i>0 and ncc(F[i-1][y0:y1,xa:xb].astype(np.float32),z)>.72: i-=1
            return i
        k=max(8,min((x1-x0)//3,int(hh*1.5))); a,c=since(x0,x0+k),since(max(x0,x1-k),x1); z=E[y0:y1,x0:x1].astype(np.float32); pz,sz=z.std(1),z.std()+1; i=len(F)-1
        while i>0:
            u=F[i-1][y0:y1,x0:x1].astype(np.float32)
            if ncc(u.std(1),pz)>.6 and .6<(u.std()+1)/sz<1.7 and abs(u.mean()-z.mean())<30: i-=1
            else: break
        crop=img[y0:y1,x0:x1].reshape(-1,3).astype(int); g=crop.sum(1); br=np.median(crop[g>=np.percentile(g,88)],0); sat=crop[(crop.max(1)-crop.min(1))>110]
        out.append(dict(text=t[:40],h=round(hh/H,3),x=round((x0+x1)/2/W,2),y=round((y0+y1)/2/H,2),wide=round((x1-x0)/W,2),left=a,right=c,shown=i,bright=[int(v) for v in br[::-1]],colour=round(len(sat)/len(crop),2),colour_is=[int(v) for v in np.median(sat,0)[::-1]] if len(sat)>20 else None))
    return out
def eyes(F,last,ocr):
    if not ocr: return (np.zeros((0,2),np.float32),None),(np.zeros((0,2),np.float32),None),None
    A=feats(F[min(1,len(F)-1)]); E=feats(F[max(0,len(F)-2)]); return A,E,texts(last,F[:-1]) if ocr and len(F)>=8 else None
def camera(F,d,a):
    """zoom in % a second, slide in % of the picture a second; fast flights apart"""
    G=F[:-1] if len(F)>2 else F; n=len(G); s={}; ok=[x for x in (step(G[i],G[i+6]) for i in range(0,n-6,6)) if x] if n>6 else []
    if ok:
        z=np.array(ok); r=np.log(z[:,0])*500; good=z[:,3]>.5; s['inside']=round(float(np.median(z[:,4])),3); s['zoom']=None
        if good.sum()>=max(1,.4*(n//6)):
            q=r[good]; k=max(1,len(q)//4); s.update(zoom=round(float(np.median(q)),2),pan=round(float(np.hypot(np.median(z[good,1]),np.median(z[good,2]))*500),2),zoom_first_last=[round(float(np.median(q[:k])),2),round(float(np.median(q[-k:])),2)])
    v=np.zeros(max(0,(n-1)//3)); Z=[None]*len(v); usual=2.5*np.median(d[1:n]) if n>2 else 0     # a fast flight changes far more than the rest of its shot
    for i in range(len(v)):
        if max(d[i*3+1:i*3+4],default=0)>max(3.5,usual):
            x=step(G[i*3],G[i*3+3]); Z[i]=x
            if x and x[3]>=.35: v[i]=max(abs(np.log(x[0]))*10,np.hypot(x[1],x[2])*10)
    fl=[];i=0
    while i<len(v):
        if v[i]>.25:
            j=i
            while j+1<len(v) and v[j+1]>.12: j+=1
            if j-i<8: fl.append([round((a+i*3)/FPS,2),round((j-i+1)*3/FPS,2),round(float(np.prod([x[0] for x in Z[i:j+1] if x])),2)])
            i=j+1
        else: i+=1
    s['flights']=fl; return s
def read(src,ocr=True):
    """one decode: a shot is worked out as soon as its end is known; camera here, texts and points beside it"""
    from concurrent.futures import ThreadPoolExecutor
    o={k:[] for k in ('d','T','L','C','S','CR','RG','P')}; F=[]; col={}; a=0; n=0; p=None; cuts=[]; jobs=[]; X=ThreadPoolExecutor(1)
    def shot(b):
        nonlocal a,F
        G,F=F[:b-a],F[b-a:]; last=col.get(max(a,b-3)); last=cv2.cvtColor(G[-1],cv2.COLOR_GRAY2BGR) if last is None else last
        s=dict(t=round(a/FPS,2),len=round((b-a)/FPS,2),stage='white' if (last.min(2)>225).mean()>.45 else 'black' if (last.max(2)<18).mean()>.5 else 'picture'); 
        def side(G,last,s,d,a):
            if not ocr: s.update(camera(G,d,a))
            return eyes(G,last,ocr)
        fu=X.submit(side,G,last,s,o['d'][a:b],a); jobs.append((s,fu))
        if ocr: s.update(camera(G,o['d'][a:b],a))
        a=b
        if len(jobs)>3: jobs[-3][1].result()
    def look(end):
        for c in cuts_of(o,max(0,a-8)):
            if c>a+3 and c<n-(0 if end else 9): cuts.append(c); shot(c)
    for f in pipe(src,W,H,'bgr24'):
        p=small(f,p,o); F.append(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)); col[n]=f; n+=1; col.pop(n-175,None)
        if n%150==0: look(False)
    look(True); shot(n); X.shutdown(); o['P']=[x for x in o['P'] if x is not None]; o={k:np.array(v) for k,v in o.items()}; shots=[]; ends=[]; prev=None
    for s,fu in jobs:
        A,E,t=fu.result()
        if prev is not None: s['carried']=match(prev,A)
        if t is not None: s['texts']=t
        prev=E; ends.append(E); shots.append(s)
    for k in range(2,len(ends)):    # does a picture come back later
        D=ends[k][1]; old=[j for j in range(k-1) if ends[j][1] is not None and len(ends[j][1]) and shots[k]['t']-shots[j]['t']>=6]
        if D is None or len(D)<25 or not old: continue
        q=np.concatenate([(np.maximum.reduceat(D@np.concatenate([ends[j][1] for j in u]).T,np.cumsum([0]+[len(ends[j][1]) for j in u[:-1]]),axis=1)>.9).sum(0) for u in (old[i:i+80] for i in range(0,len(old),80))]); best=None
        for j in np.argsort(-q)[:3]:
            m=match(ends[old[j]],ends[k]) if q[j]>=16 else None
            if m and m['n']>=18 and m['area']>.05 and (best is None or m['n']>best['n']): best=dict(m,of=old[j])
        if best: shots[k]['returns']=best
    return o,cuts,shots,n
# ---------- 2b. a thing lights up in a strong colour and cools down; a place that comes back
def lights(rg,cuts,arr,n):
    """red and green share of the picture just after each change against 0.75 s later -> [{"t","at","colour","share"}]"""
    C=[0]+list(cuts)+[n]; out=[]
    for a,k in sorted([(c,'cut') for c in C[:-1]]+[(int(round(x['t']*FPS)),'in') for x in arr]):
        e=min([c for c in C if c>a],default=n)
        if e-a<14: continue
        z=[rg[i] if 0<=i<len(rg) else None for i in (a-2,a+2,a+4,a+7,min(a+23,e-2))]
        if z[1] is None or z[4] is None: continue
        for w,nm in ((0,'red'),(1,'green')):
            b=z[0][w] if k=='in' and z[0] is not None else 0; m=max(z[1][w],z[2][w],(z[3] if z[3] is not None else (0,0))[w]); l=z[4][w]
            if m>.006 and m-l>.005 and m>1.8*l and (k=='cut' or m>1.8*b) and (not out or a/FPS-out[-1]['t']>.6): out.append(dict(t=round(a/FPS,2),at=k,colour=nm,share=round(float(m),3)))
    return out
def places(P,most=4):
    """2 small colour pictures a second: groups seen at 3 or more separate moments (8 s or more between them) -> [{"at","moments","seconds"}], the most often seen first"""
    if len(P)<20: return []
    X=P.astype(np.float32); T=np.arange(len(X))/2; Z=X-X.mean(1,keepdims=True); sd=Z.std(1); Z/=np.linalg.norm(Z,axis=1,keepdims=True)+1e-3; ok=sd>22; used=np.zeros(len(X),bool); G=[]
    def like(j): return ok[j]&ok&(Z@Z[j]>.93)&(np.abs(X-X[j]).mean(1)<22)
    def moments(t): return [float(t[0])]+[float(b) for a,b in zip(t,t[1:]) if b-a>8]
    H=np.stack([like(j) for j in range(len(X))])
    for _ in range(most):
        best=None
        for j in np.flatnonzero(~used):
            t=T[H[j]&~used]
            if len(t)>=3 and len(m:=moments(t))>=3 and (best is None or len(m)>best[0]): best=(len(m),j,m,len(t)/2)
        if best is None: break
        used|=H[best[1]]; G.append(dict(at=float(T[best[1]]),moments=best[2],seconds=best[3]))
    return G
# ---------- 3. one table
def norm(t): return re.sub(r'[^a-z0-9]','',t.lower())
def table(r,words=None):
    T=r['seconds']; m=T/60; S=r['shots']; g=np.array([s['len'] for s in S]); t0=np.array([s['t'] for s in S]); A=r['arrivals']; o={}
    o['seconds']=round(T,1); o['cuts a minute']=round(len(r['cuts'])/m,1); o['shot length 10/50/90 %']=P(g); o['spread of length (sd/mean)']=round(float(g.std()/g.mean()),2)
    o['share of shots under 1 s']=share(g<1); o['share of time in shots over 5 s']=round(float(g[g>5].sum()/g.sum()),3); o['longest shot']=round(float(g.max()),1)
    runs=[];i=0
    while i<len(g):
        j=i
        while j<len(g) and g[j]<=1.3: j+=1
        if j-i>=3: runs.append([round(float(t0[i]),1),j-i,round(float(np.median(g[i:j])),2)])
        i=max(j,i+1)
    o['rows of 3+ shots under 1.3 s a minute']=round(len(runs)/m,2); o['_rows']=runs; o['neighbours differ by factor']=round(float(np.median(np.maximum(g[1:],g[:-1])/np.minimum(g[1:],g[:-1]))),2)
    k=np.array([sum(a+.1<x['t']<a+l-.1 for x in A) for a,l in zip(t0,g)]); o['things that come in inside a shot, a minute']=round(len(A)/m,1); o['share of shots with nothing coming in']=share(k==0); o['things in shots over 5 s, one every s']=round(float(g[g>5].sum()/max(1,k[g>5].sum())),2)
    o['a change (cut or thing) every s']=round(T/(len(r['cuts'])+len(A)),2)
    ev=np.sort(np.r_[0,r['cuts'],[x['t'] for x in A],T]); gap=np.diff(ev); o['longest time without cut or thing']=round(float(gap.max()),1); o['stands of 3 s+ without anything new, a minute']=round(float((gap>3).sum()/m),2)
    so=r['soft']; o['soft changes a minute']=round(len(so)/m,2); o['share of hard cuts']=round(len(r['cuts'])/max(1,len(r['cuts'])+sum(x['kind']!='movement' for x in so)),3); o['soft changes by kind']={q:sum(x['kind']==q for x in so) for q in sorted({x['kind'] for x in so})}; o['_soft_frames']=P([x['frames'] for x in so],d=0)
    z=[s for s in S if s.get('zoom') is not None and s['len']>=.8]; zz=np.array([s['zoom'] for s in z]); pp=np.array([s['pan'] for s in z]); ins=np.array([s['inside'] for s in z])
    sl=(np.abs(zz)<15); still=(np.abs(zz)<.4)&(pp<.8); push=(zz>=.4)&sl; pull=(zz<=-.4)&sl; o['camera measured in shots']=len(z); o['camera: push/pull/still/slide']=[share(push),share(pull),share(still),share(~push&~pull&~still)]; o['speed of push or pull, % a s, 10/50/90']=P(np.abs(zz[push|pull]))
    q=[(abs(s['zoom_first_last'][1])+.1)/(abs(s['zoom_first_last'][0])+.1) for s,y in zip(z,push|pull) if y and s['len']>1.5]; o['speed at the end / at the start']=P(q)
    o['still pictures with only the camera moving, share']=share(ins<.02); fl=[f for s in S for f in s.get('flights',[])]; o['fast flights inside a shot, a minute']=round(len(fl)/m,2); o['flight lasts s']=P([f[1] for f in fl])
    c=[s for s in S if s.get('carried')]; o['cuts with the same thing on both sides, share']=round(len(c)/max(1,len(S)-1),3); o['of these: closer 1.2x+ / wider / same size']=[sum(s['carried']['scale']>=1.2 for s in c),sum(s['carried']['scale']<=.83 for s in c),sum(.83<s['carried']['scale']<1.2 for s in c)]
    o['closer cut on the same picture, a minute']=round(sum(s['carried']['scale']>=1.2 and s['carried']['n']>=15 for s in c)/m,2); b=[s for s in S if s.get('returns')]; o['shots whose picture was there before, share']=round(len(b)/len(S),3)
    root={}
    for i,s in enumerate(S): root[i]=root.get(s['returns']['of'],s['returns']['of']) if s.get('returns') else i
    cnt={}
    for i in root: cnt[root[i]]=cnt.get(root[i],0)+1
    o['sets that come back 3 times or more']=sum(v>=3 for v in cnt.values()); o['_sets']=sorted([[S[i]['t'],v] for i,v in cnt.items() if v>=3],key=lambda x:-x[1])
    o['share of time white / black stage']=[round(float(sum(s['len'] for s in S if s['stage']==q)/g.sum()),3) for q in ('white','black')]
    X=[(s,t) for s in S for t in s.get('texts',[])]; ns=[s for s in S if 'texts' in s]; o['share of shots with text']=share([bool(s['texts']) for s in ns])
    come=[(s,t) for s,t in X if t['left'] is not None and t['right'] is not None and max(t['left'],t['right'])>=3]; few=[(s,t) for s,t in X if len(s['texts'])<=3 and t['h']>=.03]
    o['texts that arrive inside the shot, a minute']=round(len(come)/m,1); o['share of shots into which a text arrives']=round(len({s['t'] for s,_ in come})/max(1,len(ns)),3)
    sp=[(t['right']-t['left'])/FPS for _,t in come]; o['arriving text: letter by letter / all at once']=[share([x>=.1 for x in sp]),share([abs(x)<.1 for x in sp])]; o['typing: s for the text']=P([x for x in sp if x>=.1]); o['typing: letters a s']=P([len(t['text'])*.8/x for (_,t),x in zip(come,sp) if x>=.1],d=0)
    o['text starts after the cut, s']=P([min(t['left'],t['right'])/FPS for _,t in come]); o['height of arriving text, % of the picture']=P([t['h']*100 for _,t in come],d=1); o['place of arriving text x']=P([t['x'] for _,t in come]); o['place of arriving text y']=P([t['y'] for _,t in come])
    o['length of arriving text, letters']=P([len(t['text']) for _,t in come],d=0); o['arriving texts with a number']=share([bool(re.search(r'\d',t['text'])) for _,t in come]); o['arriving texts in capitals only']=share([t['text'].isupper() for _,t in come if re.search('[A-Za-z]{3}',t['text'])])
    o['arriving texts white / coloured / dark']=[share([min(t['bright'])>200 and t['colour']<.12 for _,t in come]),share([t['colour']>=.12 for _,t in come]),share([max(t['bright'])<90 for _,t in come])]
    o['text stays until the cut']='measured at the last picture only'
    L=np.array([[s['light'],s['colour'],s['corner']] for s in S]); o['light 10/50/90 (0 to 255)']=P(L[:,0],d=0); o['colour strength 10/50/90']=P(L[:,1],d=0); o['shots without colour, share']=share(L[:,1]<9); o['shots with darker corners, share']=share(L[:,2]<.72)
    dim=[s for s in S if s['light_end']<.72*s['light_start'] and s['light_start']>45 and s['len']>.8]; gr=[s for s in S if s['colour_end']<.45*s['colour_start'] and s['colour_start']>20 and s['len']>.8]; o['picture goes dark while it stays, a minute']=round(len(dim)/m,2); o['picture loses colour while it stays, a minute']=round(len(gr)/m,2)
    f=lambda a,b:round(sum(a<=c<b for c in r['cuts'])/(b-a)*60,1); e=lambda a,b:round(sum(a<=x['t']<b for x in A)/(b-a)*60,1); o['cuts a minute: first 10 s / 10 to 30 s / rest']=[f(0,10),f(10,30),f(30,T)]; o['things a minute: first 10 s / 10 to 30 s / rest']=[e(0,10),e(10,30),e(30,T)]
    o['cuts a minute in fifths of the video']=[f(T*i/5,T*(i+1)/5) for i in range(5)]; mm=[f(i*60,i*60+60) for i in range(int(m))]; o['cuts in each minute, lowest and highest']=[min(mm),max(mm)] if mm else None; o['last shot s']=round(float(g[-1]),1)
    if words:
        on=np.array([x[1] for x in words]); off=np.array([x[2] for x in words]); C=np.array(r['cuts']); gp=on[1:]-off[:-1]; o['words a minute']=round(len(words)/m); o['pauses over 0.25 s, share of time']=round(float(gp[gp>.25].sum()/T),3); o['longest pause']=round(float(gp.max()),1); o['pauses over 1.2 s a minute']=round(float((gp>1.2).sum()/m),2)
        inw=np.array([any((on<c-.08)&(off>c+.08)) for c in C]); o['cuts in the middle of a word, share']=share(inw); pos=np.searchsorted(on,C-.12); new=[p==0 or p>=len(words) or words[p-1][0][-1:] in '.!?,' or on[p]-off[p-1]>.2 for p in pos]; o['cuts at the start of a clause, share']=share(new)
        ends=[p for p in range(1,len(words)) if words[p-1][0][-1:] in '.!?']; o['sentence starts with a cut, share']=share([np.abs(C-(on[p]-.1)).min()<.4 for p in ends]); o['words in a shot 10/50/90']=P([((on>=a-.1)&(on<a+l-.1)).sum() for a,l in zip(t0,g)],d=0)
        o['cut minus start of the next word, ms']=P([(c-on[p])*1000 for c,p in zip(C,pos) if p<len(on) and abs(c-on[p])<.5],d=0); o['cut minus end of the word before, ms']=P([(c-off[p-1])*1000 for c,p in zip(C,pos) if 0<p and abs(c-off[p-1])<1],d=0)
        N=[norm(x[0]) for x in words]; lag=[]
        for s,t in come:
            q=[norm(v) for v in t['text'].split()]; q=[v for v in q if len(v)>3]; a=s['t']+min(t['left'],t['right'])/FPS
            c=[on[i]-0 for i in range(len(N)) if abs(on[i]-a)<4 and any(v==N[i] or (len(v)>5 and v in N[i]) for v in q)]
            if c: lag.append(a-min(c,key=lambda v:abs(v-a)))
        o['text minus its spoken word, s']=P(lag); o['_texts matched to a word']=len(lag)
    if r.get('quick'): o={k:v for k,v in o.items() if not re.search('text|typing|same thing|of these|same picture|before, share|come back',k)}
    return o
def ocr_there():
    try: import rapidocr_onnxruntime, onnxruntime; return True      # noqa: F401
    except Exception: return False
def numbers(video,words=None,quick=False):
    """one video, read once. words: [[word, start, end], ...]"""
    quick=quick or not ocr_there(); a,c,sh,N=read(str(video),not quick)
    if not N or not sh: raise RuntimeError(f'no picture could be read from {video}')
    r=dict(video=str(video),quick=quick,seconds=N/FPS,cuts=[round(x/FPS,3) for x in c],soft=soft(a,c),arrivals=arrivals(a,c),shots=sh)
    for s in r['shots']:
        i=int(round(s['t']*FPS)); j=min(N,i+int(round(s['len']*FPS))); e=max(1,min(5,(j-i)//4)); mean=lambda k,p,q,d=0: round(float(a[k][p:max(p+1,q)].mean()),d)
        s.update(light=mean('L',i,j),colour=mean('C',i,j,1),corner=mean('CR',i,j,2),light_start=mean('L',i+min(1,j-i-1),i+1+e),light_end=mean('L',max(i,j-1-e),j-1 if j-1>i else j),colour_start=mean('C',i+min(1,j-i-1),i+1+e,1),colour_end=mean('C',max(i,j-1-e),j-1 if j-1>i else j,1))
    r['lights']=lights(a['RG'],c,r['arrivals'],N); r['places']=places(a['P']); r['table']=table(r,words); return r
