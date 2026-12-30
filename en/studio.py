# SPDX-License-Identifier: CC-BY-SA-3.0
from core import *
from point_editor import PointEditor
from profiles import Record,collect,save_records,from_image,suggested_light
from mixed import read_target,extra,trial,single_four,combine_a5
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from PIL import ImageTk, ImageDraw
import sys,threading,queue,traceback
NAVY='#102f4c'; BLUE='#1467af'; PALE='#ecf2f7'; MUTED='#48627a';GREEN='#007564'; FONT='Segoe UI'
TYPES=[('Scans and documents','*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.pdf'),('All files','*.*')]
INTENTS={'Relative colorimetric':RELATIVE,'Perceptual':PERCEPTUAL}
GUIDE="""Size & printer reads printer preferences for this session. Set a physical width, height, scale or choose Fit. Choose A4 two-up for sequential originals or duplicate pairs. Print the PDF at 100%. Proof PNG saves the positive calibrated image without film marks, one PNG per page.\n\nSelect a 101-step K profile, then Add A5 CMYK. Open a cropped print of the A5 CMYK chart. Verify the dots, combine, then use the trial mix or print a mixed chart. Save the new profile. The original K profile remains available.

Brightness and contrast apply to every page before inversion. Use +/− for single steps or Reset to restore both. New originals start at zero. Calibration is unchanged.

 Cyanotype Studio 2.1.0 · English (AI-translated)

English · Windows x64 · [CC BY-SA 3.0](LICENSE)

Create digital negatives using a cyanotype you exposed yourself. Unzip the English Windows package and run CyanotypeStudio-EN.exe. This portable build is unsigned. Processing stays local. The original Chinese chart labels and geometry are retained for recognition.

 Calibrate
Print targets/K-A5-1pct.pdf at actual size on film. Expose, wash and allow the print to stabilize. Scan in color at 300 dpi without automatic corrections. Use Open chart and check that dots land at patch centers. For manual alignment click K100, K91, K10, K1, then the isolated K0. Select multiple scans for separate profiles. Save all writes individual JSON files. Select one profile for the current batch.

 Phone
Print targets/A4-White-Field.pdf landscape on matte white paper. Lock the phone overhead with fixed exposure, white balance and focus. Disable flash and HDR. Capture the blank sheet, then place the A5 print within the corner marks and shoot again. Include every marker. Choose Phone and select the blank first, then matching print photos.

 Edit points
Click a sample or choose Edit points. Orange flags possible outliers. Use Ctrl or Shift for multiple selections. Exclude skips samples and interpolates gaps. Keep good endpoints, as missing ends use the nearest valid value. Double-click to enter linear luminance Y before correction (0–1). Restore returns original readings. Apply edits and save. Reopening a scan measures it again. Density is estimated as −log10(Y / fitted white).

 Lamp correction
Base correction normalizes chart readings using blue gaps. Lamp correction changes the film itself. Dark areas on the map receive more blocking ink. Choose Centered for repeatable center hotspots. Zero disables correction. Auto rotates the landscape map clockwise by 90 degrees for portrait pages. Match position, paper size and lamp distance. Glare and coating can bias the estimate. Test strips first. Clear film cannot increase exposure at weak edges.

 CMYK mix
Use targets/CMYK-K-A4.pdf or crop a print of targets/CMYK-A5-5pct.pdf. The latter measures 21 steps per ink. Open CMYK mix and check the film ink limit. Single inks only estimate overprints. Create chart, print at actual size, expose and import again with the bottom code intact. Verify Measured CMYK and the recipe. Preserve separations in the print driver.

 Export
Choose positive originals. Relative colorimetric maps linear luminance with black point compensation. Perceptual distributes tones by L*. Print proof estimates uniform light. Lamp proof includes estimated residual unevenness. Negative shows film coverage. Mirror for contact orientation if needed. Preview covers the first page only. Export creates raster PDF or individual TIFF pages. Print at actual size with no further inversion.

"""
if not getattr(sys, 'frozen', False):
    sys.path.append(str(Path(__file__).resolve().parent.parent))
from stack_ui import Launcher
from paper import Paper,pair_pdf
from paper_ui import edit_layout,sizes_text
from proofs import export_proofs
from stacking import StackOptions

