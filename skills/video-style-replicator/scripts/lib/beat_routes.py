"""Reference-driven shot routing. Inventory IDs are opaque and belong to the job."""
import re
from collections import defaultdict
import inventory_labels as inventory

# A production cue can propose a category only if this channel actually uses it.
# Use narrow phrases for dialogue and structured fields for the rest.
CUES = {
    "counters": r"counter|odometer|count up|compteur|million (?:views|subscribers)",
    "charts": r"charts?|graphs?|rankings?|bar race|histogram|graphique|classement",
    "platform_ui": r"channel page|thumbnail grid|video grid|platform ui|app screen|page de chaîne",
    "comments": r"comment(?:s|ed)?|reply thread|commentaire[s]?|chat bubble|message thread",
    "search": r"search bar|type into|search results|barre de recherche",
    "documents": r"announc(?:e[ds]?|ement[s]?|ing)|made (?:it|this) official|official statement|press release|written statement|news article|annonce[s]?|annoncé[e]?|communiqué|officialisé|document scroll",
    "highlights": r"highlighter|highlight sweep|underline|surlignage|souligner",
    "arrows_boxes": r"callout|drawn arrow|red circle|draw a circle|flèche",
    "diagrams": r"node graph|flowchart|diagram|family tree|diagramme|vector field",
    "maps": r"location map|world map|map zoom|route map|animated map|carte géographique|atlas",
    "screenshots_3d": r"floating screenshot|3d screenshot|screenshot stack|capture flottante",
    "comparisons": r"split screen|side by side|versus|before and after|avant après",
    "titles": r"chapter title|chapter card|date title|titre de chapitre",
    "kinetic_text": r"kinetic text|word by word|kinetic captions|typewriter|sous titres animés",
    "people": r"cutout portrait|profile picture|avatar|silhouette|face cam",
    "framing": r"phone mockup|monitor frame|tv frame|picture in picture|crt tv",
    "game_footage": r"gameplay|game footage|in game footage",
    "transitions_paper": r"page turn|paper tear|torn paper|papier déchiré",
    "transitions_other": r"whip pan|crossfade|flash cut|dip to black|wipe transition|fondu enchaîné",
    "screen_fx": r"rgb split|screen shake|scanlines|glitch effect|film burn",
    "overlays": r"light leak|film grain|vignette overlay|dust overlay",
    "segments": r"end card|subscribe reminder|intro sting|sponsor read|appel à l'abonnement",
    "camera": r"camera push|camera pull|camera pan|camera orbit|zoom through",
    "typography": r"font role|typography|type specimen",
    "sound": r"sound design|sfx cue|audio sting",
}
ALIASES = {"chart":"charts", "map":"maps", "counter":"counters","number":"counters",
           "comparison":"comparisons", "chapter":"titles", "title":"titles", "diagram":"diagrams",
           "document":"documents", "comment":"comments", "caption":"kinetic_text",
           "search":"search","transition":"transitions_other","overlay":"overlays"}


def norm(value):
    return re.sub(r"[-_]+", " ", str(value).casefold()).strip()


def index(style, answers=""):
    """Read declared categories, then the inventory. No channel name or colour presets."""
    devices = {d["id"]: d for d in style.get("devices", [])}
    tags = defaultdict(set)
    for category, answer in inventory.parse_categories(answers).items():
        row = inventory.parse_answer(answer)
        if row["state"] == "yes":
            for kind, name in row["outputs"]:
                if kind == "device" and name in devices:
                    tags[name].add(category)
    for name, device in devices.items():
        declared = device.get("categories") or device.get("category") or []
        tags[name].update([declared] if isinstance(declared,str) else declared)
        if not tags[name]:
            identity = norm(name + ' ' + str(device.get("trigger","")))
            if re.search(r"\bdoc(?:ument)? scroll\b", identity):
                tags[name].add("documents")
            for category, pattern in CUES.items():
                if re.search(r"\b(?:"+pattern+r")\b",identity):
                    tags[name].add(category)
            for word in norm(name).split():
                if word in ALIASES:
                    tags[name].add(ALIASES[word])
    return devices, tags


def resolve(text, category, devices, tags):
    choices = [name for name in devices if category in tags[name]]
    if not choices:
        return None
    if len(choices)==1:
        return choices[0]
    # Do not silently select the first device when several techniques share a family.
    tokens = set(norm(text).split())
    ranks = {}
    for name in choices:
        cue = norm(name+" "+str(devices[name].get("trigger","")))
        ranks[name] = len(tokens & {w for w in cue.split() if len(w)>3}) + 4*int(norm(name) in norm(text))
    winners = [name for name in choices if ranks[name]==max(ranks.values())]
    if len(winners)==1:
        return winners[0]
    raise ValueError(f"{category}: choose reference_device by inspecting the examples for {', '.join(choices)}")


