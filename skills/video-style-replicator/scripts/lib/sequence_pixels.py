"""Inspect a timed passage against an independent master and its two-panel export.

No rendering or image generation. Decode for analysis in a shared coordinate
system. A match here still requires a separate content review.
"""
from pathlib import Path
import math
import subprocess
import json
import cv2 as cv
import numpy as np
from sequence_coverage import (asset, check_plan, media_info, read_json, review_notes,
                               selection, verification_id)

W,H = 256,144
MAX_FRAMES = 2400  # bound RAM, longer material is processed in overlapping chunks


def decode(path, first, count, width=W, height=H, crop=None):
    """Use presentation frames, avoiding unreliable container packet counts."""
    filt = [f"trim=start_frame={first}:end_frame={first+count}"]
    if crop:
        filt.append("crop=" + ":".join(str(int(v)) for v in crop))
    filt.append(f"scale={width}:{height}:flags=area")
    p = subprocess.run(["ffmpeg","-v","error","-threads","3","-filter_threads","1",
        "-i",str(path),"-map","0:v:0","-an","-vf",",".join(filt),"-fps_mode","passthrough",
        "-f","rawvideo","-pix_fmt","bgr24","-"],capture_output=True,timeout=420)
    if p.returncode or len(p.stdout) != count*width*height*3:
        raise ValueError(f"{path.name}: incomplete decode at frame {first} ({len(p.stdout)//(width*height*3)}/{count})")
    return np.frombuffer(p.stdout,np.uint8).reshape((count,height,width,3))


def sample(path, t, photo=False):
    if photo:
        frame = cv.imread(str(path))
        if frame is None:
            raise ValueError(f"unreadable image {path.name}")
        return cv.resize(frame,(W,H),interpolation=cv.INTER_AREA)
    cmd = ["ffmpeg","-v","error","-threads","2","-filter_threads","1","-ss",str(t),
           "-i",str(path),"-an","-frames:v","1","-vf",f"scale={W}:{H}:flags=area",
           "-pix_fmt","bgr24","-f","rawvideo","-"]
    raw = subprocess.check_output(cmd,timeout=90)
    if len(raw) != W*H*3:
        raise ValueError(f"{path.name} no source frame at {t}s")
    return np.frombuffer(raw,np.uint8).reshape(H,W,3)


def related(a,b):
    # Direct match for uncropped plates, local features for pans, crops and grades.
    aa,bb = (cv.cvtColor(im,cv.COLOR_BGR2GRAY) for im in (a,b))
    if min(aa.std(),bb.std()) < 4:
        return False
    if np.corrcoef(aa.ravel(),bb.ravel())[0,1] > .82:
        return True
    detect = cv.SIFT_create(contrastThreshold=0.018)
    (pa,da),(pb,db) = [detect.detectAndCompute(im,None) for im in (aa,bb)]
    if da is None or db is None or len(db)<2:
        return False
    match = [m for m,n in cv.BFMatcher().knnMatch(da,db,k=2) if m.distance < .75*n.distance]
    if len(match)<6:
        return False
    left = np.float32([pa[m.queryIdx].pt for m in match])
    right = np.float32([pb[m.trainIdx].pt for m in match])
    matrix, hits = cv.estimateAffinePartial2D(left,right,ransacReprojThreshold=3)
    return bool(matrix is not None and hits.sum() >= 6 and hits.mean() >= .4)


def mask(frames, probe):
    if probe["mode"]=="color":
        color = str(probe["rgb"]).lstrip("#")
        if len(color)!=6:
            raise ValueError("use a six digit RGB sample")
        target = np.array(list(bytes.fromhex(color))[::-1],np.int16)
        tol = int(probe.get("tolerance",64))
        if not 0 < tol <= 100:
            raise ValueError("color tolerance must be 1–100")
        return np.max(np.abs(frames.astype(np.int16)-target),axis=3) <= tol
    if probe["mode"]=="dark":
        return np.max(frames,axis=3)<78
    if probe["mode"]=="bright":
        return np.min(frames,axis=3)>168
    raise ValueError("unknown mask")


def movement(frames):
    x = frames.astype(np.float32)
    return np.abs(np.diff(x,axis=0)).mean(axis=(1,2,3))


