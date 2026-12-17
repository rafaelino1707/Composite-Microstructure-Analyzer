"""CMA: reproducible 2D stereology and exploratory spatial statistics."""
from dataclasses import dataclass, asdict
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree, Voronoi, QhullError
from skimage import filters, morphology, measure, segmentation, feature
from PIL import Image
from pathlib import Path
import csv, json

@dataclass
class Settings:
    um_per_px: float = 20/136
    roi: tuple = (0,0,0,0) # x0,y0,x1,y1 (exclusive)
    mode: str = 'Transverse'
    method: str = 'Otsu'
    offset: float = 0.0 # normalized intensity, [-1,1]
    bright: bool = True
    correction: bool = False
    background_um: float = 35.
    adaptive_um: float = 30.
    min_area_um2: float = 1.
    diameter_um: float = 7.
    window_um: float = 30.
    seed: int = 42
    samples: int = 150

def load_image(path):
    return np.asarray(Image.open(path).convert('RGB'))

def crop_image(image,roi):
    h,w=image.shape[:2]; x0,y0,x1,y1=map(int,roi)
    if x1==0 and y1==0: x0,y0,x1,y1=0,0,w,h
    x0=max(0,x0); y0=max(0,y0); x1=min(w,x1); y1=min(h,y1)
    if x1-x0<16 or y1-y0<16: raise ValueError('ROI must be at least 16 × 16 px.')
    return image[y0:y1,x0:x1], (x0,y0,x1,y1)

def preprocess(rgb,s):
    g=(rgb.astype(np.float32)/255) @ np.array([.2126,.7152,.0722],np.float32)
    if not s.bright: g=1-g
    g=ndi.gaussian_filter(g,.65)
    if s.correction:
        bg=ndi.gaussian_filter(g,max(2,s.background_um/s.um_per_px/3))
        g=np.clip(g-bg+np.median(bg),0,1)
    return g

def mask_for(g,s,offset=None):
    off=s.offset if offset is None else offset
    if np.ptp(g)<1e-5: raise ValueError('Image has insufficient intensity contrast.')
    if s.method=='Adaptive':
        threshold=ndi.gaussian_filter(g,max(1,s.adaptive_um/s.um_per_px/6))+off
    else: threshold=filters.threshold_otsu(g)+off
    raw=g>threshold
    minimum=max(1,int(np.ceil(s.min_area_um2/s.um_per_px**2)))
    if minimum>1:
        labels,n=ndi.label(raw); counts=np.bincount(labels.ravel()); keep=counts>=minimum; keep[0]=False; mask=keep[labels]
    else: mask=raw
    return mask,float(np.median(threshold))

def convergence(mask,scale,rng,samples):
    h,w=mask.shape; m=min(h,w); sides=np.unique(np.maximum(4,np.round(np.geomspace(max(4,min(m,round(10/scale))),m,9)).astype(int)))
    integ=np.pad(mask.astype(np.int64),((1,0),(1,0))).cumsum(0).cumsum(1)
    out=[]
    for k in sides:
        x=rng.integers(0,w-k+1,samples); y=rng.integers(0,h-k+1,samples)
        z=(integ[y+k,x+k]-integ[y,x+k]-integ[y+k,x]+integ[y,x])/k**2
        out.append(dict(side_um=k*scale,area_um2=(k*scale)**2,mean=float(z.mean()),std=float(z.std(ddof=1)),p05=float(np.quantile(z,.05)),p95=float(np.quantile(z,.95))))
    return out

def instances(mask,s):
    dist=ndi.distance_transform_edt(mask)
    min_dist=max(2,round(s.diameter_um/s.um_per_px*.37))
    peaks=feature.peak_local_max(dist,min_distance=min_dist,threshold_abs=max(1,s.diameter_um/s.um_per_px*.12),labels=mask,exclude_border=False)
    markers=np.zeros(mask.shape,np.int32)
    if len(peaks): markers[tuple(peaks.T)]=np.arange(1,len(peaks)+1)
    # Add a seed for components too small to contain a qualifying peak.
    cc=measure.label(mask); missing=set(np.unique(cc))-set(cc[markers>0])- {0}
    for reg in measure.regionprops(cc):
        if reg.label in missing:
            y,x=reg.coords[np.argmax(dist[tuple(reg.coords.T)])]; markers[y,x]=markers.max()+1
    lab=segmentation.watershed(-dist,markers,mask=mask)
    rows=[]; h,w=mask.shape; q=s.um_per_px
    for p in measure.regionprops(lab):
        y0,x0,y1,x1=p.bbox; edge=(x0==0 or y0==0 or x1==w or y1==h)
        d=p.equivalent_diameter_area*q; perimeter=p.perimeter_crofton*q
        circ=4*np.pi*p.area*q*q/perimeter**2 if perimeter else 0
        # geometry screening, not an assertion of physical fibre identity
        valid=not edge and .45*s.diameter_um<=d<=1.65*s.diameter_um and p.eccentricity<=.88 and circ>=.45
        rows.append(dict(id=int(p.label),x_px=float(p.centroid[1]),y_px=float(p.centroid[0]),x_um=float(p.centroid[1]*q),y_um=float(p.centroid[0]*q),area_um2=float(p.area*q*q),diameter_um=float(d),minor_axis_um=float(p.axis_minor_length*q),major_axis_um=float(p.axis_major_length*q),circularity=float(circ),eccentricity=float(p.eccentricity),edge=bool(edge),accepted=bool(valid),nn_um=None,nn2_um=None,voronoi_area_um2=None))
    good=[r for r in rows if r['accepted']]; pts=np.array([[r['x_um'],r['y_um']] for r in good]).reshape(-1,2)
    vor=None
    if len(pts)>=2:
        ds,_=cKDTree(pts).query(pts,k=min(3,len(pts)))
        for i,r in enumerate(good):
            r['nn_um']=float(ds[i,1]); r['nn2_um']=float(ds[i,2]) if len(pts)>=3 else None
    if len(pts)>=4:
        try:
            vor=Voronoi(pts)
            for i,r in enumerate(good):
                region=vor.regions[vor.point_region[i]]
                if region and -1 not in region:
                    v=vor.vertices[region]
                    if np.all(v>=0) and np.all(v[:,0]<=w*q) and np.all(v[:,1]<=h*q):
                        r['voronoi_area_um2']=float(.5*abs(np.dot(v[:,0],np.roll(v[:,1],1))-np.dot(v[:,1],np.roll(v[:,0],1))))
        except QhullError: pass
    return lab,rows,pts,vor

