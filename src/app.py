"""Classic desktop GUI for composite micrograph analysis."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
from matplotlib.widgets import RectangleSelector
from matplotlib.patches import Rectangle
from analysis_core import Settings,load_image
from calibration import detect_scale,exclude_scale,overlaps
from jobs import analyze_job,export_job
from plots import VIEWS,render
from presets import suggest

ROOT=Path(__file__).resolve().parents[1]
class App:
    def __init__(self,root):
        self.root=root; root.title('CMA 1.2 | Composite Microstructure Analyzer'); root.geometry('1370x900'); root.minsize(1000,760)
        style=ttk.Style(); style.theme_use('clam'); style.configure('.',font=('Segoe UI',9),background='#e7e7e7',foreground='#222222'); style.configure('TButton',padding=4); style.configure('Header.TLabel',font=('Segoe UI',14,'bold')); style.configure('Mono.TLabel',font=('Consolas',9)); root.configure(bg='#e7e7e7')
        self.img=None; self.path=None; self.roi=None; self.r=None; self.selector=None; self.clickid=None; self.busy=False; self.points=[]; self.files=[]
        self.scale=None; self.cal_method="manual"; self.generation=0; self.loading=False
        self.job=None; self.job_kind=None; self.job_generation=None
        self.pool=ProcessPoolExecutor(max_workers=1,mp_context=mp.get_context("spawn"))
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.vars={k:tk.StringVar(value=v) for k,v in dict(bar_um='20',bar_px='136',mode='Transverse',method='Otsu',offset='0.00',background='35',adaptive='30',min_area='1',diameter='7',window='30',samples='150',view='Original ROI').items()}; self.bright=tk.BooleanVar(value=True); self.correct=tk.BooleanVar(value=False); self.cal_ok=tk.BooleanVar(value=False)
        menu=tk.Menu(root); file=tk.Menu(menu,tearoff=0); file.add_command(label='Open image...',command=self.open); file.add_command(label='Open directory...',command=self.folder); file.add_separator(); file.add_command(label='Export analysis...',command=self.export); file.add_command(label='Exit',command=self.close); menu.add_cascade(label='File',menu=file); helpm=tk.Menu(menu,tearoff=0); helpm.add_command(label='Method and limitations',command=lambda:messagebox.showinfo('CMA','Area fraction is a 2D estimate. Select a representative ROI, verify calibration and mask. Diameter/spacing only for transverse fibres. Area, line and point estimates share one mask. No automatic chemical identification or confirmed porosity.')); menu.add_cascade(label='Help',menu=helpm); root.config(menu=menu)
        head=ttk.Frame(root,padding=(10,6)); head.pack(fill='x'); ttk.Label(head,text='COMPOSITE MICROSTRUCTURE ANALYZER',style='Header.TLabel').pack(side='left'); ttk.Label(head,text='CMA / MPFA     |     2D STEREOLOGY     |     v1.2',style='Mono.TLabel').pack(side='right')
        main=ttk.Panedwindow(root,orient='horizontal'); main.pack(fill='both',expand=True,padx=6,pady=3)
        leftouter=ttk.Frame(main,width=310); middle=ttk.Frame(main,padding=3); right=ttk.Frame(main,padding=6,width=275); main.add(leftouter,weight=0); main.add(middle,weight=4); main.add(right,weight=0); lc=tk.Canvas(leftouter,width=292,bg='#e7e7e7',highlightthickness=0); ls=ttk.Scrollbar(leftouter,orient='vertical',command=lc.yview); lc.configure(yscrollcommand=ls.set); ls.pack(side='right',fill='y'); lc.pack(side='left',fill='both',expand=True); left=ttk.Frame(lc,padding=6); wid=lc.create_window((0,0),window=left,anchor='nw'); left.bind('<Configure>',lambda e:lc.configure(scrollregion=lc.bbox('all'))); lc.bind('<Configure>',lambda e:lc.itemconfigure(wid,width=e.width))
        f=ttk.LabelFrame(left,text='01 / SOURCE',padding=5); f.pack(fill='x'); b=ttk.Frame(f); b.pack(fill='x'); ttk.Button(b,text='Open image',command=self.open).pack(side='left',expand=True,fill='x'); ttk.Button(b,text='Folder',command=self.folder).pack(side='left',expand=True,fill='x'); lf=ttk.Frame(f); lf.pack(fill='x',pady=3); self.lst=tk.Listbox(lf,exportselection=False,height=3,font=('Consolas',9),bg='white',selectbackground='#555555'); sb=ttk.Scrollbar(lf,orient='vertical',command=self.lst.yview); self.lst.configure(yscrollcommand=sb.set); sb.pack(side='right',fill='y'); self.lst.pack(side='left',fill='x',expand=True); self.lst.bind('<<ListboxSelect>>',self.pick)
        f=ttk.LabelFrame(left,text='02 / CALIBRATION & ROI',padding=5); f.pack(fill='x',pady=4)
        self.field(f,'Scale bar [µm]','bar_um'); self.field(f,'Scale bar [px]','bar_px'); ttk.Button(f,text='Detect scale bar automatically',command=self.auto_scale).pack(fill='x',pady=2); self.scale_label=ttk.Label(f,text='Scale: —',wraplength=260,justify='left',style='Mono.TLabel'); self.scale_label.pack(fill='x'); ttk.Button(f,text='Calibrate: click 2 endpoints',command=lambda:self.clickmode('cal')).pack(fill='x',pady=2); ttk.Checkbutton(f,text='Calibration verified',variable=self.cal_ok).pack(anchor='w'); b=ttk.Frame(f); b.pack(fill='x'); ttk.Button(b,text='Select ROI',command=self.select_roi).pack(side='left',expand=True,fill='x'); ttk.Button(b,text='Full usable field',command=self.fullroi).pack(side='left',expand=True,fill='x'); ttk.Button(f,text='Measure distance (2 clicks)',command=lambda:self.clickmode('measure')).pack(fill='x',pady=2); self.roilabel=ttk.Label(f,text='ROI: —',style='Mono.TLabel'); self.roilabel.pack(anchor='w')
        f=ttk.LabelFrame(left,text='03 / SEGMENTATION',padding=5); f.pack(fill='x'); self.field(f,'Analysis mode','mode',['Transverse','Mixed / architecture']); self.field(f,'Threshold','method',['Otsu','Adaptive']); self.field(f,'Threshold offset','offset'); ttk.Checkbutton(f,text='Bright fibres',variable=self.bright).pack(anchor='w'); ttk.Checkbutton(f,text='Correct illumination',variable=self.correct).pack(anchor='w'); self.field(f,'Background [µm]','background'); self.field(f,'Adaptive scale [µm]','adaptive'); self.field(f,'Min. object [µm²]','min_area')
        f=ttk.LabelFrame(left,text='04 / STATISTICS',padding=5); f.pack(fill='x',pady=4); self.field(f,'Expected diameter [µm]','diameter'); self.field(f,'Local window [µm]','window'); self.field(f,'Sampling repetitions','samples'); 
        actions=ttk.Frame(middle); actions.pack(fill='x',pady=(0,4)); self.runbutton=ttk.Button(actions,text='RUN ANALYSIS',command=self.run); self.runbutton.pack(side='left',fill='x',expand=True,padx=(0,3)); self.exportbutton=ttk.Button(actions,text='EXPORT CSV / PNG / SVG',command=self.export); self.exportbutton.pack(side='left',fill='x',expand=True); bar=ttk.Frame(middle); bar.pack(fill='x'); ttk.Button(bar,text='Source image',command=self.source).pack(side='left'); ttk.Label(bar,text='Result view:').pack(side='left',padx=5); self.combo=ttk.Combobox(bar,textvariable=self.vars['view'],values=VIEWS,state='readonly',width=25); self.combo.pack(side='left',fill='x',expand=True); self.combo.bind('<<ComboboxSelected>>',lambda e:self.draw_result())
        self.fig=Figure(figsize=(7,6),dpi=100); self.canvas=FigureCanvasTkAgg(self.fig,master=middle); self.canvas.get_tk_widget().pack(fill='both',expand=True); self.toolbar=NavigationToolbar2Tk(self.canvas,middle,pack_toolbar=False); self.toolbar.update(); self.toolbar.pack(fill='x'); self.fig.add_subplot().text(.5,.5,'Open a micrograph to begin',ha='center',va='center'); self.canvas.draw()
        f=ttk.LabelFrame(right,text='05 / MEASUREMENT REGISTER',padding=5); f.pack(fill='both',expand=True); self.table=ttk.Treeview(f,columns=('value',),show='tree headings',height=17); self.table.heading('#0',text='Parameter'); self.table.heading('value',text='Value'); self.table.column('#0',width=150,stretch=True); self.table.column('value',width=90,anchor='e',stretch=False); self.table.pack(fill='both',expand=True)
        f=ttk.LabelFrame(right,text='06 / AUDIT & WARNINGS',padding=5); f.pack(fill='both',expand=True,pady=5); self.log=tk.Text(f,height=11,width=28,wrap='word',font=('Consolas',9),bg='#fafafa',relief='sunken'); self.log.pack(fill='both',expand=True); self.log.configure(state='disabled'); self.status=tk.StringVar(value='READY | Open a micrograph.'); ttk.Label(root,textvariable=self.status,relief='sunken',anchor='w',padding=4,style='Mono.TLabel').pack(fill='x',side='bottom'); self.root.after(60,self.poll)
        self.setfiles(sorted((ROOT/'Micrografia').glob('*')))
        for key in ('bar_um','bar_px'):
            self.vars[key].trace_add('write',self.cal_edit)
        for key in ('mode','method','offset','background','adaptive','min_area','diameter','window','samples'):
            self.vars[key].trace_add('write',self.setting_edit)
        for var in (self.bright,self.correct,self.cal_ok):
            var.trace_add('write',self.setting_edit)
        self.sync_actions()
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
    def sync_actions(self):
        self.runbutton.state(['disabled'] if self.img is None or self.busy else ['!disabled'])
        self.exportbutton.state(['disabled'] if self.r is None or self.busy else ['!disabled'])
    def invalidate(self):
        self.generation+=1
        self.r=None
        self.table.delete(*self.table.get_children())
        self.sync_actions()
    def setting_edit(self,*_):
        if self.loading or self.img is None: return
        had_result=self.r is not None
        self.invalidate()
        if had_result:
            self.source()
            self.note('Settings changed | run analysis again.')
    def cal_edit(self,*_):
        if self.loading or self.img is None: return
        self.loading=True
        try:
            self.cal_ok.set(False)
            self.cal_method='manual entry'
            self.scale_label.configure(text='Manual scale values | verify calibration.')
        finally:
            self.loading=False
        self.setting_edit()
    def load(self,p):
        # A previous analysis is allowed to finish, but its result cannot
        # overwrite the newly selected source (generation token).
        try: img=load_image(p)
        except Exception as e: messagebox.showerror('Open image',str(e)); return
        self.clear_events(); self.invalidate()
        self.img=img; self.path=p; self.scale=None
        h,w=img.shape[:2]; pr=suggest(p,img.shape)
        self.loading=True
        try:
            self.cal_ok.set(False)
            self.roi=pr['roi'] if pr else (0,0,w,h)
            self.vars['mode'].set(pr['mode'] if pr else 'Mixed / architecture')
            self.vars['bar_um'].set(''); self.vars['bar_px'].set('')
        finally:
            self.loading=False
        self.auto_scale(redraw=False)
        self.source()
        self.sync_actions()
        suffix=' | previous job still running; source switched.' if self.busy else ''
        self.note(f'Loaded {p.name} | {w} × {h} px'+suffix)
    def auto_scale(self, redraw=True):
        if self.img is None: return
        self.invalidate()
        self.loading=True
        self.scale=None
        try:
            self.cal_ok.set(False)
            self.cal_method='manual'
            self.vars['bar_um'].set(''); self.vars['bar_px'].set('')
            self.scale=detect_scale(self.img)
            if self.scale is None:
                self.scale_label.configure(text='No reliable scale box | manual calibration required.')
                self.note('Scale box not detected. Enter scale or click endpoints.')
            else:
                d=self.scale
                self.cal_method=d.method
                self.vars['bar_px'].set(f'{d.bar_px:.4f}')
                if d.bar_um is None:
                    self.scale_label.configure(text=f'Line: {d.bar_px:g} px | enter known length (µm).')
                    self.note('Scale line measured; text ambiguous. Enter the printed length manually.')
                else:
                    self.vars['bar_um'].set(f'{d.bar_um:g}')
                    self.scale_label.configure(text=f'AUTO: {d.bar_um:g} µm / {d.bar_px:g} px\n{d.um_per_px:.6f} µm/px | verify')
                    self.note(f'Auto scale: {d.bar_um:g} µm / {d.bar_px:g} px (template similarity {d.similarity:.3f}). Verify.')
                adjusted=exclude_scale(self.roi,d.box)
                if adjusted is not None and adjusted!=self.roi:
                    self.roi=adjusted
                    self.note('ROI trimmed to exclude scale annotation.')
        except Exception as e:
            self.scale_label.configure(text='Auto calibration failed | use manual calibration.')
            self.note(f'Auto calibration unavailable: {e}')
        finally:
            self.loading=False
        if redraw: self.source()
    def clear_events(self):
        if self.selector: self.selector.set_active(False); self.selector.disconnect_events(); self.selector=None
        if self.clickid is not None: self.canvas.mpl_disconnect(self.clickid); self.clickid=None
    def source(self):
        if self.img is None: return
        self.clear_events(); self.fig.clear()
        self.ax=self.fig.add_subplot(111)
        self.ax.imshow(self.img,interpolation='nearest')
        self.ax.set(xlabel='x [px]',ylabel='y [px]',title=self.path.name)
        x,y,x1,y1=self.roi
        self.ax.add_patch(Rectangle((x,y),x1-x,y1-y,fill=False,edgecolor='red',linewidth=1.3,linestyle='--'))
        if self.scale is not None:
            a,b,c,d=self.scale.box
            self.ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor='#008b8b',linewidth=1.5))
            pts=np.array(self.scale.endpoints)
            self.ax.plot(pts[:,0],pts[:,1],color='#00b7b7',lw=1.2,marker='|',ms=6)
        self.roilabel.configure(text=f'ROI: {x1-x} × {y1-y} px')
        self.fig.subplots_adjust(left=.085,right=.985,bottom=.085,top=.93)
        self.toolbar.update()
        self.canvas.draw_idle()
    def select_roi(self):
        if self.img is None:return
        self.source(); self.note('Drag a rectangle in source image. Keep the scale label outside the ROI.')
        epoch=self.generation
        def done(a,b):
            if self.generation!=epoch or None in (a.xdata,a.ydata,b.xdata,b.ydata):return
            h,w=self.img.shape[:2]
            x,x1=sorted((int(a.xdata),int(b.xdata))); y,y1=sorted((int(a.ydata),int(b.ydata)))
            roi=(max(0,x),max(0,y),min(w,x1),min(h,y1))
            if self.scale is not None and overlaps(roi,self.scale.box):
                self.note('ROI contains the scale annotation. Select a different ROI.')
                return
            self.roi=roi; self.invalidate()
            selected_epoch=self.generation
            self.root.after_idle(lambda: self.source() if self.generation==selected_epoch else None)
        self.selector=RectangleSelector(self.ax,done,useblit=True,button=[1],minspanx=16,minspany=16,spancoords='data',interactive=False)
    def fullroi(self):
        if self.img is None:return
        h,w=self.img.shape[:2]
        roi=exclude_scale((0,0,w,h),self.scale.box if self.scale else None)
        if roi is None:
            self.note('No usable full field; select ROI manually.'); return
        self.roi=roi; self.invalidate(); self.source()
        self.note('Full usable field (scale annotation excluded).' if self.scale else 'Full field | check that no annotation is included.')
    def clickmode(self,mode):
        if self.img is None:return
        self.source(); self.points=[]; self.note('Click two endpoints in the source image. Use toolbar zoom first if needed.')
        def click(e):
            if e.inaxes!=self.ax or e.xdata is None:return
            self.points.append((e.xdata,e.ydata)); self.ax.plot(e.xdata,e.ydata,'r+',ms=8); self.canvas.draw_idle()
            if len(self.points)==2:
                self.clear_events(); d=float(np.linalg.norm(np.subtract(*self.points))); self.ax.plot(*np.array(self.points).T,'r-'); self.canvas.draw_idle()
                if mode=='cal':
                    if d<1: self.note('Endpoints coincide. Repeat calibration.'); return
                    val=simpledialog.askfloat('Scale bar','Known length [µm]',initialvalue=float(self.vars['bar_um'].get() or 20),minvalue=.0001)
                    if val:
                        self.loading=True
                        try:
                            self.vars['bar_um'].set(str(val)); self.vars['bar_px'].set(f'{d:.4f}'); self.cal_ok.set(True)
                            self.cal_method='manual endpoints'
                            self.scale_label.configure(text=f'Manual endpoints | {val/d:.6f} µm/px')
                        finally:
                            self.loading=False
                        self.invalidate()
                        self.note(f'Calibration: {val/d:.6f} µm/px')
                else:
                    try: q=float(self.vars['bar_um'].get())/float(self.vars['bar_px'].get()); self.note(f'Measured: {d:.2f} px = {d*q:.3f} µm (check calibration)')
                    except Exception: self.note(f'Measured: {d:.2f} px; calibration missing')
        self.clickid=self.canvas.mpl_connect('button_press_event',click)
    def settings(self):
        v=lambda k:self.vars[k].get(); return Settings(um_per_px=float(v('bar_um'))/float(v('bar_px')),roi=self.roi,mode=v('mode'),method=v('method'),offset=float(v('offset')),bright=self.bright.get(),correction=self.correct.get(),background_um=float(v('background')),adaptive_um=float(v('adaptive')),min_area_um2=float(v('min_area')),diameter_um=float(v('diameter')),window_um=float(v('window')),samples=int(v('samples')))
    def run(self):
        if self.img is None or self.busy:return
        try:
            s=self.settings()
            if not np.isfinite(s.um_per_px) or s.um_per_px<=0:
                raise ValueError('Enter a positive scale length and pixel measurement.')
        except Exception as e: messagebox.showerror('Settings',str(e)); return
        if self.scale is not None and overlaps(self.roi,self.scale.box):
            messagebox.showwarning('ROI','Exclude the detected scale label from the analysis ROI.'); return
        if not self.cal_ok.get() and not messagebox.askyesno('Calibration','Calibration has not been verified. Run an exploratory analysis anyway?'):return
        self.clear_events(); self.invalidate()
        cal=dict(calibration_verified=bool(self.cal_ok.get()),calibration_method=self.cal_method,
                 calibration_bar_um=float(self.vars['bar_um'].get()),
                 calibration_bar_px=float(self.vars['bar_px'].get()))
        if self.scale is not None:
            cal.update(scale_geometry_px=self.scale.bar_px,scale_label_similarity=self.scale.similarity,
                       scale_label_margin=self.scale.margin,scale_label_box=list(self.scale.box))
        try:
            self.job=self.pool.submit(analyze_job,self.img,s,cal)
        except Exception as e:
            self.note('Could not start analysis: '+str(e)); return
        self.job_kind='analysis'; self.job_generation=self.generation
        self.busy=True; self.sync_actions()
        self.note('RUNNING | analysis in background; you may switch source images.')
    def poll(self):
        if self.job is not None and self.job.done():
            job,kind,epoch=self.job,self.job_kind,self.job_generation
            self.job=None; self.busy=False
            stale=(kind=='analysis' and epoch!=self.generation)
            try:
                result=job.result()
                if stale:
                    self.note('Previous analysis finished | discarded because source/settings changed.')
                elif kind=='analysis':
                    self.r=result; self.update_table()
                    self.vars['view'].set('Segmentation overlay')
                    self.draw_result()
                    self.note('DONE | inspect boundaries and focus before using values.')
                elif kind=='export':
                    folder,tex=result
                    font='newpx LaTeX' if tex else 'native serif'
                    self.note(f'EXPORTED | {folder} | {font}')
            except Exception as e:
                self.note('ERROR | '+str(e))
                if not stale: messagebox.showerror('CMA',str(e))
            finally:
                self.sync_actions()
        self.root.after(60,self.poll)
    def update_table(self):
        self.table.delete(*self.table.get_children()); s=self.r['summary']; fmt=lambda x,n=3:'—' if x is None else f'{x:.{n}f}'
        for k,v in [('Calibration [µm/px]',fmt(s['um_per_px'],5)),('ROI area [µm²]',fmt(s['roi_area_um2'],1)),('Area fraction [%]',fmt(s['area_fraction']*100,2)),('Line fraction [%]',fmt(s['line_fraction']*100,2)),('Point fraction [%]',fmt(s['point_fraction']*100,2)),('Threshold (median)',fmt(s['threshold_median'])),('Detected objects',s['detected']),('Accepted fibres',s['accepted']),('Mean diameter [µm]',fmt(s['diameter_mean_um'])),('Diameter SD [µm]',fmt(s['diameter_sd_um'])),('Mean NN [µm]',fmt(s['nn_mean_um'])),('Window [µm]',fmt(s['window_actual_um'])),('Calibration verified',str(s['calibration_verified']))]: self.table.insert('','end',text=k,values=(v,))
    def draw_result(self):
        if self.r is None:return
        self.clear_events(); render(self.fig,self.r,self.vars['view'].get()); self.canvas.draw_idle(); self.toolbar.update()
    def export(self):
        if self.r is None or self.busy:return
        folder=filedialog.askdirectory(title='Choose export parent folder')
        if not folder:return
        from datetime import datetime
        p=Path(folder)/(self.path.stem+'_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
        try:
            self.job=self.pool.submit(export_job,self.r,p,self.path.name)
        except Exception as e:
            self.note('Could not start export: '+str(e)); return
        self.job_kind='export'; self.job_generation=self.generation
        self.busy=True; self.sync_actions()
        self.note('EXPORTING | CSV, images and plots in background; source navigation available.')
    def close(self):
        # A job may finish after the window closes; never terminate an
        # export mid-write or call Tk from the child process.
        self.pool.shutdown(wait=False,cancel_futures=True)
        self.root.destroy()

if __name__=='__main__':
    mp.freeze_support()
    root=tk.Tk(); App(root); root.mainloop()
