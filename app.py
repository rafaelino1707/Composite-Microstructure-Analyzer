"""Classic desktop GUI for composite micrograph analysis."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import threading,queue,traceback,json
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
from matplotlib.widgets import RectangleSelector
from matplotlib.patches import Rectangle
from analysis_core import Settings,load_image,analyze,export_data
from plots import VIEWS,render,export_figures
from presets import suggest

ROOT=Path(__file__).resolve().parent
class App:
    def __init__(self,root):
        self.root=root; root.title('CMA 1.0 | Composite Microstructure Analyzer'); root.geometry('1370x900'); root.minsize(1000,760)
        # ============================================================
        # CLASSIC SCIENTIFIC GUI STYLE
        # ============================================================

        FONT = 'Palatino Linotype'

        root.option_add('*Font', (FONT, 10))

        style = ttk.Style()
        style.theme_use('clam')

        style.configure(
            '.',
            font=(FONT, 10),
            background='#e7e7e7',
            foreground='#000000'
        )

        style.configure('TButton', padding=4)

        style.configure(
            'Header.TLabel',
            font=(FONT, 16, 'bold')
        )

        style.configure(
            'Mono.TLabel',
            font=(FONT, 10)
        )

        style.configure(
            'TLabelframe.Label',
            font=(FONT, 10, 'bold')
        )

        style.configure(
            'Treeview',
            font=(FONT, 10),
            rowheight=23
        )

        style.configure(
            'Treeview.Heading',
            font=(FONT, 10, 'bold')
        )

        root.configure(bg='#e7e7e7')
        self.img=None; self.path=None; self.roi=None; self.r=None; self.selector=None; self.clickid=None; self.busy=False; self.q=queue.Queue(); self.points=[]; self.files=[]
        self.vars={k:tk.StringVar(value=v) for k,v in dict(bar_um='20',bar_px='136',mode='Transverse',method='Otsu',offset='0.00',background='35',adaptive='30',min_area='1',diameter='7',window='30',samples='150',view='Original ROI').items()}; self.bright=tk.BooleanVar(value=True); self.correct=tk.BooleanVar(value=False); self.cal_ok=tk.BooleanVar(value=False)
        menu=tk.Menu(root); file=tk.Menu(menu,tearoff=0); file.add_command(label='Open image...',command=self.open); file.add_command(label='Open directory...',command=self.folder); file.add_separator(); file.add_command(label='Export analysis...',command=self.export); file.add_command(label='Exit',command=root.destroy); menu.add_cascade(label='File',menu=file); helpm=tk.Menu(menu,tearoff=0); helpm.add_command(label='Method and limitations',command=lambda:messagebox.showinfo('CMA','Area fraction is a 2D estimate. Select a representative ROI, verify calibration and mask. Diameter/spacing only for transverse fibres. Area, line and point estimates share one mask. No automatic chemical identification or confirmed porosity.')); menu.add_cascade(label='Help',menu=helpm); root.config(menu=menu)
        head=ttk.Frame(root,padding=(10,6)); head.pack(fill='x'); ttk.Label(head,text='COMPOSITE MICROSTRUCTURE ANALYZER',style='Header.TLabel').pack(side='left'); ttk.Label(head,text='CMA / MPFA     |     2D STEREOLOGY     |     v1.0',style='Mono.TLabel').pack(side='right')
        main=ttk.Panedwindow(root,orient='horizontal'); main.pack(fill='both',expand=True,padx=6,pady=3)
        leftouter=ttk.Frame(main,width=310); middle=ttk.Frame(main,padding=3); right=ttk.Frame(main,padding=6,width=275); main.add(leftouter,weight=0); main.add(middle,weight=4); main.add(right,weight=0); lc=tk.Canvas(leftouter,width=292,bg='#e7e7e7',highlightthickness=0); ls=ttk.Scrollbar(leftouter,orient='vertical',command=lc.yview); lc.configure(yscrollcommand=ls.set); ls.pack(side='right',fill='y'); lc.pack(side='left',fill='both',expand=True); left=ttk.Frame(lc,padding=6); wid=lc.create_window((0,0),window=left,anchor='nw'); left.bind('<Configure>',lambda e:lc.configure(scrollregion=lc.bbox('all'))); lc.bind('<Configure>',lambda e:lc.itemconfigure(wid,width=e.width))
        f=ttk.LabelFrame(left,text='01 / SOURCE',padding=5); f.pack(fill='x'); b=ttk.Frame(f); b.pack(fill='x'); ttk.Button(b,text='Open image',command=self.open).pack(side='left',expand=True,fill='x'); ttk.Button(b,text='Folder',command=self.folder).pack(side='left',expand=True,fill='x'); lf=ttk.Frame(f); lf.pack(fill='x',pady=3); self.lst=tk.Listbox(lf,height=3,font=('Consolas',9),bg='white',selectbackground='#555555'); sb=ttk.Scrollbar(lf,orient='vertical',command=self.lst.yview); self.lst.configure(yscrollcommand=sb.set); sb.pack(side='right',fill='y'); self.lst.pack(side='left',fill='x',expand=True); self.lst.bind('<<ListboxSelect>>',self.pick)
        f=ttk.LabelFrame(left,text='02 / CALIBRATION & ROI',padding=5); f.pack(fill='x',pady=4)
        self.field(f,'Scale bar [µm]','bar_um'); self.field(f,'Scale bar [px]','bar_px'); ttk.Button(f,text='Calibrate: click 2 endpoints',command=lambda:self.clickmode('cal')).pack(fill='x',pady=2); ttk.Checkbutton(f,text='Calibration verified',variable=self.cal_ok).pack(anchor='w'); b=ttk.Frame(f); b.pack(fill='x'); ttk.Button(b,text='Select ROI',command=self.select_roi).pack(side='left',expand=True,fill='x'); ttk.Button(b,text='Full field',command=self.fullroi).pack(side='left',expand=True,fill='x'); ttk.Button(f,text='Measure distance (2 clicks)',command=lambda:self.clickmode('measure')).pack(fill='x',pady=2); self.roilabel=ttk.Label(f,text='ROI: —',style='Mono.TLabel'); self.roilabel.pack(anchor='w')
        f=ttk.LabelFrame(left,text='03 / SEGMENTATION',padding=5); f.pack(fill='x'); self.field(f,'Analysis mode','mode',['Transverse','Mixed / architecture']); self.field(f,'Threshold','method',['Otsu','Adaptive']); self.field(f,'Threshold offset','offset'); ttk.Checkbutton(f,text='Bright fibres',variable=self.bright).pack(anchor='w'); ttk.Checkbutton(f,text='Correct illumination',variable=self.correct).pack(anchor='w'); self.field(f,'Background [µm]','background'); self.field(f,'Adaptive scale [µm]','adaptive'); self.field(f,'Min. object [µm²]','min_area')
        f=ttk.LabelFrame(left,text='04 / STATISTICS',padding=5); f.pack(fill='x',pady=4); self.field(f,'Expected diameter [µm]','diameter'); self.field(f,'Local window [µm]','window'); self.field(f,'Sampling repetitions','samples'); 
        actions=ttk.Frame(middle); actions.pack(fill='x',pady=(0,4)); self.runbutton=ttk.Button(actions,text='RUN ANALYSIS',command=self.run); self.runbutton.pack(side='left',fill='x',expand=True,padx=(0,3)); self.exportbutton=ttk.Button(actions,text='EXPORT CSV / PNG / SVG',command=self.export); self.exportbutton.pack(side='left',fill='x',expand=True); bar=ttk.Frame(middle); bar.pack(fill='x'); ttk.Button(bar,text='Source image',command=self.source).pack(side='left'); ttk.Label(bar,text='Result view:').pack(side='left',padx=5); self.combo=ttk.Combobox(bar,textvariable=self.vars['view'],values=VIEWS,state='readonly',width=25); self.combo.pack(side='left',fill='x',expand=True); self.combo.bind('<<ComboboxSelected>>',lambda e:self.draw_result())
        self.fig=Figure(figsize=(7,6),dpi=100); self.canvas=FigureCanvasTkAgg(self.fig,master=middle); self.canvas.get_tk_widget().pack(fill='both',expand=True); self.toolbar=NavigationToolbar2Tk(self.canvas,middle,pack_toolbar=False); self.toolbar.update(); self.toolbar.pack(fill='x'); self.fig.add_subplot().text(.5,.5,'Open a micrograph to begin',ha='center',va='center'); self.canvas.draw()
        f=ttk.LabelFrame(right,text='05 / MEASUREMENT REGISTER',padding=5); f.pack(fill='both',expand=True); self.table=ttk.Treeview(f,columns=('value',),show='tree headings',height=17); self.table.heading('#0',text='Parameter'); self.table.heading('value',text='Value'); self.table.column('#0',width=150,stretch=True); self.table.column('value',width=90,anchor='e',stretch=False); self.table.pack(fill='both',expand=True)
        f=ttk.LabelFrame(right,text='06 / AUDIT & WARNINGS',padding=5); f.pack(fill='both',expand=True,pady=5); self.log=tk.Text(f,height=11,width=28,wrap='word',font=('Consolas',9),bg='#fafafa',relief='sunken'); self.log.pack(fill='both',expand=True); self.log.configure(state='disabled'); self.status=tk.StringVar(value='READY | Open a micrograph.'); ttk.Label(root,textvariable=self.status,relief='sunken',anchor='w',padding=4,style='Mono.TLabel').pack(fill='x',side='bottom'); self.root.after(100,self.poll)
        self.setfiles(sorted((ROOT/'Micrografia').glob('*')))
    def field(self,p,label,key,values=None):
        f=ttk.Frame(p); f.pack(fill='x',pady=1); ttk.Label(f,text=label).pack(side='left'); w=ttk.Combobox(f,textvariable=self.vars[key],values=values,state='readonly',width=19) if values else ttk.Entry(f,textvariable=self.vars[key],width=9); w.pack(side='right')
    def note(self,t): self.log.configure(state='normal'); self.log.insert('end',t+'\n'); self.log.see('end'); self.log.configure(state='disabled'); self.status.set(t.replace('\n',' '))
    def setfiles(self,paths):
        self.files=[p for p in paths if p.suffix.lower() in ('.png','.jpg','.jpeg','.tif','.tiff','.bmp','.webp')]; self.lst.delete(0,'end'); [self.lst.insert('end',p.name) for p in self.files]
    def folder(self):
        p=filedialog.askdirectory();
        if p: self.setfiles(sorted(Path(p).iterdir()))
    def open(self):
        p=filedialog.askopenfilename(filetypes=[('Images','*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp'),('All files','*')]);
        if p: self.load(Path(p))
    def pick(self,e=None):
        if self.lst.curselection(): self.load(self.files[self.lst.curselection()[0]])
    def load(self,p):
        if self.busy: return
        try: self.img=load_image(p)
        except Exception as e: messagebox.showerror('Open image',str(e)); return
        self.path=p; self.r=None; self.cal_ok.set(False); self.table.delete(*self.table.get_children()); h,w=self.img.shape[:2]; pr=suggest(p,self.img.shape)
        if pr:
            self.roi=pr['roi']; self.vars['bar_um'].set(str(pr['bar_um'])); self.vars['bar_px'].set(f"{pr['bar_px']:.3f}"); self.vars['mode'].set(pr['mode']); self.note('Suggested calibration and exploratory ROI loaded. Verify both.');
        else:
            self.roi=(0,0,w,h); self.vars['bar_um'].set(''); self.vars['bar_px'].set(''); self.note('Unknown image: calibrate and exclude scale bar manually.')
        self.source(); self.note(f'Loaded {p.name} | {w} × {h} px')
    def clear_events(self):
        if self.selector: self.selector.set_active(False); self.selector.disconnect_events(); self.selector=None
        if self.clickid is not None: self.canvas.mpl_disconnect(self.clickid); self.clickid=None
    def source(self):
        if self.img is None:return
        self.clear_events(); self.fig.clear(); self.ax=self.fig.add_subplot(111); self.ax.imshow(self.img); self.ax.set(xlabel='x [px]',ylabel='y [px]',title=self.path.name); x,y,x1,y1=self.roi; self.ax.add_patch(Rectangle((x,y),x1-x,y1-y,fill=False,edgecolor='red',linewidth=1.3,linestyle='--')); self.roilabel.configure(text=f'ROI: {x1-x} × {y1-y} px'); self.fig.tight_layout(); self.canvas.draw_idle()
    def select_roi(self):
        if self.img is None or self.busy:return
        self.source(); self.note('Drag a rectangle in source image.');
        def done(a,b):
            if None in (a.xdata,a.ydata,b.xdata,b.ydata):return
            h,w=self.img.shape[:2]; x,x1=sorted((int(a.xdata),int(b.xdata))); y,y1=sorted((int(a.ydata),int(b.ydata))); self.roi=(max(0,x),max(0,y),min(w,x1),min(h,y1)); self.r=None; self.table.delete(*self.table.get_children()); self.root.after_idle(self.source)
        self.selector=RectangleSelector(self.ax,done,useblit=True,button=[1],minspanx=16,minspany=16,spancoords='data',interactive=False)
    def fullroi(self):
        if self.img is None or self.busy:return
        h,w=self.img.shape[:2]; self.roi=(0,0,w,h); self.r=None; self.table.delete(*self.table.get_children()); self.source(); self.note('Full field includes any scale annotation; select ROI to exclude it.')
    def clickmode(self,mode):
        if self.img is None or self.busy:return
        self.source(); self.points=[]; self.note('Click two endpoints in the source image. Use toolbar zoom first if needed.')
        def click(e):
            if e.inaxes!=self.ax or e.xdata is None:return
            self.points.append((e.xdata,e.ydata)); self.ax.plot(e.xdata,e.ydata,'r+',ms=8); self.canvas.draw_idle()
            if len(self.points)==2:
                self.clear_events(); d=float(np.linalg.norm(np.subtract(*self.points))); self.ax.plot(*np.array(self.points).T,'r-'); self.canvas.draw_idle()
                if mode=='cal':
                    if d<1: self.note('Endpoints coincide. Repeat calibration.'); return
                    val=simpledialog.askfloat('Scale bar','Known length [µm]',initialvalue=float(self.vars['bar_um'].get() or 20),minvalue=.0001)
                    if val: self.vars['bar_um'].set(str(val)); self.vars['bar_px'].set(f'{d:.4f}'); self.cal_ok.set(True); self.r=None; self.table.delete(*self.table.get_children()); self.note(f'Calibration: {val/d:.6f} µm/px')
                else:
                    try: q=float(self.vars['bar_um'].get())/float(self.vars['bar_px'].get()); self.note(f'Measured: {d:.2f} px = {d*q:.3f} µm (check calibration)')
                    except Exception: self.note(f'Measured: {d:.2f} px; calibration missing')
        self.clickid=self.canvas.mpl_connect('button_press_event',click)
    def settings(self):
        v=lambda k:self.vars[k].get(); return Settings(um_per_px=float(v('bar_um'))/float(v('bar_px')),roi=self.roi,mode=v('mode'),method=v('method'),offset=float(v('offset')),bright=self.bright.get(),correction=self.correct.get(),background_um=float(v('background')),adaptive_um=float(v('adaptive')),min_area_um2=float(v('min_area')),diameter_um=float(v('diameter')),window_um=float(v('window')),samples=int(v('samples')))
    def run(self):
        if self.img is None or self.busy:return
        try: s=self.settings()
        except Exception as e: messagebox.showerror('Settings',str(e)); return
        if not self.cal_ok.get() and not messagebox.askyesno('Calibration','Calibration has not been verified. Run an exploratory analysis anyway?'):return
        self.clear_events(); self.r=None; self.table.delete(*self.table.get_children()); self.busy=True; self.runbutton.state(['disabled']); self.note('RUNNING | segmentation, sampling and spatial statistics...'); img=self.img; verified=self.cal_ok.get()
        def job():
            try:
                r=analyze(img,s); r['summary']['calibration_verified']=verified; self.q.put(('result',r))
            except Exception as e: self.q.put(('error',str(e)))
        threading.Thread(target=job,daemon=True).start()
    def poll(self):
        try:
            while True:
                typ,val=self.q.get_nowait(); self.busy=False; self.runbutton.state(['!disabled']); self.exportbutton.state(['!disabled'])
                if typ=='error': self.note('ERROR | '+val); messagebox.showerror('CMA',val)
                elif typ=='result': self.r=val; self.update_table(); self.vars['view'].set('Segmentation overlay'); self.draw_result(); self.note('DONE | inspect boundaries and focus before using values.');
                elif typ=='export': self.note('EXPORTED | '+str(val))
        except queue.Empty: pass
        self.root.after(100,self.poll)
    def update_table(self):
        self.table.delete(*self.table.get_children()); s=self.r['summary']; fmt=lambda x,n=3:'—' if x is None else f'{x:.{n}f}'
        for k,v in [('Calibration [µm/px]',fmt(s['um_per_px'],5)),('ROI area [µm²]',fmt(s['roi_area_um2'],1)),('Area fraction [%]',fmt(s['area_fraction']*100,2)),('Line fraction [%]',fmt(s['line_fraction']*100,2)),('Point fraction [%]',fmt(s['point_fraction']*100,2)),('Threshold (median)',fmt(s['threshold_median'])),('Detected objects',s['detected']),('Accepted fibres',s['accepted']),('Mean diameter [µm]',fmt(s['diameter_mean_um'])),('Diameter SD [µm]',fmt(s['diameter_sd_um'])),('Mean NN [µm]',fmt(s['nn_mean_um'])),('Window [µm]',fmt(s['window_actual_um'])),('Calibration verified',str(s['calibration_verified']))]: self.table.insert('','end',text=k,values=(v,))
    def draw_result(self):
        if self.r is None:return
        self.clear_events(); render(self.fig,self.r,self.vars['view'].get()); self.canvas.draw_idle(); self.toolbar.update()
    def export(self):
        if self.r is None or self.busy:return
        folder=filedialog.askdirectory(title='Choose export parent folder');
        if not folder:return
        from datetime import datetime
        p=Path(folder)/(self.path.stem+'_'+datetime.now().strftime('%Y%m%d_%H%M%S')); r=self.r; src=self.path; self.busy=True; self.runbutton.state(['disabled']); self.exportbutton.state(['disabled']); self.note('EXPORTING | CSV, images and plots...')
        def job():
            try: export_data(r,p,src.name); export_figures(r,p/'figures'); self.q.put(('export',p))
            except Exception as e:self.q.put(('error',str(e)))
        threading.Thread(target=job,daemon=True).start()

if __name__=='__main__':
    root=tk.Tk(); App(root); root.mainloop()
