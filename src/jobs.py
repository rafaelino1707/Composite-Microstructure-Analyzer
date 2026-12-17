"""Picklable process-pool jobs; never use Tk or GUI artists in a worker."""
from pathlib import Path
from analysis_core import analyze, export_data

def analyze_job(image, settings, calibration):
    r = analyze(image, settings)
    r['summary'].update(calibration)
    return r

def export_job(result, folder, source):
    import matplotlib
    matplotlib.use('Agg', force=True)
    from plots import export_figures
    p=Path(folder)
    export_data(result,p,source)
    use_tex=export_figures(result,p/'figures')
    return str(p), use_tex