def probe_result(ref, out, probe, start, fps):
    x,y,w,h = probe["roi"]
    x0,y0,x1,y1 = round(x*W),round(y*H),round((x+w)*W),round((y+h)*H)
    ref,out = [z[:,y0:y1,x0:x1,:] for z in (ref,out)]
    if min(ref.shape[:3])<2:
        raise ValueError("empty or too short probe")
    errors, info = [],{"frames":int(len(ref))}
    mode = probe["mode"]
    if mode in {"color","bright","dark"}:
        r,o = [mask(z,probe) for z in (ref,out)]
        rs,os = (s.sum(axis=(1,2)) for s in (r,o))
        threshold = max(4,0.07*np.max(rs))
        valid = rs>=threshold
        if not valid.any():
            return ["the selected source region contains no traceable feature"],info
        presence = float(np.mean((os>=threshold*.6)[valid]))
        info["presence"]=round(presence,4)
        if presence < .96:
            errors.append(f"layer missing during {(1-presence)*100:.1f}% of visible frames")
        first = int(np.argmax(valid))
        first_out = int(np.argmax(os>=threshold*.6)) if np.max(os)>=threshold*.6 else len(os)
        last = len(rs)-1-int(np.argmax(valid[::-1]))
        last_out = len(os)-1-int(np.argmax((os>=threshold*.6)[::-1])) if np.max(os)>=threshold*.6 else -1
        info["entry_delta_frames"]=first_out-first
        info["exit_delta_frames"]=last_out-last
        if max(abs(first_out-first),abs(last_out-last))>max(2,round(fps*.1)):
            errors.append("entry or exit timing differs")
        # A silhouette or label is allowed small differences in type and shape.
        reliable = valid & (rs>=np.max(rs)*.24)
        scores, displacement, ratios = [],[],[]
        k = cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5))
        for i in np.flatnonzero(reliable):
            a,b = r[i].astype("uint8"),o[i].astype("uint8")
            scores.append(min((cv.dilate(a,k)*b).sum()/max(os[i],1),
                              (cv.dilate(b,k)*a).sum()/max(rs[i],1)))
            ratios.append(os[i]/rs[i])
            if os[i]:
                ay,ax = np.nonzero(a)
                by,bx = np.nonzero(b)
                displacement.append(math.hypot(ax.mean()-bx.mean(),ay.mean()-by.mean()))
            else:
                displacement.append(W)
        overlap = float(np.percentile(scores,10))
        err = float(np.percentile(displacement,95))
        ratio = float(np.median(ratios))
        info.update(overlap_p10=round(overlap,3),center_error_p95_pct_width=round(100*err/W,3),area_ratio=round(ratio,3))
        if overlap < .65 or err > W*.04 or not .52 < ratio < 1.8:
            errors.append("feature position, scale or silhouette differs")
    elif mode=="structure":
        # Detect extra graphics even when they were left out of the cue list.
        err = np.mean(np.abs(ref.astype("int16")-out),axis=3)
        excess = (err>55).mean(axis=(1,2))
        info["worst_changed_area"]=round(float(excess.max()),4)
        if np.max(excess)>.135 or np.mean(excess)>.055:
            errors.append("unexplained visual changes across the designed frame")
        # Small local omissions can hide inside a low full-frame mean.
        regions = np.asarray([cv.resize((a>55).astype("float32"),(12,7),interpolation=cv.INTER_AREA) for a in err])
        hot = regions.max(axis=(1,2))
        dwell = min(len(hot),max(3,round(fps*.15)))
        if np.max(np.convolve(hot,np.ones(dwell)/dwell,"valid"))>.65:
            errors.append("persistent local addition or omission in the graphic")
    elif mode=="motion":
        if np.mean(movement(ref)) < .05 or np.mean(movement(out))<.05:
            errors.append("moving source or result is effectively frozen")
    else:
        raise ValueError("unknown probe")
    for a,b in probe.get("moves",[]):
        lo,hi = round((a-start)*fps),round((b-start)*fps)
        if lo<0 or hi>len(ref)+1 or hi-lo<3:
            raise ValueError("move outside the sampled interval")
        r,o = [movement(z[lo:hi]) for z in (ref,out)]
        if r.sum() < .08:
            errors.append(f"no measurable reference action at {a:.2f}s")
            continue
        ratio = float(o.sum()/r.sum())
        delta = float(np.abs(np.cumsum(r/r.sum())-np.cumsum(o/max(.001,o.sum()))).mean())
        info.setdefault("moves",[]).append(dict(start=a,end=b,energy_ratio=round(ratio,3),timing_error=round(delta,3)))
        if not .30 <= ratio <= 3.2 or delta > .20:
            errors.append(f"motion missing or mistimed at {a:.2f}s")
    return errors,info


