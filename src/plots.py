"""CMA scientific visualizations: fast native preview; optional newpx export."""
import matplotlib as mpl
from matplotlib.ticker import ScalarFormatter, LogFormatterMathtext

mpl.rcParams.update({
    'text.usetex': False, # do not invoke external TeX in the live GUI
    'font.serif': ['Palatino Linotype','Book Antiqua','TeX Gyre Pagella','P052','DejaVu Serif'],
    'mathtext.fontset': 'stix',
    'font.family': 'serif',
    'text.latex.preamble': r'\usepackage[T1]{fontenc}\usepackage{amsmath}\usepackage{newpxtext,newpxmath}',
    'font.size': 11,
    'axes.titlesize': 12,
    'axes.labelsize': 11,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'axes.linewidth': 0.8,
    'axes.edgecolor': 'black',
    'axes.labelcolor': 'black',
    'axes.formatter.use_mathtext': True,
    'axes.unicode_minus': False,
    'xtick.direction': 'in',
    'ytick.direction': 'in',
    'xtick.top': True,
    'ytick.right': True,
    'xtick.major.size': 4,
    'ytick.major.size': 4,
    'xtick.minor.size': 2,
    'ytick.minor.size': 2,
    'xtick.major.width': 0.8,
    'ytick.major.width': 0.8,
    'lines.linewidth': 1.0,
    'legend.frameon': False,
    'figure.facecolor': 'white',
    'image.composite_image': False, # keep SVG overlay layers separate, avoid dtype mismatch
    'axes.facecolor': 'white',
    'grid.color': '0.8',
    'grid.linestyle': ':',
    'grid.linewidth': 0.5,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'svg.fonttype': 'path',
    'pdf.fonttype': 42,
})


def _numeric_formatter(axis, scale):
    # Separate formatter for each axis, retaining scientific notation.
    if scale == 'log':
        axis.set_major_formatter(LogFormatterMathtext())
    elif scale == 'linear':
        fmt = ScalarFormatter(useOffset=False, useMathText=True)
        fmt.set_powerlimits((-3, 4))
        axis.set_major_formatter(fmt)


import numpy as np
from matplotlib.figure import Figure
from skimage.segmentation import find_boundaries
from scipy.spatial import voronoi_plot_2d

