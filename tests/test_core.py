import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
from analysis_core import Settings,analyze,load_image
from presets import suggest
from scipy.ndimage import gaussian_filter
class TestCore(unittest.TestCase):
    def test_synthetic_disks(self):
        y,x=np.ogrid[:240,:240]; mask=np.zeros((240,240),bool)
        for cy in range(20,240,40):
            for cx in range(20,240,40):mask|=(x-cx)**2+(y-cy)**2<=14**2
        g=(40+180*mask).astype(np.uint8); image=np.repeat(g[...,None],3,axis=2)
        r=analyze(image,Settings(um_per_px=.25,diameter_um=7,min_area_um2=.25,samples=200)); s=r['summary']; self.assertLess(abs(s['area_fraction']-mask.mean()),.015); self.assertEqual(s['accepted'],36); self.assertAlmostEqual(s['diameter_mean_um'],7,delta=.25); self.assertLess(abs(s['line_fraction']-mask.mean()),.05); self.assertLess(abs(s['point_fraction']-mask.mean()),.05)
    def test_all_images(self):
        files=sorted((Path(__file__).resolve().parents[1]/'Micrografia').glob('*.webp')); self.assertEqual(len(files),11)
        for p in files:
            with self.subTest(p=p.name):
                a=load_image(p); z=suggest(p,a.shape); r=analyze(a,Settings(um_per_px=z['bar_um']/z['bar_px'],roi=z['roi'],mode=z['mode'])); self.assertTrue(0<r['summary']['area_fraction']<1); self.assertTrue(np.all(np.isfinite(r['local']))); self.assertEqual(r['labels'] is None,z['mode']!='Transverse')
    def test_invalid_scale(self):
        with self.assertRaises(ValueError):analyze(np.zeros((40,40,3),np.uint8),Settings(um_per_px=0))
if __name__=='__main__':unittest.main()
