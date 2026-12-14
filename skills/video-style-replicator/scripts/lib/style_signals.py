"""Observable visual traits shared by arbitrary editing devices. No channel-specific palettes."""
import cv2 as cv
import numpy as np


def _camera(frames):
    xy = np.zeros(2)
    zoom = 0.
    travel = 0.
    support = 0
    for a,b in zip(frames,frames[1:]):
        p = cv.goodFeaturesToTrack(a,100,.012,6)
        if p is None or len(p)<10:
            continue
        q,ok,err = cv.calcOpticalFlowPyrLK(a,b,p,None,winSize=(15,15),maxLevel=2)
        good = (ok[:,0]>0)&(err[:,0]<16)
        if good.sum()<10:
            continue
        source=p[good,0]
        if np.ptp(source,axis=0).min()<48:
            continue
        M,mask=cv.estimateAffinePartial2D(source,q[good,0],ransacReprojThreshold=1.6)
        if M is None or mask.mean()<.65:
            continue
        centre=np.array([180.,101.])
        shift=M[:,:2]@centre+M[:,2]-centre
        z=float(np.hypot(*M[0,:2]))
        if .78<z<1.24 and np.linalg.norm(shift)<65:
            support+=1
            zoom+=np.log(z)
            xy+=shift
            travel+=np.linalg.norm(shift)+abs(z-1)*100
    return dict(pan=xy[0],vertical=xy[1],zoom=100*zoom,travel=travel,support=support/max(1,len(frames)-1))


