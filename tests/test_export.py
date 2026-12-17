"""Export smoke test in a separate spawned process; all artifacts checked."""
import sys,unittest,os,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import numpy as np
from analysis_core import Settings,analyze
from concurrent.futures import ProcessPoolExecutor
from jobs import export_job
import multiprocessing as mp

class TestExport(unittest.TestCase):
    def test_export_worker(self):
        image=np.zeros((80,80,3),np.uint8)
        image[15:65,15:65]=220
        r=analyze(image,Settings(um_per_px=.15,mode='Mixed / architecture',samples=20))
        r['summary'].update(calibration_verified=False,calibration_bar_um=20,calibration_bar_px=136)
        prior=os.environ.get('CMA_EXPORT_TEX')
        os.environ['CMA_EXPORT_TEX']='0'
        try:
            with tempfile.TemporaryDirectory() as d:
                with ProcessPoolExecutor(max_workers=1,mp_context=mp.get_context('spawn')) as pool:
                    folder,tex=pool.submit(export_job,r,d,'test.png').result(timeout=90)
                p=Path(folder)
                self.assertFalse(tex)
                self.assertTrue((p/'mask.png').is_file())
                self.assertEqual(len(list((p/'figures').glob('*.png'))),10)
                self.assertEqual(len(list((p/'figures').glob('*.svg'))),10)
                self.assertEqual(json.loads((p/'summary.json').read_text())['calibration_bar_px'],136)
        finally:
            if prior is None: os.environ.pop('CMA_EXPORT_TEX',None)
            else: os.environ['CMA_EXPORT_TEX']=prior
