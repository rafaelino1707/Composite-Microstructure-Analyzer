"""Image-based scale-bar calibration for white rectangular microscope labels.

The geometry is measured in the original image, not the filename or ROI.
Text recognition is deliberately conservative: five known, labelled glyph
templates for the ZEISS/Olympus recording format; unsupported text is left
for manual entry. A match score is a similarity, not a probability.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

@dataclass(frozen=True)
class ScaleDetection:
    box: tuple                  # enclosing annotation, including padding
    endpoints: tuple            # ((x0,y0),(x1,y1)), source pixels
    bar_px: float
    bar_um: float | None
    similarity: float
    margin: float
    method: str

    @property
    def um_per_px(self):
        return None if self.bar_um is None else self.bar_um / self.bar_px

def _longest_run(row):
    e = np.flatnonzero(np.diff(np.r_[False, row, False].astype(np.int8)))
    if not len(e):
        return None
    a, b = e[::2], e[1::2]
    i = int(np.argmax(b-a))
    return int(a[i]), int(b[i]-1)

def _geometry(rgb):
    """Return candidate white interior and the longest internal black line."""
    h, w = rgb.shape[:2]
    xoff, yoff = int(.55*w), int(.65*h)
    corner = rgb[yoff:, xoff:, :3]
    white = (corner.min(axis=2) > 220) & (np.ptp(corner, axis=2) < 30)
    labels, _ = ndi.label(white)
    counts = np.bincount(labels.ravel())
    gray = np.asarray(Image.fromarray(corner).convert('L'))
    candidates = []
    for i, sl in enumerate(ndi.find_objects(labels), 1):
        if sl is None:
            continue
        sy,sx = sl
        bh, bw = sy.stop-sy.start, sx.stop-sx.start
        if not (bw >= 35 and bh >= 9 and 2.5 <= bw/bh <= 5.8
                and counts[i]/(bw*bh) >= .53 and bw <= .45*w):
            continue
        local = gray[sy,sx]
        # Ensure the light patch has the printed dark border; do not
        # confuse a bright microstructural region with an annotation.
        if sy.start < 1 or sx.start < 1 or sy.stop >= gray.shape[0] or sx.stop >= gray.shape[1]:
            continue
        outer = [gray[sy.start-1,sx],gray[sy.stop,sx],
                 gray[sy,sx.start-1],gray[sy,sx.stop]]
        border = np.mean([np.mean(side < 160) for side in outer])
        if border < .60:
            continue
        lines = []
        for iy,row in enumerate(local[:max(2,round(.32*bh))]):
            lr = _longest_run(row < 135)
            if lr is None:
                continue
            a,b = lr
            length = b-a+1
            if .74*bw <= length <= .98*bw and a >= 1 and b <= bw-2:
                lines.append((iy,a,b,length))
        if not lines:
            continue
        mx = max(line[3] for line in lines)
        chosen = np.asarray([line for line in lines if line[3]>=mx-1])
        iy,a,b = np.median(chosen[:,:3],axis=0)
        if b-a <= 0:
            continue
        # The line must be below the top border, with short dark end ticks
        # not required (some instruments omit tick marks).
        x0,y0=xoff+sx.start,yoff+sy.start
        box=(x0,y0,xoff+sx.stop,yoff+sy.stop)
        score=border+.5*(mx/bw)+.10*(x0/w+y0/h)
        candidates.append((score,box,((float(x0+a),float(y0+iy)),(float(x0+b),float(y0+iy)))))
    if not candidates:
        return None
    candidates.sort(key=lambda c:c[0], reverse=True)
    if len(candidates)>1 and candidates[0][0]-candidates[1][0]<.10:
        return None
    return candidates[0][1:]

def _text_bitmap(rgb, box):
    x0,y0,x1,y1=box
    patch=Image.fromarray(rgb[y0:y1,x0:x1,:3]).convert('L')
    patch=patch.resize((148,36),Image.Resampling.BILINEAR)
    # The complete label is matched, including its micrometre unit.
    return np.asarray(patch)[12:35,10:138] < 160

@lru_cache(maxsize=1)
def _templates():
    with np.load(Path(__file__).with_name('scale_templates.npz'),allow_pickle=False) as data:
        return data['values'],data['bitmaps'].astype(bool)

def _recognize(bitmap):
    values, patterns = _templates()
    scores=[]
    # Translation tolerance for a few pixels of interpolation/compression.
    for ref in patterns:
        best=0.
        for dy in (-2,-1,0,1,2):
            for dx in (-2,-1,0,1,2):
                moved=ndi.shift(bitmap.astype(np.uint8),(dy,dx),order=0,
                                mode='constant',cval=0,prefilter=False).astype(bool)
                den=ref.sum()+moved.sum()
                if den:
                    best=max(best,float(2*np.count_nonzero(ref&moved)/den))
        scores.append(best)
    order=np.argsort(scores)[::-1]
    first,second=int(order[0]),int(order[1])
    score=scores[first]; margin=score-scores[second]
    if score>=.83 and margin>=.075:
        return float(values[first]),score,margin
    return None,score,margin

def detect_scale(image):
    """Return geometry and a suggested scale value, or None without a box."""
    rgb=np.asarray(image)
    if rgb.ndim!=3 or rgb.shape[2]<3:
        return None
    geometry=_geometry(rgb)
    if geometry is None:
        return None
    inner,endpoints=geometry
    value,score,margin=_recognize(_text_bitmap(rgb,inner))
    x0,y0,x1,y1=inner; h,w=rgb.shape[:2]
    pad=max(3,round((x1-x0)*.05))
    box=(max(0,x0-pad),max(0,y0-pad),min(w,x1+pad),min(h,y1+pad))
    px=abs(endpoints[1][0]-endpoints[0][0])
    method='auto/template' if value is not None else 'auto/geometry-only'
    return ScaleDetection(box,endpoints,px,value,score,margin,method)

def overlaps(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]

def exclude_scale(roi,box):
    """Largest axis-aligned subrect of ROI which excludes annotation."""
    if box is None or not overlaps(roi,box):
        return tuple(roi)
    x,y,x1,y1=roi; a,b,c,d=box
    choices=[(x,y,x1,min(y1,b)),(x,max(y,d),x1,y1),
             (x,y,min(x1,a),y1),(max(x,c),y,x1,y1)]
    choices=[q for q in choices if q[2]-q[0]>=16 and q[3]-q[1]>=16]
    return max(choices,key=lambda q:(q[2]-q[0])*(q[3]-q[1])) if choices else None
