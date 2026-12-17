# Preview uploads: 1920 x 1440 px. Scale values below are legacy
# compatibility hints only; GUI and batch measure the actual image.
# ROIs are exploratory user-editable rectangles selected visually; not randomized.
SAMPLE_ROIS={
 '005x_01':(150,0,1900,1370),'005x_02':(0,0,1770,1370),
 '010x_01':(20,0,1900,1370),'020x_01':(30,0,1850,1370),
 '050x_01':(645,570,1170,1320),'050x_02':(720,550,1190,1300),
 '050x_03':(820,500,1300,1060),'050x_04':(360,420,1300,1020),
 '050x_05':(360,100,1000,700),'050x_06':(1010,300,1460,1030),
 '100x_01':(30,30,1880,1370)}
SCALE={'005':200,'010':100,'020':50,'050':20,'100':10}
def suggest(path,shape):
    from pathlib import Path
    key=Path(path).stem; h,w=shape[:2]
    if key not in SAMPLE_ROIS: return None
    a=SAMPLE_ROIS[key]; roi=tuple(round(v*(w/1920 if i%2==0 else h/1440)) for i,v in enumerate(a)); return dict(roi=roi,bar_um=SCALE[key[:3]],bar_px=136*w/1920,mode='Transverse' if key.startswith(('050','100')) else 'Mixed / architecture')
