"""Source-only audio for proofs, standalone edits and narrated film deliveries."""
from pathlib import Path
import hashlib,json,math,re,subprocess,sys

ORIGINS={"library","field_recording","user_supplied","artist_release"}
BANNED=re.compile(r"\b(?:procedural|synthesi[sz]ed|oscillator|sine\s*wave|code[ -]?generated|tone[ -]?generator|aevalsrc|anoisesrc|lavfi)\b",re.I)

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def audio_id(path):
    info=subprocess.check_output(["ffprobe","-v","error","-select_streams","a","-show_entries","stream=index","-of","csv=p=0",str(path)],text=True)
    if not info.strip():return None
    if len(info.strip().splitlines())!=1: raise ValueError("use one reviewed audio stream")
    return subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(path),"-map","0:a:0","-c:a","copy","-f","hash","-hash","sha256","-"],text=True).strip()

def checked(rows,base):
    if not isinstance(rows,list) or not rows:raise ValueError("missing audio sources")
    result=[]
    for row in rows:
        role=row.get("role")
        if role not in {"music","sfx","voice","ambience"} or row.get("origin") not in ORIGINS:
            raise ValueError("only credited source recordings are allowed. Code-generated audio is blacklisted")
        if role in {"sfx","ambience"} and row["origin"]=="artist_release":
            raise ValueError("effects require a library, user or field recording")
        if not all(str(row.get(k) or "").strip() and "<" not in str(row[k]) for k in ("file","credit","source","license")):
            raise ValueError(f"{Path(str(row.get('file') or 'a row without a file')).name}: audio requires file, credit, source and license")
        if BANNED.search(" ".join(str(row.get(k,"")) for k in ("credit","source","method","origin","file")).replace("_"," ")):
            raise ValueError("code-generated or procedural audio is blacklisted")
        f=(base/row["file"]).resolve()
        if not f.is_file():raise ValueError(f"missing original recording {f}")
        h=digest(f)
        if row.get("sha256",h)!=h:raise ValueError(f"audio asset changed since mix: {f.name}")
        result.append(dict(row,file=str(f),sha256=h))
    return result

def load(manifest):
    p=Path(manifest)
    return checked(json.loads(p.read_text(encoding="utf-8-sig")),p.resolve().parent)

def ensure_used(rows,used):
    listed,heard={(r["role"],Path(r["file"])) for r in rows},{(role,Path(f).resolve()) for role,f in used}
    if listed!=heard:
        name=lambda x:", ".join(sorted(f"{r} {f.name}" for r,f in x)) or "none"
        raise ValueError(f"manifest must match every actual voice, music and SFX input. Heard but not listed: {name(heard-listed)}. Listed but not heard: {name(listed-heard)}")

def receipt(movie):return Path(str(movie)+".audio.json")

def record(movie,rows):
    audio=audio_id(movie)
    if not audio:raise ValueError("no mixed audio stream")
    receipt(movie).write_text(json.dumps(dict(audio=audio,sources=rows),indent=2),encoding="utf-8")

def verify(movie,allow_silent=False):
    a=audio_id(movie)
    if not a:
        if allow_silent:return []
        raise ValueError("audio missing")
    p=receipt(movie)
    if not p.is_file():raise ValueError(f"missing source receipt {p.name}. Rebuild from credited audio")
    doc=json.loads(p.read_text(encoding="utf-8-sig"))
    if doc.get("audio")!=a:raise ValueError("audio changed after source verification")
    rows=doc["sources"]
    if any(not r.get("sha256") for r in rows):raise ValueError("missing source fingerprint")
    return checked(rows,p.parent)

def mux(video,manifest,out):
    rows=load(manifest)
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(video)]))
    cmd=["ffmpeg","-nostdin","-y","-v","error","-i",str(video)]
    filters=[]
    for i,r in enumerate(rows,1):
        start,offset,gain=[float(r.get(k,0)) for k in ("at","offset","gain_db")]
        if not all(map(math.isfinite,(start,offset,gain))) or not 0<=start<duration or offset<0 or abs(gain)>60:
            raise ValueError("invalid cue placement or level")
        length=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",r["file"]]))
        if offset>=length or (r["role"]=="music" and len([m for m in rows if m["role"]=="music"])==1 and length-offset<duration-start-.05):
            raise ValueError("recording too short")
        cmd+=["-ss",str(offset),"-i",r["file"]]
        filters.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,volume={gain}dB,adelay={round(start*1000)}:all=1[a{i}]")
    join="".join(f"[a{i}]" for i in range(1,len(rows)+1))
    fade=min(duration*.12,1.35)
    filters.append(f"{join}amix=inputs={len(rows)}:normalize=0,apad,atrim=duration={duration},afade=t=in:d=0.15,afade=t=out:st={duration-fade}:d={fade},loudnorm=I=-16:LRA=9:TP=-1.8,aresample=48000[m]")
    cmd+=["-filter_complex",";".join(filters),"-map","0:v:0","-map","[m]","-c:v","copy","-c:a","aac","-b:a","224k","-movflags","+faststart","-metadata","comment=Audio credits: "+" | ".join(dict.fromkeys(r['credit']+" / "+r['license'] for r in rows)),str(out)]
    subprocess.run(cmd,check=True)
    record(out,rows)
    verify(out)

if __name__=="__main__":
    if len(sys.argv)==2:verify(sys.argv[1])
    elif len(sys.argv)==4:mux(*sys.argv[1:])
    else:sys.exit("recorded_audio.py VIDEO SOURCES.json OUT.mp4  or  recorded_audio.py OUT.mp4")