class App:
    def __init__(self,r,back=None):
        self.r=r;r.title('Cyanotype Studio 2.1.0 / English (AI-translated)');r.configure(bg=PALE)
        r.iconbitmap(str(BASE/'blue.ico'))
        width,height=r.winfo_screenwidth()-42,r.winfo_screenheight()-85
        native=r.winfo_fpixels('1i')/96
        scale=max(1.,min(native,width/1060,height/670))
        self.px=px=lambda n:round(n*scale)
        if scale < native:
            r.tk.call('tk','scaling',scale*96/72)
        r.geometry(f'{min(px(1180),width)}x{min(px(794),height)}')
        r.minsize(min(width,px(1030)),min(height,px(645)))
        ttk.Style(r).configure('Treeview',rowheight=px(24))
        r.option_add('*Font',(FONT,10));r.option_add('*Button.Cursor','hand2')
        self.en=True
        self.paper=Paper(en=self.en)
        self.records=[];self.record_index=-1
        self.q=queue.Queue();self.busy=False;self.profile=None;self.scan=None;self.xy=None;self.files=[];self.pic=None;self.points=None;self.current=None;self.buttons=[]
        self.intent_name=tk.StringVar(value='Relative colorimetric');self.intent=RELATIVE;self.previews={}
        self.mode='scan';self.mirror=tk.BooleanVar();self.dpi=tk.StringVar(value='300');self.fmt=tk.StringVar(value='PDF')
        self.status=tk.StringVar(value='Open a print scan or load a saved profile.')
        self.scantitle=tk.StringVar(value='No scan yet');self.docname=tk.StringVar(value='Choose PDF, TIFF, PNG or JPEG files')
        self.title=tk.StringVar(value='Alignment');self.metric=tk.StringVar(value='Relative density D / Film K')
        self.help=tk.StringVar(value='Keep all 101 patches including 0% at the bottom.')
        head=tk.Frame(r,bg=NAVY,height=px(62));head.pack(fill='x');head.pack_propagate(False)
        if back:self.btn(head,'‹ Modes',back,'dark').pack(side='left',padx=(12,0))
        self.label(head,'Cyanotype Studio',17,'white',True).pack(side='left',padx=(22,15))
        self.label(head,'ENGLISH   /   AI-TRANSLATED',9,'#a1cbe8',True).pack(side='left')
        self.btn(head,'Guide',self.guide,kind='dark').pack(side='right',padx=18,pady=12)
        self.lamp_button=self.btn(head,'Lamp correction',self.lamp_dialog,kind='dark')
        self.lamp_button.pack(side='right',pady=12)
        self.btn(head,'Add A5 CMYK',self.append_a5,kind='dark').pack(side='right',padx=8,pady=12)
        foot=tk.Frame(r,bg='#dfeaf3',height=px(34));foot.pack(side='bottom',fill='x');foot.pack_propagate(False)
        self.label(foot,self.status,9,NAVY).pack(side='left',padx=18)
        body=tk.Frame(r,bg=PALE);body.pack(fill='both',expand=True,padx=14,pady=12)
        rail=tk.Frame(body,bg='white',width=px(400));rail.pack(side='right',fill='y',padx=(12,0));rail.pack_propagate(False)
        side=tk.Frame(rail,bg='white');side.pack(fill='both',expand=True,padx=16,pady=10)
        profile_bar=tk.Frame(side,bg='white');profile_bar.pack(fill='x')
        self.label(profile_bar,'Profile',10,NAVY,True).pack(side='left',padx=(0,5))
        self.btn(profile_bar,'Save all',self.save_all).pack(side='right',padx=(5,0))
        self.pick=ttk.Combobox(profile_bar,state='readonly',width=16)
        self.pick.pack(side='left',fill='x',expand=True)
        self.pick.bind('<<ComboboxSelected>>',lambda _:self.select_record(self.pick.current()))
        self.label(side,self.scantitle,9,MUTED).pack(anchor='w',pady=(1,5))
        self.row(side,[('Open chart',self.open_scan,'blue'),('Phone',lambda:self.open_scan(True),'blue'),('Load',self.load,'light')])
        self.row(side,[('Align',self.manual_start,''),('Save',self.save,''),('Edit points',self.table,'')])
        self.label(side,self.metric,9,BLUE,True).pack(anchor='w',pady=(9,1))
        self.plot=tk.Canvas(side,bg='white',highlightthickness=0,height=36);self.plot.pack(fill='both',expand=True)
        self.plot.bind('<Configure>',lambda e:self.graph())
        tk.Frame(side,bg='#dce6ef',height=1).pack(fill='x',pady=7)
        line=tk.Frame(side,bg='white');line.pack(fill='x')
        self.mode_label=tk.StringVar(value='02    K negative')
        self.label(line,self.mode_label,10,NAVY,True).pack(side='left')
        self.btn(line,'CMYK mix',self.mixer).pack(side='right')
        self.label(side,self.docname,9,MUTED).pack(anchor='w',pady=(2,5))
        self.btn(side,'Choose originals…',self.add).pack(fill='x')
        opts=tk.Frame(side,bg='white');opts.pack(fill='x',pady=7)
        self.label(opts,'Format',9).pack(side='left')
        ttk.Combobox(opts,values=['PDF','TIFF'],width=5,textvariable=self.fmt,state='readonly').pack(side='left',padx=(6,12))
        self.label(opts,'Resolution',9).pack(side='left')
        ttk.Combobox(opts,values=['150','300','450','600'],width=5,textvariable=self.dpi,state='readonly').pack(side='left',padx=6)
        self.label(opts,'dpi',9).pack(side='left')
        self.row(side,[('Size & printer',self.page_setup,''),('Proof PNG',self.proof_png,'')])
        tk.Checkbutton(side,text='Mirror horizontally for contact printing',variable=self.mirror,bg='white',fg=NAVY,activebackground='white',command=self.refresh).pack(anchor='w')
        row=tk.Frame(side,bg='white');row.pack(fill='x',pady=(1,5))
        self.label(row,'Intent',9,MUTED).pack(side='left',padx=(0,8))
        self.intent_buttons=[]
        for name in INTENTS:
            radio=tk.Radiobutton(row,text=name,value=name,variable=self.intent_name,
                font=(FONT,10),command=self.change_intent,bg='white',activebackground='white',
                fg=BLUE,selectcolor='#ebf4fb',cursor='hand2',padx=4)
            radio.pack(side='left',padx=3)
            self.intent_buttons.append(radio)
        self.btn(side,'Export negative',self.output,'blue').pack(fill='x',ipady=3)
        left=tk.Frame(body,bg='white');left.pack(side='left',expand=True,fill='both')
        top=tk.Frame(left,bg='white');top.pack(fill='x',padx=12,pady=10)
        self.label(top,self.title,11,NAVY,True).pack(side='left')
        for mode,text in [('light','Lamp proof'),('proof','Print proof'),('plate','Negative'),('doc','Original'),('scan','Samples')]:
            self.btn(top,text,lambda m=mode:self.switch(m)).pack(side='right',padx=2)
        self.label(left,self.help,9,MUTED).pack(side='bottom',pady=10,anchor='w',padx=15)
        self.tones=[tk.IntVar(value=0),tk.IntVar(value=0)]
        self.tone_job=None
        controls=tk.Frame(left,bg='white')
        controls.pack(side='bottom',fill='x',padx=12,pady=(6,0))
        controls.columnconfigure(2,weight=1)
        self.tone_scales=[]
        for i,label in enumerate(('Brightness', 'Contrast')):
            var=self.tones[i]
            self.label(controls,label,10,NAVY,True).grid(row=i,column=0,sticky='w',padx=(0,8))
            for col,step,symbol in [(1,-1,'−'),(3,1,'+')]:
                self.btn(controls,symbol,lambda v=var,d=step:self.step_tone(v,d)).grid(row=i,column=col,pady=1)
            slider=tk.Scale(controls,from_=-100,to=100,variable=var,orient='horizontal',
                showvalue=False,bg='white',highlightthickness=0,bd=0,troughcolor=PALE,
                activebackground=BLUE,sliderlength=16,command=self.queue_tones)
            slider.grid(row=i,column=2,sticky='ew',padx=6)
            self.tone_scales.append(slider)
            self.label(controls,var,10,BLUE,True).grid(row=i,column=4)
        controls.columnconfigure(4,minsize=px(44))
        self.btn(controls,'Reset',self.reset_tones).grid(row=0,column=5,rowspan=2)
        self.canvas=tk.Canvas(left,bg='#edf3f8',highlightthickness=0,cursor='crosshair')
        self.canvas.pack(fill='both',expand=True,padx=12)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.canvas.bind('<Button-1>',self.click);self.canvas.bind('<Motion>',self.hover)
        self.canvas.bind('<Button-3>',self.undo);r.bind('<Escape>',self.cancel)
        r.protocol('WM_DELETE_WINDOW',self.close)
        self.demo=ImageOps.colorize(Image.open(BASE/'reference.png').convert('L'),'#faf5e7','#163e65')
        self.refresh();r.after(70,self.poll)
    def label(self,p,text,sz=10,color=NAVY,bold=False):
        return tk.Label(p,bg=p['bg'],fg=color,font=(FONT,sz,'bold' if bold else 'normal'),**({'text':text} if isinstance(text,str) else {'textvariable':text}))
    def btn(self,p,text,cmd,kind='light'):
        bg,fg={'blue':(BLUE,'white'),'dark':('#254866','white')}.get(kind,('#e8f1f9',NAVY))
        b=tk.Button(p,text=text,command=lambda:None if self.busy else cmd(),bg=bg,fg=fg,activebackground='#b6d8ed',activeforeground=NAVY,relief='flat',bd=0,padx=9,pady=5,font=(FONT,10))
        self.buttons.append(b);return b
    def row(self,p,items):
        f=tk.Frame(p,bg='white');f.pack(fill='x',pady=2)
        for i,(name,cmd,kind) in enumerate(items):
            f.columnconfigure(i,weight=1,uniform='a')
            self.btn(f,name,cmd,kind).grid(row=0,column=i,sticky='ew',padx=(4 if i else 0,0))
    def close(self):
        if self.busy:self.status.set('Wait for processing to finish before closing.')
        else:self.r.destroy()
    def run(self,msg,fn,done):
        if self.busy:return
        self.pick.config(state='disabled')
        for radio in self.intent_buttons+self.tone_scales:radio.config(state='disabled')
        self.busy=True;self.status.set(msg);self.r.configure(cursor='watch')
        def worker():
            try:self.q.put((done,fn()))
            except Exception as e:self.q.put((None,str(e) or type(e).__name__))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                cb,a=self.q.get_nowait()
                if cb=='warning':mb.showwarning('White-field warning',a);continue
                if cb=='progress':self.status.set(a);continue
                self.busy=False;self.r.configure(cursor='')
                self.pick.config(state='readonly')
                for radio in self.intent_buttons+self.tone_scales:radio.config(state='normal')
                if cb is None:self.status.set('Incomplete. Check the files.');mb.showerror('Processing failed',a)
                else:cb(a)
        except queue.Empty:pass
        finally:self.r.after(70,self.poll)
    def guide(self):
        w=tk.Toplevel(self.r);w.title('Cyanotype Studio / Guide (AI-translated)');w.geometry(f'{self.px(670)}x{self.px(565)}')
        sc=ttk.Scrollbar(w);sc.pack(side='right',fill='y')
        t=tk.Text(w,wrap='char',fg=NAVY,bg='white',padx=20,pady=16,spacing2=5,spacing3=5,relief='flat',yscrollcommand=sc.set)
        sc.config(command=t.yview);t.pack(fill='both',expand=True);t.insert('1.0',GUIDE);t.config(state='disabled')
    def open_scan(self,phone=False):
        white=None
        if phone:
            white=fd.askopenfilename(title='Step 1 / Select the blank A4 white-field photo',filetypes=TYPES)
            if not white:return
        paths=fd.askopenfilenames(title='Step 2 / Select A5 print photos taken under the same conditions' if phone else 'Select print scans for separate calibration',filetypes=TYPES)
        if paths:self.import_records(paths,white)
    def import_records(self,paths,white=None):
        def work():
            return collect(paths,white,lambda text:self.q.put(('progress',text)))
        def done(result):
            entries,errors,fallback=result
            if entries:
                self.register(entries)
                warnings=[v.name+'   '+v.warning for v in entries if v.warning]
                if warnings:mb.showwarning('Check white field','\n'.join(warnings[:6]))
                if len(entries)>1:self.status.set(f'Loaded {len(entries)} profiles. Choose one from the list.')
            if fallback:
                if mb.askyesno('No chart detected','Is this a K or mixed chart? Select five centers manually?'):
                    self.register([fallback]);self.manual_start()
                else:self.status.set('No new profile. Previous selection retained.')
            elif errors:
                mb.showwarning('Some files could not be calibrated',f'Loaded {len(entries)}, skipped {len(errors)}. Open a single file to align manually.\n\n'+'\n'.join(errors[:6]))
                if not entries:self.status.set('No new profile. Previous selection retained.')
        self.run('Reading profiles…',work,done)
    def register(self,entries):
        start=len(self.records)
        self.records.extend(entries)
        self.refresh_names()
        self.select_record(start,True)
    def refresh_names(self):
        self.pick.config(values=[f'{i+1} · {rec.title()}' for i,rec in enumerate(self.records)])
        if self.record_index>=0:self.pick.current(self.record_index)
    def select_record(self,index,show_scan=False):
        if self.busy or not 0<=index<len(self.records):return
        rec=self.records[index]
        self.record_index=index;self.pick.current(index)
        self.scan=rec.scan();self.profile=rec.profile;self.xy=rec.xy;self.points=None
        if not self.profile or show_scan or self.current is None:self.mode='scan'
        self.update_profile()
        if self.profile is None:
            self.manual_start();return
        p=self.profile
        about=('Mix '+self.recipe_text()) if p.verified else ('CMYK available. Open CMYK mix.' if p.channels is not None else 'K profile')
        self.status.set(f'Profile {index+1}/{len(self.records)} · {rec.name} · '+about+'   ·   '+self.lamp_text())
    def save_all(self):
        if not any(r.profile for r in self.records):return mb.showinfo('Save all','Open a print chart first.')
        folder=fd.askdirectory(title='Save individual profiles')
        if folder:
            paths=save_records(self.records,folder)
            self.status.set(f'Saved {len(paths)} profiles to {folder}')
            mb.showinfo('Save complete',self.status.get())
    def recipe_text(self):
        return '   '.join(f'{name} {int(v)}%' for name,v in zip('CMYK',self.profile.recipe or [0,0,0,100]))
    def append_a5(self):
        base=self.profile
        if not base or base.coarse or base.verified or self.points is not None:
            return mb.showinfo('Add A5 CMYK','Select a 101-step K profile first.')
        rec=self.records[self.record_index]
        path=fd.askopenfilename(title='Add A5 CMYK',filetypes=TYPES)
        if not path:return
        def read():
            image=first(path,2600)
            result=single_four(image)
            if result is None:raise ValueError('No A5 CMYK print detected. Crop to the four paper edges and try again.')
            chart,xy=result
            return image,xy,combine_a5(base,chart,path)
        def review(data):
            image,xy,merged=data
            win=tk.Toplevel(self.r)
            win.title('Add A5 CMYK');win.configure(bg='white');win.transient(self.r);win.grab_set()
            f=tk.Frame(win,bg='white');f.pack(padx=15,pady=12)
            self.label(f,rec.name[:32]+' + '+merged.cmyk_source[:32],10,NAVY,True).pack()
            w,h=image.size
            image.thumbnail((min(self.px(720),win.winfo_screenwidth()-90),min(self.px(510),win.winfo_screenheight()-250)))
            draw=ImageDraw.Draw(image)
            for i,(x,y) in enumerate(xy):
                x,y=x*image.width/w,y*image.height/h
                draw.ellipse((x-3,y-3,x+3,y+3),outline='#00ffb8',width=2)
                if i%21 in (0,20):
                    draw.text((x,y-10),'CMYK'[i//21]+('100' if i%21==0 else '0'),anchor='ms',fill='white',stroke_width=1,stroke_fill='black')
            win.thumb=ImageTk.PhotoImage(image)
            tk.Label(f,image=win.thumb).pack(pady=6)
            self.label(f,'Check all 84 dots. Use the same film, exposure and processing as the K chart.',9).pack(pady=4)
            def accept():
                win.destroy()
                name=Path(rec.name).stem[:36]+' + '+Path(path).stem[:36]+'.png'
                self.register([Record(name,merged,rec.xy,rec.encoded,rec.white,rec.warning)])
                self.mixer()
            self.row(f,[('Cancel',win.destroy,''),('Combine and mix',accept,'blue')])
        self.run('Reading A5 CMYK…',read,review)
    def mixer(self):
        p=self.profile
        if p and p.channels is None and not p.verified:return self.append_a5()
        if not p:
            return mb.showinfo('CMYK mix','Import the combined A4 chart or a cropped A5 CMYK print. K alone cannot predict other inks.')
        if p.verified:
            return mb.showinfo('Measured CMYK',self.recipe_text()+'\nMeasured curves are tied to the recipe. Reopen the CMYK chart to change it.')
        win=tk.Toplevel(self.r);win.title('CMYK mix / Trial and measurement');win.configure(bg='white');win.transient(self.r);win.grab_set()
        f=tk.Frame(win,bg='white');f.pack(padx=22,pady=18)
        self.label(f,'Single-ink response and mix',14,NAVY,True).pack(anchor='w')
        self.label(f,'ΔD measures the print density change from 0 to 100%, not film density.',9).pack(anchor='w',pady=6)
        grid=tk.Frame(f,bg=PALE);grid.pack(fill='x',pady=6)
        if p.cmyk_source:self.label(f,'A5 CMYK · '+p.cmyk_source[:48],9,BLUE).pack(anchor='w')
        vals=[];summary=tk.StringVar()
        def changed(*unused):
            try:
                total=sum(int(v.get()) for v in vals)
                summary.set(f'Peak coverage {total}% / Check film ink capacity.')
            except ValueError:summary.set('Enter whole percentages.')
        for i,(ch,val,row) in enumerate(zip('CMYK',p.recipe or p.recommend(),p.responses())):
            grid.columnconfigure(i,weight=1)
            self.label(grid,ch,13,BLUE,True).grid(row=0,column=i,pady=6)
            self.label(grid,f'ΔD  {row[-1]:.3f}',9).grid(row=1,column=i)
            v=tk.StringVar(value=str(int(val)));vals.append(v);v.trace_add('write',changed)
            tk.Spinbox(grid,from_=0,to=100,width=6,textvariable=v,state='disabled' if ch=='K' else 'normal').grid(row=2,column=i,pady=9,padx=8)
        changed();self.label(f,summary,10,GREEN,True).pack(anchor='w',pady=5)
        self.label(f,'Overprints are estimates. Print and expose a mixed chart, then read it back.',9).pack(anchor='w',pady=5)
        def recipe():
            try:
                a=[int(v.get()) for v in vals]
                if min(a)<0 or max(a)>100 or not 100<sum(a)<=300:raise ValueError()
                return a
            except ValueError:mb.showwarning('Adjust mix','Use integers from 0 to 100 per channel. Total must exceed 100 and stay within 300%.',parent=win)
        def apply(use):
            a=recipe() if use else None
            if use and not a:return
            p.set_mix(a);win.destroy();self.update_profile()
            self.status.set(p.mode_name+'   /   '+self.recipe_text())
        def print_trial():
            a=recipe()
            if not a:return
            dest=fd.asksaveasfilename(parent=win,defaultextension='.pdf',filetypes=[('PDF','*.pdf')],initialfile='A5-MIX-'+'-'.join(map(str,a))+'.pdf')
            if dest:
                trial(dest,a);mb.showinfo('Mixed chart created','Print at actual A5 size. Expose and reopen. Check the code and recipe.',parent=win)
        def save():
            dst=fd.asksaveasfilename(parent=win,defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='CMYK-84.csv')
            if dst:
                with open(dst,'w',encoding='utf-8-sig',newline='') as fdout:
                    w=csv.writer(fdout);w.writerow(['Channel','Ink %','Measured Y','Fitted ΔD','Fit Y','State'])
                    for ch,row,fit in zip('CMYK',p.channels,p.responses()):
                        for j in range(21):w.writerow([ch,j*5,row[j],fit[j],(p.effective_channels if p.effective_channels is not None else p.channels)['CMYK'.index(ch),j],p.mark(ch,j*5) or 'Review'])
        self.row(f,[('K only',lambda:apply(False),''),('CMYK CSV',save,''),('Use trial',lambda:apply(True),''),('Create chart',print_trial,'blue')])
    def lamp_text(self):
        p=self.profile
        if p and p.spatial:return 'Legacy zones'
        if not p or not p.strength:return 'Lamp off'
        angle='Auto' if p.turn==-1 else str(p.turn)+'°'
        return f'Lamp {p.strength}% · '+('Centered' if p.radial else 'Measured')+'  ·  '+angle
    def lamp_dialog(self):
        p=self.profile
        if p is None:return mb.showinfo('Lamp correction','Open a print chart or profile first.')
        win=tk.Toplevel(self.r);win.title('Lamp correction / Exposure map');win.transient(self.r);win.grab_set()
        win.configure(bg='white');win.resizable(False,False)
        f=tk.Frame(win,bg='white');f.pack(padx=20,pady=12)
        self.label(f,'Lamp correction',14,NAVY,True).pack(anchor='w')
        ok=p.valid and p.correct
        hint='Estimated from 110 gaps. Darker blue adds more blocking ink.' if ok else 'No reliable gap data. Use the centered model.'
        self.label(f,hint,9).pack(anchor='w',pady=4)
        opt=tk.Frame(f,bg='white');opt.pack(fill='x')
        radial=tk.BooleanVar(value=p.radial or not ok)
        level=tk.IntVar(value=p.strength)
        dirs={'Auto':-1,'0°':0,'90°':90,'180°':180,'270°':270}
        turn=tk.StringVar(value=next(k for k,v in dirs.items() if v==p.turn))
        dim=self.current.size if self.current else (210,148)
        canvas=tk.Canvas(f,width=460,height=192,bg=PALE,highlightthickness=0)
        canvas.pack(fill='x',pady=5)
        message=tk.StringVar();self.label(f,message,9,BLUE,True).pack(anchor='w')
        suggested=0 if p.warning else suggested_light(p)
        def redraw(*_):
            w,h=(246,174) if dim[0]>=dim[1] else (123,174)
            field=lamp_map(p,w,h,dirs[turn.get()],radial.get())
            yy,xx=np.unravel_index(field.argmax(),field.shape)
            scaled=np.clip((field-.70)/.72,0,1)
            a=np.uint8([211,235,244]+scaled[...,None]*[-206,-191,-150])
            canvas.img=ImageTk.PhotoImage(Image.fromarray(a))
            canvas.delete('all');canvas.create_image(138,96,image=canvas.img)
            for i,(txt,col) in enumerate([('Deep blue','#0a3667'),('Median','#4183b1'),('Pale blue','#bfddee')]):
                y=48+46*i
                canvas.create_rectangle(296,y-9,316,y+9,outline='',fill=col)
                canvas.create_text(331,y,text=txt,anchor='w',fill=NAVY,font=(FONT,10))
            note='Leave off or test manually' if not suggested else f'Suggested trial {suggested}%'
            message.set(f'Strength {level.get()}% / '+note)
        for value,label in [(False,'Measured'),(True,'Centered')]:
            tk.Radiobutton(opt,text=label,variable=radial,value=value,bg='white',command=redraw,state='normal' if (ok or value) else 'disabled').pack(side='left')
        angle=ttk.Combobox(opt,width=6,textvariable=turn,values=list(dirs),state='readonly')
        angle.pack(side='right');angle.bind('<<ComboboxSelected>>',redraw)
        self.label(opt,'Rotation',9).pack(side='right',padx=5)
        tk.Scale(f,from_=0,to=100,resolution=5,variable=level,orient='horizontal',showvalue=False,command=redraw,bg='white',activebackground=BLUE,troughcolor='#c4dfef',highlightthickness=0).pack(fill='x',pady=6)
        self.label(f,'Auto uses 0° landscape and 90° clockwise portrait. Match size and position.',9).pack(anchor='w')
        self.label(f,'Replaces zone mapping. Glare and coating affect estimates.',9).pack(anchor='w',pady=(2,8))
        def apply():
            p.spatial=False
            set_lamp(p,level.get(),dirs[turn.get()],radial.get())
            win.destroy()
            if self.current and self.points is None and self.mode!='plate':self.mode='light'
            self.update_profile();self.status.set(self.lamp_text()+' / Save profile to retain settings.')
        def choose(n):
            level.set(n);redraw()
        self.row(f,[('Disable',lambda:choose(0),''),('Estimate',lambda:(radial.set(not ok),choose(suggested)),''),('Cancel',win.destroy,''),('Apply',apply,'blue')])
        redraw()
    def update_profile(self):
        p=self.profile
        if self.record_index>=0:
            entry=self.records[self.record_index]
            entry.profile=p;entry.xy=self.xy
            self.refresh_names()
        self.lamp_button.config(text='Lamp correction'+(f'  {p.strength}%' if p and p.strength else ''))
        self.mode_label.set('02    '+(p.mode_name if p else 'K only')+' negative')
        if p:
            state='Base corrected' if p.valid and p.correct else 'Base uncorrected'
            self.scantitle.set(f'101 · {state} · Review {int(p.bad.sum())}'+(' · Zones on' if p.spatial else ''))
            if p.coarse:self.scantitle.set('84 CMYK · 21 K samples · Check alignment')
            elif p.channels is not None:self.scantitle.set(f'CMYK + K · {state} · Review {p.bad.sum()}')
            elif p.verified:self.scantitle.set(self.recipe_text())
            self.metric.set(f'Density D · Black {(-np.log10(max(p.black,1e-6)/p.white)):.3f} / White 0')
            self.status.set('Check samples and density curve before choosing originals.' if self.scan else 'Profile loaded. Choose originals.')
        else:
            self.scantitle.set('Finish alignment');self.metric.set('Relative density D / Film K')
        self.graph();self.refresh()
    def manual_start(self):
        if not self.scan:return mb.showinfo('Align','Open a print scan first.')
        self.mode='scan';self.points=[];self.refresh()
    def cancel(self,e=None):
        if self.busy:return
        self.points=None;self.refresh()
    def undo(self,e):
        if self.points and not self.busy:self.points.pop();self.refresh()
    def click(self,e):
        if self.busy:return
        if self.pic==None:return
        if self.points is None:
            point=self.hit_point(e)
            if point:return self.table(*point)
            if self.mode=='scan' and self.scan is None and not self.profile:self.open_scan()
            return
        x=(e.x-self.x)/self.scale;y=(e.y-self.y)/self.scale
        if not(0<=x<self.scan.width and 0<=y<self.scan.height):return
        self.points.append((x,y))
        if len(self.points)==5:
            try:
                new,xy=measure(self.scan,manual(self.points),self.points[4])
                extra(self.scan,manual(self.points),new)
                rec=self.records[self.record_index]
                from_image(new,rec.name,rec.white,True,rec.warning)
                self.profile,self.xy=new,xy
                self.points=None;self.update_profile()
            except Exception as exc:self.points=[];mb.showwarning('Realign',str(exc))
        self.refresh()
    def hover(self,e):
        if self.busy or self.points is not None or self.mode!='scan' or self.xy is None:return
        if self.profile.coarse:
            d=np.linalg.norm(self.xy*self.scale+[self.x-e.x,self.y-e.y],axis=1);i=int(d.argmin())
            if d.min()<22:self.status.set(f'{"CMYK"[i//21]} {100-i%21*5}% / Scan Y {self.profile.channels[i//21,20-i%21]:.4f}')
            return
        d=np.linalg.norm(self.xy*self.scale+[self.x-e.x,self.y-e.y],axis=1);i=100-int(d.argmin())
        if d.min()<18:self.status.set(f'K {i}% · D {self.profile.d[i]:.4f} · Y {self.profile.raw[i]:.5f} · Fit {self.profile.fit[i]:.5f}')
    def save(self):
        if not self.profile:return mb.showinfo('Save','Identify a print scan first.')
        path=fd.asksaveasfilename(defaultextension='.json',filetypes=[('Cyanotype profile','*.json')],initialfile=self.records[self.record_index].filename() if self.record_index>=0 else 'Cyanotype-profile.json')
        if path:self.profile.save(path);self.status.set('Profile saved.')
    def load(self):
        paths=fd.askopenfilenames(title='Load photos or saved profiles',filetypes=[('Profiles and prints','*.json *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.pdf'),('Profiles','*.json')])
        if paths:self.import_records(paths)
    def table(self,group=None,k=None):
        if not self.profile:return mb.showinfo('Edit points','Complete calibration first.')
        return PointEditor(self,group,k)
    def hit_point(self,e):
        p=self.profile
        if self.mode!='scan' or p is None or self.xy is None:return None
        result=[]
        for points,colors in [(self.xy,p.coarse),(getattr(p,'extra_xy',None),True)]:
            if points is None:continue
            distance=np.linalg.norm(points*self.scale+[self.x-e.x,self.y-e.y],axis=1)
            i=int(distance.argmin())
            if distance[i]<14:
                g,k=('CMYK'[i//21],100-i%21*5) if colors else ('main',100-i)
                result.append((distance[i],g,k))
        return min(result)[1:] if result else None
    def draw_mark(self,x,y,g,k):
        status=self.profile.mark(g,k)
        if status=='Excluded':
            for sign in [-1,1]:
                self.canvas.create_line(x-5,y-sign*5,x+5,y+sign*5,width=3,fill='#fa3546')
        elif status=='Manual':
            self.canvas.create_rectangle(x-5,y-5,x+5,y+5,fill='#009668',outline='white')
    def graph(self):
        c=self.plot;c.delete('all');w=c.winfo_width()-16;h=c.winfo_height()-21
        if h<15 or w<50:return
        p=self.profile
        for j in range(5):c.create_line(12,6+(h-6)*j/4,w,6+(h-6)*j/4,fill='#dce6ee')
        for i in [0,25,50,75,100]:c.create_text(13+(w-13)*i/100,h+10,text=f'{i}%',font=(FONT,8),fill=MUTED)
        if not p:c.create_text(w/2,h/2,text='Import to see measured and fitted values',fill=MUTED);return
        fit=-np.log10(np.maximum(p.fit,1e-6)/p.white)
        mx=max(.01,max(p.dc),max(fit))
        def pts(a):return [(13+(w-13)*i/100,h-(h-8)*np.clip(d/mx,0,1)) for i,d in enumerate(a)]
        for i,(x,y) in enumerate(pts(p.dc)):
            if not p.kept[i]:
                c.create_text(x,y,text='×',fill='#cd3845');continue
            if p.edited[i]:
                c.create_oval(x-2,y-2,x+2,y+2,fill='#008164',outline='');continue
            c.create_oval(x-1.5,y-1.5,x+1.5,y+1.5,fill='#d47b23' if p.bad[i] else '#71c1d8',outline='')
        c.create_line(*pts(fit),fill=BLUE,width=2)
    def tone_values(self):
        return tuple(v.get() for v in self.tones)
    def step_tone(self,var,step):
        var.set(max(-100,min(100,var.get()+step)))
        self.queue_tones()
    def reset_tones(self):
        for v in self.tones:v.set(0)
        self.queue_tones()
    def queue_tones(self,*_):
        if self.tone_job is not None:self.r.after_cancel(self.tone_job)
        self.tone_job=self.r.after(75,self.apply_tones)
    def apply_tones(self):
        self.tone_job=None
        if self.current is None or self.points is not None:return
        if self.mode=='scan':self.mode='proof' if self.profile else 'doc'
        self.refresh()
    def change_intent(self):
        name=self.intent_name.get()
        nxt=INTENTS[name]
        if nxt==self.intent:return
        def apply(im):
            self.intent=nxt;self.intent_name.set(name)
            if im is not None:
                self.current=im
                self.previews[nxt]=im
            self.refresh()
            self.status.set(name+'   ·   '+('Map L* to print range' if nxt==PERCEPTUAL else 'Linear Y with black point compensation')+' · Auto invert')
        if self.files and nxt not in self.previews:
            # Keep the old selection if decoding the new preview fails.
            self.intent_name.set('Relative colorimetric' if self.intent==RELATIVE else 'Perceptual')
            path=self.files[0]
            self.run('Updating '+name+'preview…',lambda:first(path,1500,nxt),apply)
        else:
            apply(self.previews.get(nxt,self.current))
    def add(self):
        files=fd.askopenfilenames(title='Choose positive originals',filetypes=TYPES)
        if not files:return
        def done(im):
            for v in self.tones:v.set(0)
            self.previews={self.intent:im};self.files=files;self.current=im;self.docname.set(f'{len(files)} files / '+Path(files[0]).name[:24])
            self.status.set('Preview shows page one of the first file. Export includes all pages.')
            self.switch('plate' if self.profile else 'doc')
        self.run('Preparing preview…',lambda:first(files[0],1500,self.intent),done)
    def switch(self,mode):
        if mode!='scan' and self.current is None:return self.add()
        if mode in ('plate','proof','light') and self.profile is None:return mb.showinfo('Profile required','Open a scan or load a profile first.')
        self.mode=mode;self.points=None;self.refresh()
    def refresh(self):
        p=self.profile
        if self.mode=='scan':
            self.title.set('Alignment' if self.scan else ('Measured strip' if p else 'Sample scan'))
            self.pic=self.scan if self.scan else self.demo
            self.help.set('Check centers. Click to edit. Orange indicates review, red crosses indicate exclusions.' if self.scan else 'Click to open a print scan or choose Phone for white-field correction.')
            if p and p.channels is not None:self.help.set('Check row alignment and direction before setting a CMYK mix.')
            if p and not self.scan:
                self.pic=Image.fromarray(np.repeat(p.rgb[::-1].astype('uint8')[None,:,:],18,axis=0)).resize((1212,216),Image.Resampling.NEAREST)
                self.help.set('Measured strip from K100 (left) to K0 (right).')
            if self.points is not None:
                n=len(self.points)
                self.help.set('Click '+['K100 (first row, first)','K91 (first row, last)','K10 (row ten, first)','K1 (row ten, last)','K0 (separate footer patch)'][n]+' center · Right-click to undo, Esc to quit')
                self.title.set(f'Align {n+1} / 5')
        elif self.mode=='doc':
            self.title.set('Original');self.pic=adjust_tones(self.current,*self.tone_values());self.help.set('Original / Page 1')
        elif self.current and p:
            if self.mode in ('proof','light'):
                light=self.mode=='light'
                self.pic=softproof(adjust_tones(self.current,*self.tone_values()),p,self.mirror.get(),self.intent,light)
                self.title.set('Lamp proof' if light else 'Print proof')
                note='Target tones under uniform light'
                if light:
                    note='Estimated lamp and residuals / '+self.lamp_text()
                    if not (p.radial or (p.valid and p.correct)):note='No reliable lamp data. Showing uniform light.'
                self.help.set(self.intent_name.get()+'   /   '+note)
            else:
                k=plate(adjust_tones(self.current,*self.tone_values()),p,self.mirror.get(),self.intent)
                self.pic=p.color(k).convert('RGB') if p.recipe else ImageOps.invert(k);self.title.set(p.mode_name+' negative')
                self.help.set(self.intent_name.get()+' / Inverted / '+('Mirrored' if self.mirror.get() else 'Unmirrored')+' / Do not invert again.')
        self.draw()
    def draw(self):
        c=self.canvas;c.delete('all');w=c.winfo_width();h=c.winfo_height()
        if w<35 or h<35 or not self.pic:return
        im=self.pic;scale=min((w-24)/im.width,(h-24)/im.height)
        if self.mode=='scan' and not self.profile and self.scan is None:scale*=.86
        self.scale=scale
        self.x=(w-im.width*scale)/2;self.y=(h-im.height*scale)/2
        self.photo=ImageTk.PhotoImage(im.resize((max(1,round(scale*im.width)),max(1,round(scale*im.height))),Image.Resampling.BILINEAR))
        c.create_image(w/2,h/2,image=self.photo)
        if self.mode!='scan':return
        pts=self.points if self.points is not None else self.xy
        if pts is not None:
            for i,(x,y) in enumerate(pts):
                x=self.x+x*scale;y=self.y+y*scale
                col='#ffac42' if self.points is not None or (not self.profile.coarse and self.profile.bad[100-i]) else '#02e6ae'
                c.create_oval(x-4,y-4,x+4,y+4,outline=NAVY,width=3)
                c.create_oval(x-4,y-4,x+4,y+4,outline=col,width=2)
                if self.points is None:
                    g,k=('CMYK'[i//21],100-i%21*5) if self.profile.coarse else ('main',100-i)
                    self.draw_mark(x,y,g,k)
        if self.points is None and getattr(self.profile,'extra_xy',None) is not None:
            for j,(x,y) in enumerate(self.profile.extra_xy):
                x=self.x+x*scale;y=self.y+y*scale
                c.create_oval(x-3,y-3,x+3,y+3,outline='#ffcb58',width=2)
                self.draw_mark(x,y,'CMYK'[j//21],100-j%21*5)
    def page_setup(self):
        if self.busy:return
        if not self.files:return self.add()
        g=pages(self.files[0],int(self.dpi.get()),preview=64,intent=self.intent)
        try:size=next(g)[1]
        finally:g.close()
        result=edit_layout(self.r,size,self.paper,False,self.en,self.fmt.get()=='TIFF')
        if result:
            self.paper=result
            self.status.set(sizes_text(result.plan(size),self.en))

    def proof_png(self):
        if self.busy:return
        if self.profile is None or self.points is not None:
            return mb.showinfo('PNG','Load a calibration first.' if self.en else '请先完成校准。',parent=self.r)
        if not self.files:return self.add()
        folder=fd.askdirectory(parent=self.r,title='Save positive proofs' if self.en else '选择蓝晒正像保存目录')
        if not folder:return
        opts=StackOptions(intent=self.intent,dpi=int(self.dpi.get()),tones=self.tone_values())
        profile=self.profile
        def done(files):
            self.switch('proof')
            self.status.set(f'{len(files)} PNG  ·  {folder}')
            mb.showinfo('PNG',self.status.get(),parent=self.r)
        self.run('Exporting PNG…' if self.en else '正在导出蓝晒正像…',
                 lambda:export_proofs(self.files,folder,[profile],opts,lambda msg:self.q.put(('progress',msg))),done)

    def output(self):
        if not self.profile or self.points is not None:return mb.showinfo('Profile required','Finish alignment or load a profile.')
        if not self.files:return self.add()
        src=self.records[self.record_index].name if self.record_index>=0 else 'Current profile'
        if not mb.askokcancel('Check calibration',f'Profile  {src}\nOriginals {len(self.files)} · Review {self.profile.bad.sum()} patches\nCheck alignment and match your chart print settings.\n{self.lamp_text()}.\nIntent {self.intent_name.get()} · Inverted {self.profile.mode_name} negative. {self.recipe_text()}'+('Mirrored.' if self.mirror.get() else 'Unmirrored.')):return
        folder=fd.askdirectory(title='Choose output folder')
        if not folder:return
        intent=self.intent
        tones=self.tone_values()
        args=(folder,self.profile,int(self.dpi.get()),self.mirror.get(),'.pdf' if self.fmt.get()=='PDF' else '.tif')
        paper=self.paper
        if paper.pairing!='single' and args[-1]=='.tif':
            return mb.showinfo('PDF','Select PDF for two-up printing.' if self.en else '双联拼版请切换到 PDF 格式。')
        def work():
            if paper.pairing!='single':
                dest=Path(folder)/(Path(self.files[0]).stem+'-A4-2up.pdf')
                n=1
                while dest.exists():
                    n+=1
                    dest=Path(folder)/(Path(self.files[0]).stem+f'-A4-2up-{n}.pdf')
                paths=pair_pdf(self.files,dest,args[1],args[2],args[3],intent,tones,paper,lambda msg:self.q.put(('progress',msg)))
                return paths,[]
            made=[];errors=[]
            for src in self.files:
                try:made+=export(src,*args,lambda s:self.q.put(('progress','Exporting / '+s)),intent=intent,tones=tones,paper=paper)
                except Exception as e:errors.append(Path(src).name+'   '+str(e))
            return made,errors
        def done(result):
            made,errors=result;msg=f'Exported {len(made)} files to {folder}'
            self.status.set(msg)
            if errors:mb.showwarning('Some files failed',msg+'\n'+'\n'.join(errors[:6]))
            else:mb.showinfo('Export complete',msg+'\n\nPrint at actual size. Disable inversion and auto enhancement.')
        self.run('Starting export…',work,done)
def enable_native_dpi():
    # Declare system DPI awareness before the first Tk window is created.
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()

def start():
    r=tk.Tk()
    r.report_callback_exception=lambda ty,v,t:mb.showerror('Operation incomplete',str(v))
    launcher=Launcher(r,App,True);r.mainloop()
def verify():
    import tempfile
    r=tk.Tk();r.withdraw();app=App(r)
    with tempfile.TemporaryDirectory() as tmp:
        im=app.demo
        from profiles import encode
        p,xy=measure(im,detect(im))
        from_image(p,'first.jpg')
        p2=Profile(p.raw,p.rgb,p.noise,p.gaps)
        from_image(p2,'second.jpg')
        app.register([Record('first.jpg',p,xy,encode(im)),Record('second.jpg',p2,xy,encode(im))])
        set_lamp(p,35,-1,True);app.select_record(1)
        assert app.profile is p2 and app.profile.strength==0
        app.select_record(0);assert app.profile is p and app.profile.strength==35
        assert len(save_records(app.records,tmp))==2
        set_lamp(p,0)
        app.scan=im;app.profile=p;app.xy=xy;app.current=im
        app.update_profile();app.switch('plate')
        orig=app.pic.tobytes()
        app.tones[0].set(18);app.tones[1].set(-24);app.refresh()
        assert app.pic.tobytes()!=orig
        source=Path(tmp)/'tones.png'
        im.save(source)
        path=export(source,tmp,p,150,False,'.tif',lambda _:None,tones=app.tone_values())[0]
        with Image.open(path) as film:
            assert ImageOps.invert(film.getchannel('K')).tobytes()==app.pic.tobytes()
        app.reset_tones();app.refresh()
        assert app.pic.tobytes()==orig
        app.intent_buttons[1].invoke()
        assert app.intent==PERCEPTUAL and app.pic.tobytes()!=orig
        assert app.pic.tobytes()==ImageOps.invert(plate(im,p,False,PERCEPTUAL)).tobytes()
        app.switch('proof');app.intent_buttons[0].invoke()
        app.switch('plate');assert app.pic.tobytes()==orig
        app.intent_buttons[1].invoke();app.switch('proof');editor=app.table();r.update()
        editor.select([30,31,32]);editor.modify('exclude');r.update()
        assert editor.p.kept.sum()==98 and p.kept.all()
        editor.undo();assert editor.p.kept.all()
        editor.select([40]);editor.modify('set',float(p.raw[40]));editor.apply()
        assert app.profile.edited[40]
        app.profile=p;app.update_profile();r.update()
        set_lamp(p,40,-1,True)
        app.switch('light');app.lamp_dialog();r.update()
        assert app.pic.size==im.size
        p.save(Path(tmp)/'light.json')
        assert load_profile(Path(tmp)/'light.json').strength==40
        out=Path(tmp)/'check.pdf'
        with out.open('wb') as f:
            wr=Writer(f);wr.page(plate(im,p,False),(595,420));wr.finish()
        assert first(out,500).width==500
        p.channels=np.tile(np.linspace(.04,.85,21),(4,1));p.set_mix(p.recommend());app.switch('plate');app.mixer();r.update()
        trial(Path(tmp)/'trial.pdf',p.recipe)
        assert first(Path(tmp)/'trial.pdf',500).width==500
        assert len(export(out,tmp,p,150,False,'.tif',lambda _:None,PERCEPTUAL))==1
        from stacking import StackOptions,stack_pdf
        from stack_ui import StackWindow
        sw=StackWindow(tk.Toplevel(r),True,lambda:None)
        ps=[Profile(np.linspace(.04,high,101),p.rgb,p.noise) for high in (.58,.75,.89)]
        sw.records=[Record(str(i),q) for i,q in enumerate(ps)]
        sw.current=im;sw.size=(595,420)
        sw.select(3);assert sw.img is not None
        result=Path(tmp)/'stack.pdf'
        assert stack_pdf([out],result,ps,StackOptions(dpi=150))==3
        assert first(result,500).width==500
        sw.paper=Paper('A4',mode='fit',pairing='pair')
        sw.select(4)
        assert sw.img.size==im.size
        assert stack_pdf([out],result,ps,StackOptions(output=sw.paper,dpi=150))==2
        png=export_proofs([source],tmp,ps,StackOptions(),lambda msg:None,True)[0]
        with Image.open(png) as check:
            assert check.mode=='RGB' and check.size==im.size
    r.destroy()
if __name__=='__main__':
    enable_native_dpi()
    if '--verify' in sys.argv:
        try:verify()
        except Exception:
            Path('verification.txt').write_text(traceback.format_exc(),encoding='utf8');sys.exit(1)
        Path('verification.txt').write_text('PASS: two-up PDF and full-size proof PNG, stack UI and PDF, tones, sample editing, undo, independent records and saves, lamp settings, proof, perceptual and relative intent switching, GUI, detection, calibration, mix, PDF and TIFF',encoding='utf8')
    else:start()
