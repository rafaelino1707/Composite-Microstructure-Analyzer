"""Run exploratory analysis on bundled micrographs; no pooled estimate."""
import argparse
from pathlib import Path
from analysis_core import load_image,Settings,analyze,export_data,write_csv
from presets import suggest
from calibration import detect_scale,exclude_scale
from plots import export_figures

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',default=str(ROOT/'Micrografia')); p.add_argument('--output',default=str(ROOT/'results_batch')); p.add_argument('--plots',action='store_true'); a=p.parse_args(); dest=Path(a.output); dest.mkdir(parents=True,exist_ok=True); rows=[]
    for path in sorted(Path(a.input).iterdir()):
        if path.suffix.lower() not in ('.jpg','.jpeg','.png','.tiff','.tif','.webp','.bmp'):continue
        img=load_image(path); pr=suggest(path,img.shape)
        if pr is None: print('Skipped (no preset):',path.name); continue
        scale=detect_scale(img)
        if scale is None or scale.um_per_px is None:
            print('Skipped (scale not confidently read):',path.name); continue
        roi=exclude_scale(pr['roi'],scale.box)
        if roi is None: print('Skipped (invalid ROI):',path.name); continue
        s=Settings(um_per_px=scale.um_per_px,roi=roi,mode=pr['mode'])
        r=analyze(img,s)
        r['summary'].update(calibration_verified=False,calibration_method=scale.method,
                            calibration_bar_um=scale.bar_um,calibration_bar_px=scale.bar_px,
                            scale_label_similarity=scale.similarity,scale_label_margin=scale.margin,
                            scale_label_box=list(scale.box))
        export_data(r,dest/path.stem,path.name)
        if a.plots:export_figures(r,dest/path.stem/'figures')
        rows.append(dict(image=path.name,**{k:v for k,v in r['summary'].items() if k not in ('settings','roi')})); print(path.name, f"area = {r['summary']['area_fraction']*100:.2f}% (exploratory)")
    write_csv(dest/'image_summary.csv',rows)
if __name__=='__main__':main()