def measure(frames):
    """Sample by progress, so a 15 fps reference can be paired with a 60 fps render."""
    if len(frames)<3:
        raise ValueError("need three or more decoded frames for a motion comparison")
    indices=np.linspace(0,len(frames)-1,min(len(frames),24),dtype=int)
    gray, rows, hues=[],[],[]
    for idx in indices:
        img=cv.resize(frames[idx],(360,202),interpolation=cv.INTER_AREA)
        g=cv.cvtColor(img,cv.COLOR_BGR2GRAY)
        gray.append(g)
        h,s,v=cv.split(cv.cvtColor(img,cv.COLOR_BGR2HSV))
        colorful=(s>84)&(v>84)
        # A thin path or leader line has very little interior after erosion.
        fill=cv.erode(colorful.astype(np.uint8),np.ones((5,5),np.uint8)).mean()
        hist=np.bincount(((h.astype(int)+7)%180//15)[colorful],minlength=12)/g.size
        hues.append(hist)
        edges=cv.Canny(g,45,115)
        grid=cv.resize(edges,(10,6),interpolation=cv.INTER_AREA)
        left,right=grid[:,:5],grid[:,5:]
        # Long parallel strokes describe axes, bars and structural divisions.
        horizontal=cv.morphologyEx(edges,cv.MORPH_OPEN,np.ones((1,25),np.uint8))
        vertical=cv.morphologyEx(edges,cv.MORPH_OPEN,np.ones((21,1),np.uint8))
        lines=np.count_nonzero(horizontal)+np.count_nonzero(vertical)
        mid=g[50:152,90:270]
        corners=g[np.r_[0:25,177:202]][:,np.r_[0:50,310:360]]
        rows.append(dict(light=g.mean(),contrast=g.std(),dark=(g<43).mean(),white=(g>219).mean(),
                         color=colorful.mean(),filled_area=fill,detail=(grid>3).sum(),density=(edges>0).mean(),
                         sides=min((left>3).sum(),(right>3).sum()),lines=lines,
                         vignette=mid.mean()-corners.mean(),texture=np.mean(cv.absdiff(g,cv.GaussianBlur(g,(5,5),0))),
                         rows=np.sum((edges>0).mean(axis=1)>.035)))
    r={k:float(np.median([row[k] for row in rows])) for k in rows[0]}
    diff=np.abs(np.diff(np.array(gray,dtype='int16'),axis=0))
    active=(diff>14).mean(axis=(1,2))
    r.update(_camera(gray))
    tiny = np.array([cv.resize(g,(48,27),interpolation=cv.INTER_AREA) for g in gray], dtype=np.float32)
    distance = np.mean(np.abs(tiny[0]-tiny[-1]))
    # Crossfades contain actual mixtures of the incoming and outgoing pictures.
    middle = np.mean(np.abs(tiny - (tiny[0] + tiny[-1])*.5),axis=(1,2))
    r["blend_error"] = float(middle.min()/distance) if distance>18 else 1.0
    # Project each picture onto the path from A to B. A true dissolve moves
    # mostly one way. A scrolling grid can cross the same midpoint many times.
    v=tiny[-1]-tiny[0]
    progress=((tiny-tiny[0])*v).sum(axis=(1,2))/max(float((v*v).sum()),1.)
    r["blend_travel"]=float(np.abs(np.diff(progress)).sum())
    r.update(activity=np.percentile(active,85), burst=active.max(),
             change=(np.ptp(np.array(gray),axis=0)>23).mean(),
             luma_range=np.ptp([row['light'] for row in rows]),
             accent_growth=np.ptp(hues,axis=0).max(),
             hue_share=np.max(np.median(hues,axis=0)))
    return {k:round(float(v),5) for k,v in r.items()}


def compare(ref, out, categories=()):
    """Only block substantial losses. Neither font identity nor subject relevance is inferred."""
    cats=set(categories)
    issues=[]
    def loss(key, minimum, ratio, message):
        if ref[key]>=minimum and out[key]<ref[key]*ratio:
            issues.append(message)
    if ref["change"]>.004 and out["change"]<max(.0003,min(.01,ref["change"]*.045)):
        issues.append("motion lost: export is effectively frozen during an animated beat")
    if ref["activity"]>.055 and out["activity"]<.003:
        issues.append("motion missing for most of the beat: check timing, layer visibility and holds")
    if (ref['white']>.58 and out['dark']>.58) or (ref['dark']>.58 and out['white']>.58):
        issues.append("light/dark treatment reversed")
    # For authored graphics the canvas and the fraction that stays fixed are
    # compositional choices. Do not apply these constraints to changing footage.
    if cats & {"charts","diagrams","maps","titles","kinetic_text","counters","search","platform_ui"}:
        for tone in ("white","dark"):
            loss(tone,.65,.38,f"lost the dominant {tone} background or negative space")
        if ref["change"] < .035 and out["change"] > .35:
            issues.append("stable canvas replaced by broad movement: inspect camera and layer motion")
        # Long axis-aligned edges are rare on organic, ungridded backgrounds.
        # Require both a large absolute change and many times the original count.
        if cats & {"diagrams","charts","maps"} and ref["lines"]<180 and out["lines"]>max(1500,10*ref["lines"]):
            issues.append("strong new grid or bars on an unruled background: check graphic type")
        if ref["lines"] > 4000 and out["lines"] < .42 * ref["lines"]:
            issues.append("dense grid or ruled structure missing")
        if ref["color"] > .05 and ref["hue_share"] > .04 and out["color"] < ref["color"]*.28:
            issues.append("dominant colour treatment reduced to a minor accent")
    loss("contrast",30,.2,"contrast collapsed: check overlays and late fades")
    if not cats & {"transitions_other","transitions_paper","camera"}:
        # Saturated accents may occupy only a few pixels on a light atlas or dark graph.
        loss("color",.010,.055,"colour accents lost: compare the original palette and emphasis")
    loss("detail",17,.35,"scene detail collapsed: restore the visible subject and supporting material")
    loss("density",.045,.16,"edge content missing: inspect footage, labels and texture")
    if cats & {"charts","diagrams","search","maps","platform_ui","comparisons","framing","comments","screenshots_3d"}:
        loss("lines",320,.18,"missing long edges: inspect diagram geometry, chart bars, frame or interface")
        loss("sides",9,.31,"one side of the composition is empty: check panels and labels")
    if cats & {"titles","typography","kinetic_text","counters","search","comments","segments"}:
        loss("rows",30,.23,"visible lettering or supporting detail occupies too little of the frame")
    if cats & {"transitions_other","transitions_paper","screen_fx","segments"}:
        if ref["blend_error"]<.275 and (out["blend_error"]>.39 or
                (ref["blend_travel"]<1.3 and out["blend_travel"]>2.0)):
            issues.append("dissolve lost: no blend between the outgoing and incoming pictures")
        loss("burst",.29,.21,"missing transition or screen-wide change")
        loss("luma_range",95,.35,"missing bright/dark excursion in the effect")
    if "highlights" in cats or (ref["color"]>.015 and cats & {"maps","charts","arrows_boxes","kinetic_text","diagrams","counters"}):
        loss("accent_growth",.025,.12,"missing animated colour change: inspect the draw-on, fill or emphasis")
    if cats & {"overlays","game_footage","people","screenshots_3d","framing","screen_fx"}:
        loss("texture",3.5,.20,"texture lost: check source detail and compositing")
        loss("vignette",76,.22,"missing edge darkening or subject focus")
    if "maps" in cats:
        loss("filled_area",.004,.2,"filled regions missing: check territorial shading versus a route or pins")
    if "camera" in cats and ref['support']>.55:
        loss('travel',12,.24,"camera move is missing or too small")
        for key,minimum in (('pan',22),('vertical',17),('zoom',7)):
            if abs(ref[key])>minimum and ref[key]*out[key]<=0:
                issues.append(f"{key} direction missing or reversed")
    return issues