def compare_panels(movie,reference,montage):
    """Judge both sides, including orientation and sync, not just file existence."""
    left,right = np.split(montage,2,axis=2)
    issues,results = [],{}
    for k,target,panel in (("ours",movie,left),("theirs",reference,right)):
        d = np.mean(np.abs(target.astype(np.int16)-panel),axis=(1,2,3))
        results[k] = round(float(np.percentile(d,99)),3)
        if results[k]>8 or d.max()>22:
            issues.append(f"{k} panel does not follow its source")
    return issues,results


def check(st,paths):
    doc = check_plan(st,paths)
    folder, master = paths(st,"review"),paths(st,"final")
    paired = paths(st,"out")/"comparison.mp4"
    source,start,end,rfps = selection(st)
    project = paths(st,"project")
    for path in [master,paired]:
        if not path.is_file():
            raise ValueError(f"missing {path.name}")
    rows = doc["shots"]+doc["layers"]
    fps = doc["fps"]
    length = round((end-start)*fps)
    for path in [master,paired]:
        dur,rate = media_info(path)
        if abs(dur-(end-start))>.5/fps or abs(rate-fps)>.001:
            raise ValueError(f"{path.name}: duration or cadence differs from the plan")
    signature = verification_id(master, [doc,st["range"]], [paired,Path(__file__),Path(__file__).with_name("sequence_coverage.py")])
    folder.mkdir(exist_ok=True,parents=True)
    file = folder/"sequence-metrics.json"
    if file.exists():
        cache = read_json(file)
        if cache.get("signature")==signature:
            return cache["issues"] + review_notes(folder,signature,rows)
    issues=[]
    metrics = dict(signature=signature,frames=length,checks={},panels=[],issues=issues)
    # Choose samples by presentation time. Aligned rates such as 29.97 and 30
    # are conformed frame for frame if the selected spans have the same count.
    ref_count = round((end-start)*rfps)
    first = round(start*rfps)
    indices = np.minimum(ref_count-1,np.floor(np.arange(length)*ref_count/length+.5).astype("int32"))
    cv.setNumThreads(2)
    for off in range(0,length,MAX_FRAMES):
        stop = min(off+MAX_FRAMES,length)
        want = indices[off:stop]
        raw = decode(source,first+int(want[0]),int(want[-1]-want[0]+1))
        ref = raw[want-want[0]]
        out = decode(master,off,stop-off)
        pair = decode(paired,off,stop-off,2*W,H,doc.get("panels_crop"))
        errors,panels = compare_panels(out,ref,pair)
        issues.extend(errors)
        metrics["panels"].append(panels)
        del pair,raw
        for row in rows:
            lo,hi = round(row["start"]*fps),round(row["end"]*fps)
            if hi<=off or lo>=stop:
                continue
            key=row["id"]
            here=metrics["checks"].setdefault(key,dict(frames=0))
            begin,finish=max(lo,off),min(hi,stop)
            here["frames"]+=finish-begin
            a,b=begin-off,finish-off
            if row["kind"] in {"footage","photo"}:
                path = asset(project,doc["assets"][row["assets"][0]]["file"])
                for sec,original in row["samples"]:
                    i=round(sec*fps)-off
                    if 0<=i<len(out):
                        match = related(sample(path,original,row["kind"]=="photo"),out[i])
                        here.setdefault("source_samples",[]).append([sec,original,match])
                        if not match:
                            issues.append(f"{key}: {sec:.3f}s does not match credited media")
                if b-a>3:
                    distance = np.mean(np.abs(ref[a:b].astype(np.int16)-out[a:b]),axis=(1,2,3))
                    if np.median(distance)<3:
                        issues.append(f"{key}: possible reuse of the reference in our picture")
                    if row["kind"]=="footage" and np.mean(movement(out[a:b]))<.45:
                        issues.append(f"{key}: camera action replaced with a still")
            if row.get("probe") and b-a>=2:
                p=dict(row["probe"])
                p["moves"]=[(max(u,begin/fps),min(v,finish/fps)) for u,v in p.get("moves",[])
                            if min(round(v*fps),finish)-max(round(u*fps),begin)>=3]
                errs,info=probe_result(ref[a:b],out[a:b],p,begin/fps,fps)
                here.setdefault("regions",[]).append(info)
                issues += [f"{key}: {e}" for e in errs]
        del out,ref
    file.write_text(json.dumps(metrics,indent=2),encoding="utf-8")
    return issues + review_notes(folder,signature,rows)
