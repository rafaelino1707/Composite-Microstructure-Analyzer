"""Run exploratory analysis on bundled micrographs; no pooled estimate."""
import argparse
from pathlib import Path
from analysis_core import load_image,Settings,analyze,export_data,write_csv
from presets import suggest
from plots import export_figures

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',default='Micrografia'); p.add_argument('--output',default='results_batch'); p.add_argument('--plots',action='store_true'); a=p.parse_args(); dest=Path(a.output); dest.mkdir(parents=True,exist_ok=True); rows=[]
    for path in sorted(Path(a.input).iterdir()):
        if path.suffix.lower() not in ('.jpg','.jpeg','.png','.tiff','.tif','.webp','.bmp'):continue
        img=load_image(path); pr=suggest(path,img.shape)
        if pr is None: print('Skipped (no preset):',path.name); continue
        s=Settings(um_per_px=pr['bar_um']/pr['bar_px'],roi=pr['roi'],mode=pr['mode']); r=analyze(img,s); r['summary']['calibration_verified']=False; export_data(r,dest/path.stem,path.name)
        if a.plots:export_figures(r,dest/path.stem/'figures')
        rows.append(dict(image=path.name,**{k:v for k,v in r['summary'].items() if k not in ('settings','roi')})); print(path.name, f"area = {r['summary']['area_fraction']*100:.2f}% (exploratory)")
    write_csv(dest/'image_summary.csv',rows)
if __name__=='__main__':main()