def analyze(image,s):
    if not np.isfinite(s.um_per_px) or s.um_per_px<=0: raise ValueError('Calibration must be positive.')
    for val in (s.diameter_um,s.window_um,s.adaptive_um,s.background_um):
        if not np.isfinite(val) or val<=0: raise ValueError('Physical lengths must be positive.')
    if not np.isfinite(s.offset) or abs(s.offset)>.5 or s.min_area_um2<0 or not 10<=s.samples<=10000: raise ValueError('Invalid analysis settings.')
    rgb,roi=crop_image(image,s.roi); g=preprocess(rgb,s); mask,th=mask_for(g,s); h,w=mask.shape; q=s.um_per_px
    rng=np.random.default_rng(s.seed)
    n=s.samples; yi=rng.integers(h,size=n); xi=rng.integers(w,size=n)
    # ratio of all intercept lengths; weighting by line length
    lineh=mask[yi,:].mean(1); linev=mask[:,xi].mean(0)
    line=(lineh.sum()*w+linev.sum()*h)/(n*(w+h))
    point=mask[rng.integers(h,size=n*10),rng.integers(w,size=n*10)].mean()
    k=max(1,min(min(h,w),round(s.window_um/q)))
    local=ndi.uniform_filter(mask.astype(np.float32),size=k,mode='constant',cval=0)
    denom=ndi.uniform_filter(np.ones(mask.shape,np.float32),size=k,mode='constant',cval=0)
    local=np.clip(local/np.maximum(denom,1e-8),0,1)
    # Relative focus indicator; not a calibrated blur classifier.
    focus=ndi.uniform_filter(ndi.laplace(g)**2,size=max(5,min(101,round(15/q))))
    conv=convergence(mask,q,rng,n)
    sens=[]
    for o in np.linspace(s.offset-.06,s.offset+.06,9):
        m,_=mask_for(g,s,float(o)); sens.append(dict(offset=float(o),area_fraction=float(m.mean())))
    lab,rows,pts,vor=(None,[],np.empty((0,2)),None)
    if s.mode=='Transverse': lab,rows,pts,vor=instances(mask,s)
    good=[r for r in rows if r['accepted']]; diam=np.array([r['diameter_um'] for r in good])
    nn=np.array([r['nn_um'] for r in good if r['nn_um'] is not None])
    def mean(a): return float(a.mean()) if len(a) else None
    summary=dict(area_fraction=float(mask.mean()),line_fraction=float(line),line_horizontal=float(lineh.mean()),line_vertical=float(linev.mean()),point_fraction=float(point),roi_area_um2=float(h*w*q*q),threshold_median=th,window_actual_um=k*q,detected=len(rows),accepted=len(good),diameter_mean_um=mean(diam),diameter_sd_um=float(diam.std(ddof=1)) if len(diam)>1 else None,nn_mean_um=mean(nn),focus_mean=float(focus.mean()),roi=list(roi),um_per_px=q,mode=s.mode,method=s.method,settings=asdict(s))
    return dict(rgb=rgb,gray=g,mask=mask,local=local,focus=focus,labels=lab,rows=rows,pts=pts,vor=vor,convergence=conv,sensitivity=sens,summary=summary,profile=mask.mean(0),lineh=lineh,linev=linev)

def write_csv(path,rows,fields=None):
    if fields is None: fields=list(rows[0]) if rows else ['no_data']
    with open(path,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(rows)

def export_data(result,folder,source=''):
    p=Path(folder); p.mkdir(parents=True,exist_ok=True); r=result; s=dict(r['summary'],source=str(source))
    (p/'summary.json').write_text(json.dumps(s,indent=2,allow_nan=False),encoding='utf-8')
    write_csv(p/'summary.csv',[{k:v for k,v in s.items() if k not in ('settings','roi')}]); write_csv(p/'fibres.csv',r['rows']); write_csv(p/'convergence.csv',r['convergence']); write_csv(p/'sensitivity.csv',r['sensitivity'])
    write_csv(p/'profile.csv',[dict(x_um=i*s['um_per_px'],area_fraction=float(v)) for i,v in enumerate(r['profile'])]); write_csv(p/'line_samples.csv',[dict(index=i,horizontal=float(a),vertical=float(b)) for i,(a,b) in enumerate(zip(r['lineh'],r['linev']))])
    Image.fromarray(r['mask'].astype(np.uint8)*255).save(p/'mask.png')
    Image.fromarray(r['rgb']).save(p/'roi.png')
    np.save(p/'local_fraction.npy',r['local']); np.save(p/'focus_indicator.npy',r['focus'])
    if r['labels'] is not None: np.save(p/'labels.npy',r['labels'])