VIEWS=['Original ROI','Preprocessed','Binary mask','Segmentation overlay','Fibre geometry','Local fibre fraction','Focus indicator','Voronoi','Diameter distribution','Neighbour distances','Area convergence','Threshold sensitivity','Through-image profile','Estimators']
def render(fig,r,view):
    fig.clear(); ax=fig.add_subplot(111); q=r['summary']['um_per_px']; h,w=r['mask'].shape; extent=[0,w*q,h*q,0]; good=[a for a in r['rows'] if a['accepted']]
    def im(z,**kw):
        a=ax.imshow(z,extent=extent,interpolation='nearest',**kw); ax.set(xlabel=r'$x\;[\mu\mathrm{m}]$',ylabel=r'$y\;[\mu\mathrm{m}]$'); return a
    def no(msg): ax.text(.5,.5,msg,ha='center',va='center',transform=ax.transAxes,wrap=True); ax.set_axis_off()
    if view=='Original ROI': im(r['rgb'])
    elif view=='Preprocessed': im(r['gray'],cmap='gray',vmin=0,vmax=1)
    elif view=='Binary mask': im(r['mask'],cmap='gray',vmin=0,vmax=1)
    elif view=='Segmentation overlay':
        im(r['rgb']); overlay=np.zeros((*r['mask'].shape,4),float); overlay[find_boundaries(r['mask'],mode='inner')]=[1,.12,.1,.9]; im(overlay)
    elif view=='Fibre geometry':
        if r['labels'] is None: no('Available only in transverse mode.')
        else:
            im(r['rgb']); ov=np.zeros((*r['mask'].shape,4),float); ov[find_boundaries(r['labels'],mode='inner')]=[1,.2,.1,.8]; im(ov)
            if good: ax.scatter([a['x_um'] for a in good],[a['y_um'] for a in good],s=7,c='white',edgecolors='black',linewidths=.35)
            ax.set_title(f"Accepted {len(good)} / detected {len(r['rows'])} (screening)")
    elif view=='Local fibre fraction':
        m=im(r['local']*100,cmap='viridis',vmin=0,vmax=100); fig.colorbar(m,ax=ax,label=r'Local area fraction [$\%$]'); ax.set_title(rf"Window: ${r['summary']['window_actual_um']:.2f}\;\mu\mathrm{{m}}$")
    elif view=='Focus indicator':
        z=r['focus']; m=im(z,cmap='gray',vmin=0,vmax=max(np.quantile(z,.99),1e-10)); fig.colorbar(m,ax=ax,label='Relative Laplacian energy'); ax.set_title('Relative focus only; inspect visually')
    elif view=='Voronoi':
        if r['vor'] is None: no('Not enough accepted fibres for a Voronoi diagram.')
        else:
            im(r['rgb'],alpha=.45); voronoi_plot_2d(r['vor'],ax=ax,show_vertices=False,show_points=False,line_colors='black',line_width=.6,line_alpha=.85); ax.scatter(*r['pts'].T,s=8,c='black'); ax.set(xlim=(0,w*q),ylim=(h*q,0),xlabel=r'$x\;[\mu\mathrm{m}]$',ylabel=r'$y\;[\mu\mathrm{m}]$'); ax.set_aspect('equal')
    elif view in ['Diameter distribution','Neighbour distances']:
        k='diameter_um' if view.startswith('Diameter') else 'nn_um'; v=[a[k] for a in good if a[k] is not None]
        if not v: no('No accepted measurements.')
        else:
            ax.hist(v,bins='auto',color='0.7',edgecolor='black',label='First neighbour' if k=='nn_um' else 'Equivalent diameter'); ax.axvline(np.mean(v),color='black',ls='--',label=rf'Mean = ${np.mean(v):.2f}\;\mu\mathrm{{m}}$'); ax.set(xlabel=r'Distance [$\mu\mathrm{m}$]' if k=='nn_um' else r'Equivalent diameter [$\mu\mathrm{m}$]',ylabel='Count'); ax.legend()
    elif view=='Area convergence':
        a=r['convergence']; x=np.array([b['area_um2'] for b in a]); y=np.array([b['mean'] for b in a])*100; ax.fill_between(x,[b['p05']*100 for b in a],[b['p95']*100 for b in a],color='.85',label=r'$5$--$95\%$ window quantiles'); ax.plot(x,y,'ko-',ms=3,label='Mean'); ax.axhline(r['summary']['area_fraction']*100,ls='--',c='.4',label='ROI estimate'); ax.set(xscale='log',xlabel=r'Square window area [$\mu\mathrm{m}^{2}$]',ylabel=r'Area fraction [$\%$]',ylim=(0,100)); ax.legend(fontsize=8)
    elif view=='Threshold sensitivity':
        a=r['sensitivity']; ax.plot([b['offset'] for b in a],[100*b['area_fraction'] for b in a],'ko-'); ax.axvline(r['summary']['settings']['offset'],ls='--',c='.4'); ax.set(xlabel='Threshold offset [normalized intensity]',ylabel=r'Area fraction [$\%$]')
    elif view=='Through-image profile': ax.plot(np.arange(w)*q,r['profile']*100,c='black',lw=.8); ax.set(xlabel=r'$x$ within ROI [$\mu\mathrm{m}$]',ylabel=r'Column fibre area [$\%$]',ylim=(0,100)); ax.set_title('Column profile; not automatic ply boundaries')
    elif view=='Estimators':
        a=r['summary']; vals=[100*a[k] for k in ('area_fraction','line_fraction','point_fraction')]; ax.bar(['Area','Line','Point'],vals,color=['.3','.55','.75'],edgecolor='black'); ax.set(ylabel=r'Fibre area estimate [$\%$]',ylim=(0,100));
        for i,v in enumerate(vals): ax.text(i,min(v+2,97),rf'${v:.2f}\%$',ha='center',fontsize=9)
    if view not in ['Original ROI','Preprocessed','Binary mask','Segmentation overlay','Fibre geometry','Local fibre fraction','Focus indicator','Voronoi']: ax.grid(axis='y',alpha=.2); ax.set_axisbelow(True)
    # Preserve categorical labels in the estimators chart.
    # Include colorbar axes in numerical formatting.
    for axis in fig.axes:
        if axis is not ax or view != 'Estimators':
            _numeric_formatter(axis.xaxis, axis.get_xscale())
        _numeric_formatter(axis.yaxis, axis.get_yscale())
    fig.tight_layout()
    return ax

def _latex_available():
    """Probe the exact preamble once per export worker, without stalling Tk."""
    import os, shutil
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    if os.environ.get("CMA_EXPORT_TEX", "auto").lower() in ("0","false","no"):
        return False
    if not shutil.which("latex"):
        return False
    try:
        with mpl.rc_context({"text.usetex": True}):
            f=Figure(figsize=(1,1),dpi=90)
            FigureCanvasAgg(f)
            f.text(.1,.5,r"$20\;\mu\mathrm{m}$")
            f.canvas.draw()
        return True
    except Exception:
        return False


def export_figures(r,folder):
    from pathlib import Path
    p=Path(folder); p.mkdir(parents=True,exist_ok=True)
    use_tex=_latex_available()
    def save_all(tex):
        with mpl.rc_context({"text.usetex": tex}):
            for v in VIEWS:
                if r['labels'] is None and v in ['Fibre geometry','Voronoi','Diameter distribution','Neighbour distances']: continue
                f=Figure(figsize=(7,5),dpi=140)
                render(f,r,v)
                stem=v.lower().replace(' ','_')
                f.savefig(p/(stem+'.png'),dpi=300)
                f.savefig(p/(stem+'.svg'))
    try:
        save_all(use_tex)
    except Exception:
        if not use_tex:
            raise
        # If a particular TeX label fails, regenerate all in one consistent
        # native font configuration rather than leave mixed results.
        use_tex=False
        save_all(False)
    return use_tex
