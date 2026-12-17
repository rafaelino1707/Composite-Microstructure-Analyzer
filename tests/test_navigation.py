"""Headless tests of generation-token completion and worker process routing."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from concurrent.futures import Future,ProcessPoolExecutor
from unittest.mock import Mock
import multiprocessing as mp
import numpy as np
from analysis_core import Settings
from jobs import analyze_job
from app import App

class TestNavigation(unittest.TestCase):
    def fake_app(self, epoch):
        a=App.__new__(App); a.root=Mock(); a.r=None
        a.job=Future(); a.job_kind='analysis'; a.job_generation=1
        a.generation=epoch; a.busy=True
        a.update_table=Mock(); a.draw_result=Mock(); a.note=Mock(); a.sync_actions=Mock()
        a.vars={'view':Mock()}
        return a
    def test_stale_result_discarded(self):
        a=self.fake_app(2); a.job.set_result({'summary':{'area_fraction':.6}})
        a.poll()
        self.assertIsNone(a.r); self.assertFalse(a.busy); a.draw_result.assert_not_called()
        a.sync_actions.assert_called_once()
    def test_current_result_rendered(self):
        a=self.fake_app(1); result={'summary':{}}
        a.job.set_result(result); a.poll()
        self.assertIs(a.r,result); self.assertFalse(a.busy); a.draw_result.assert_called_once()
    def test_load_while_busy(self):
        a=self.fake_app(1)
        a.img=None; a.loading=False; a.table=Mock(); a.table.get_children.return_value=[]
        a.clear_events=Mock(); a.cal_ok=Mock(); a.auto_scale=Mock(); a.source=Mock()
        a.vars={k:Mock() for k in ('view','mode','bar_um','bar_px')}
        p=Path(__file__).resolve().parents[1]/'Micrografia'/'050x_06.webp'
        a.load(p)
        self.assertEqual(a.path,p); self.assertIsNotNone(a.img)
        self.assertEqual(a.generation,2); self.assertTrue(a.busy)
        a.source.assert_called_once(); a.auto_scale.assert_called_once_with(redraw=False)
    def test_spawn_worker(self):
        image=np.zeros((80,80,3),np.uint8); image[15:65,15:65]=220
        s=Settings(um_per_px=.15,mode='Mixed / architecture',samples=20)
        with ProcessPoolExecutor(max_workers=1,mp_context=mp.get_context('spawn')) as pool:
            result=pool.submit(analyze_job,image,s,{'calibration_verified':False}).result(timeout=60)
        self.assertTrue(.2<result['summary']['area_fraction']<.7)
        self.assertFalse(result['summary']['calibration_verified'])