def targets(timeline, plan, style, answers=""):
    devices, tags = index(style, answers)
    scenes = plan.get('scenes', []) if isinstance(plan, dict) else []
    planned = plan.get('shots', []) if isinstance(plan, dict) else plan
    by_id = {str(item["id"]): item for item in planned if isinstance(item,dict) and "id" in item}
    result = []
    for i, shot in enumerate(timeline.get("shots", [])):
        a,b = float(shot["start"]),float(shot["end"])
        ident = str(shot.get("id",i))
        spec = {**by_id.get(ident,{}),**shot}
        explicit = spec.get("reference_devices") or spec.get("reference_device")
        names = [explicit] if isinstance(explicit,str) else list(explicit or [])
        if not names and spec.get('device') in devices:
            names = [spec["device"]]
        entries = []
        def add(name, start, end):
            if name not in devices or not re.fullmatch(r"[\w.-]+",name) or name in (".",".."):
                raise ValueError(f"{ident}: invalid or unmeasured reference_device {name!r}")
            if not 0 <= start < end:
                raise ValueError(f"{ident}: invalid reference interval")
            if (name,start,end) not in entries:
                entries.append((name,start,end))
        for name in names:
            add(name,a,b)
        def infer(text, start, end, category=None):
            cats = [category] if category else [k for k,pat in CUES.items() if re.search(r"\b(?:"+pat+r")\b", norm(text))]
            for key in cats:
                if any(key in tags[name] for name,_,_ in entries) and (start,end)==(a,b):
                    continue
                chosen = resolve(text,key,devices,tags)
                if chosen:
                    add(chosen,start,end)
                elif category and spec.get("reference_category"):
                    raise ValueError(f"{ident}: no measured device for category {key}")
        if not names and not spec.get("reference_beats"):
            starts = []
            for item in scenes:
                if isinstance(item,dict):
                    item = [item.get("start"),item.get("id"),item.get("subject",item.get("intent",""))]
                if isinstance(item,list) and len(item)>=3 and isinstance(item[0],(float,int)) and a<=item[0]<b:
                    starts.append((float(item[0]),str(item[2])))
            starts.sort()
            for j,(start,txt) in enumerate(starts):
                infer(txt,start,starts[j+1][0] if j+1<len(starts) else b)
            text = ' '.join(str(spec.get(k,"")) for k in ("intent","subject","anchor","line","template","transition_in"))
            category = spec.get("reference_category") or ALIASES.get(spec.get("type"))
            if category:
                infer(text,a,b,category)
            infer(text,a,b)
        for sub in spec.get("reference_beats",[]):
            start,end=float(sub["start"]),float(sub["end"])
            if start<a-.05 or end>b+.05:
                raise ValueError(f"{ident}: reference beat outside shot")
            add(sub["device"],start,end)
        if not entries and (spec.get("reference_category") or spec.get("type")=="template" or spec.get("techniques")):
            raise ValueError(f"{ident}: assign the measured reference_device for this designed shot")
        techniques=spec.get("techniques",[])
        if isinstance(techniques,str):
            techniques=[techniques]
        if set(techniques)-set(CUES):
            raise ValueError(f"{ident}: unknown technique, use device-catalog keys")
        for name,start,end in entries:
            result.append(dict(shot=ident, start=start,end=end,device=name, trigger=devices[name].get("trigger",""),
                               categories=sorted(tags[name] | set(techniques)),document="documents" in (tags[name] | set(techniques))))
    return result



def pack_targets(style, answers, marks, duration):
    """Prefer exact intervals. Legacy marks name a still at the centre of a beat."""
    devices,tags=index(style,answers)
    result=[]
    for name,device in devices.items():
        mark=marks.get(name)
        if isinstance(mark,dict):
            try:
                a,b=float(mark["start"]),float(mark["end"])
            except (TypeError,KeyError,ValueError) as exc:
                raise ValueError(f"{name}: require numeric start and end in reel_marks.json") from exc
        elif isinstance(mark,(float,int)) and not isinstance(mark,bool):
            if not 0<=mark<duration:
                raise ValueError(f"{name}: timestamp outside the proof reel")
            near_cut=bool(tags[name]&{"transitions_other","transitions_paper","screen_fx"})
            span=min(.55 if near_cut else 1.15, max(.3,float(device.get("duration_s") or 1.0)))
            a,b=max(0,mark-span*.5),min(duration,mark+span*.5)
        else:
            raise ValueError(f"{name}: give its start and end in style/reel_marks.json")
        if not (0<=a<b<=duration+.04) or not re.fullmatch(r"[\w.-]+",name) or name in (".",".."):
            raise ValueError(f"{name}: invalid reel interval or ID")
        result.append(dict(shot="reel",device=name,start=a,end=b,categories=sorted(tags[name]),
                           document="documents" in tags[name]))
    if not result:
        raise ValueError("no devices for reel comparison")
    return result
