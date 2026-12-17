import sys,unittest,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
from PIL import Image,ImageDraw
from calibration import detect_scale,exclude_scale,overlaps

ROOT=Path(__file__).resolve().parents[1]
VALUES={'005':200,'010':100,'020':50,'050':20,'100':10}
class TestCalibration(unittest.TestCase):
    def files(self):
        return sorted((ROOT/'Micrografia').glob('*.webp'))
    def test_all_originals(self):
        self.assertEqual(len(self.files()),11)
        for p in self.files():
            with self.subTest(p=p.name):
                a=np.asarray(Image.open(p).convert('RGB'))
                d=detect_scale(a)
                self.assertIsNotNone(d)
                self.assertEqual(d.bar_um,VALUES[p.name[:3]])
                self.assertAlmostEqual(d.bar_px,136,delta=1)
                self.assertAlmostEqual(d.um_per_px,VALUES[p.name[:3]]/136,places=5)
                self.assertFalse(overlaps(exclude_scale((0,0,a.shape[1],a.shape[0]),d.box),d.box))
    def test_resize_and_jpeg(self):
        for p in self.files():
            with self.subTest(p=p.name):
                im=Image.open(p).convert('RGB').resize((960,720),Image.Resampling.LANCZOS)
                f=io.BytesIO(); im.save(f,format='JPEG',quality=90); f.seek(0)
                d=detect_scale(np.asarray(Image.open(f).convert('RGB')))
                self.assertIsNotNone(d)
                self.assertAlmostEqual(d.bar_px,68,delta=1)
                # Rejection is safe; an incorrect accepted value is not.
                self.assertIn(d.bar_um,(None,VALUES[p.name[:3]]))
    def test_blank_or_missing_text(self):
        p=self.files()[0]
        im=Image.open(p).convert('RGB'); a=np.asarray(im).copy()
        d=detect_scale(a)
        a[d.box[1]:d.box[3],d.box[0]:d.box[2]]=120
        self.assertIsNone(detect_scale(a))
        # Restore label and erase only its text while preserving line.
        a=np.asarray(im).copy(); a[1401:1423,1757:1903]=255
        d=detect_scale(a)
        self.assertIsNotNone(d); self.assertIsNone(d.bar_um)
        self.assertAlmostEqual(d.bar_px,136,delta=1)
    def test_unknown_text_is_not_inferred_from_geometry(self):
        p=self.files()[0]
        im=Image.open(p).convert('RGB')
        dr=ImageDraw.Draw(im);dr.rectangle((1757,1400,1902,1423),fill='white')
        dr.text((1810,1405),'42 um',fill='black')
        d=detect_scale(np.asarray(im))
        self.assertIsNotNone(d); self.assertIsNone(d.bar_um)

if __name__=='__main__':unittest.main()
