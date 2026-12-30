# SPDX-License-Identifier: CC-BY-SA-3.0
"""Mode chooser and film stacking workspace, shared by both editions."""
import numpy as np
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk, ImageOps
from core import BASE, RELATIVE, PERCEPTUAL, pages
from profiles import collect
from paper import Paper
from paper_ui import edit_layout,sizes_text
from proofs import export_proofs,stack_proof
from stacking import StackOptions, validate, make_base, mask_tables, stack_pdf, layout, MM

NAVY='#102f4c'
BLUE='#1467af'
TEAL='#007564'
PALE='#ecf2f7'
TEXT='#46637c'
WHITE='#ffffff'


class Style:
    def setup(self,r,en):
        self.r=r
        self.en=en
        self.font='Segoe UI' if en else 'Microsoft YaHei UI'
        self.scale=max(1,min(r.winfo_fpixels('1i')/96,(r.winfo_screenheight()-85)/665,
                             (r.winfo_screenwidth()-36)/1040))
        r.configure(bg=PALE)
        r.iconbitmap(str(BASE/'blue.ico'))
        r.title('Cyanotype Studio 2.1.0 · English (AI-translated)' if en else '蓝晒制版 2.1.0  /  Cyanotype Studio')

    def px(self,n):
        return round(self.scale*n)

    def tr(self,zh,en):
        return en if self.en else zh

    def label(self,f,text,size=10,color=NAVY,bold=False,**kw):
        args={'textvariable':text} if isinstance(text,tk.Variable) else {'text':text}
        return tk.Label(f,**args,font=(self.font,-self.px(size+3),'bold' if bold else 'normal'),
                        fg=color,bg=f['bg'],anchor='w',justify='left',**kw)

    def button(self,f,text,fn,color=None,**kw):
        return tk.Button(f,text=text,command=fn,font=(self.font,-self.px(13),'bold'),
                         bg=color or '#e6f0fa',fg=WHITE if color else NAVY,relief='flat',
                         bd=0,activebackground='#c9e3f6',activeforeground=NAVY,
                         cursor='hand2',padx=self.px(10),pady=self.px(6),**kw)


class Launcher(Style):
    def __init__(self,r,app,en):
        self.setup(r,en)
        self.windows={}
        self.app=app
        t=self.tr
        top=tk.Frame(r,bg=NAVY)
        top.pack(fill='x')
        self.label(top,'CYANOTYPE STUDIO    /    2.1',10,'#9cd9ed',True).pack(anchor='w',padx=28,pady=(22,0))
        self.label(top,t('选择制版模式','Choose a workspace'),21,WHITE,True).pack(anchor='w',padx=28,pady=(4,20))
        cards=tk.Frame(r,bg=PALE)
        cards.pack(padx=18,pady=(18,10))
        names=[t('常规制版','Standard'),t('叠片模式','Film stacking')]
        notes=[t('一张负片 · 纯 K 或四色增密\n校准、修点和灯光补正，导出 PDF 或 TIFF。',
                 'One film · K or CMYK\nCalibrate, edit samples and export PDF or TIFF.'),
               t('两到三张 · 局部提白\n按实晒结果生成主片和补偿片，附套准标记。',
                 'Two or three films · Local masks\nPair a base negative with registered highlight masks.')]
        for i in range(2):
            f=tk.Frame(cards,bg=WHITE)
            f.grid(row=0,column=i,sticky='nsew',padx=7)
            c=tk.Canvas(f,bg=WHITE,width=self.px(280),height=self.px(106),highlightthickness=0)
            c.pack(padx=12,pady=(12,0))
            for j in range(3 if i else 1):
                x,y=self.px(69+j*14 if i else 83),self.px(6+j*10 if i else 16)
                w,h=self.px(115),self.px(70)
                c.create_rectangle(x,y,x+w,y+h,outline=BLUE,fill='#ddf1f8',width=2)
                c.create_polygon(x+7,y+h-7,x+w*.34,y+h*.4,x+w*.55,y+h*.66,x+w*.8,y+h*.3,x+w-7,y+h-7,fill=TEAL if i else BLUE)
                c.create_oval(x+w*.18,y+h*.16,x+w*.18+h*.18,y+h*.34,fill=WHITE,outline=BLUE)
            self.label(f,names[i],15,NAVY,True).pack(anchor='w',padx=18)
            self.label(f,notes[i],10,TEXT,wraplength=self.px(260)).pack(anchor='w',padx=18,pady=(6,14))
            self.button(f,t('进入','Open')+'  →',lambda n=i:self.open(n),TEAL if i else BLUE).pack(side='bottom',fill='x',padx=18,pady=(2,18))
        self.label(r,t('可随时切换模式，当前工作会保留。','Switch modes without losing work.  ·  AI-translated'),9,TEXT).pack(pady=(0,12))
        r.resizable(False,False)
        r.update_idletasks()
        r.geometry(f'+{max(0,(r.winfo_screenwidth()-r.winfo_reqwidth())//2)}+{max(0,(r.winfo_screenheight()-r.winfo_reqheight())//2)}')

    def open(self,index):
        if index not in self.windows:
            w=tk.Toplevel(self.r)
            def back():
                if not obj.busy:
                    w.withdraw()
                    self.r.deiconify()
                    self.r.lift()
            try:
                obj=StackWindow(w,self.en,back) if index else self.app(w,back)
            except Exception:
                w.destroy()
                raise
            w.protocol('WM_DELETE_WINDOW',lambda:None if obj.busy else self.r.destroy())
            self.windows[index]=obj
        self.r.withdraw()
        obj=self.windows[index]
        obj.r.deiconify()
        obj.r.lift()
        return obj


class StackWindow(Style):
    def __init__(self,r,en,back):
        self.setup(r,en)
        t=self.tr
        s=self.px
        width=min(s(1160),r.winfo_screenwidth()-36)
        height=min(s(785),r.winfo_screenheight()-82)
        r.geometry(f'{width}x{height}')
        r.minsize(min(width,s(1000)),min(height,s(650)))
        self.busy=False
        self.records=[None]*3
        self.sources=[]
        self.current=None
        self.size=None
        self.view=0
        self.img=None
        self.preview_job=None
        self.status=tk.StringVar(value=t('先载入同一套 K 靶的两次实晒结果。第三次可选。','Load matching one- and two-film prints. A third is optional.'))
        self.knee=tk.IntVar(value=70)
        self.strength=tk.IntVar(value=100)
        self.mirror=tk.BooleanVar()
        self.sharp=tk.BooleanVar()
        self.perceptual=tk.BooleanVar()
        self.paper=Paper('auto',mode='shrink',en=en)
        self.dpi=tk.StringVar(value='300')
        self.dpi.trace_add('write',lambda *_:self.change_options())
        head=tk.Frame(r,bg=NAVY)
        head.pack(fill='x')
        self.button(head,t('‹  切换模式','‹  Modes'),back,'#294e6b').pack(side='left',padx=14,pady=12)
        self.label(head,t('叠片模式','Film stacking'),15,WHITE,True).pack(side='left')
        self.label(head,'  /  2.1   K',10,'#aed8e6').pack(side='left')
        self.button(head,t('校准与套准说明','Calibration & alignment'),self.help,'#294e6b').pack(side='right',padx=14)
        self.label(r,self.status,9,TEXT).pack(side='bottom',fill='x',padx=16,pady=(0,8))
        body=tk.Frame(r,bg=PALE)
        body.pack(expand=True,fill='both',padx=12,pady=10)
        panel=tk.Frame(body,bg=WHITE,width=s(402))
        panel.pack(side='right',fill='y',padx=(10,0))
        panel.pack_propagate(False)
        side=tk.Frame(panel,bg=WHITE)
        side.pack(fill='both',expand=True,padx=s(14),pady=10)
        self.button(side,t('导出叠片 PDF','Export stacked PDF'),self.export,TEAL).pack(side='bottom',fill='x',pady=(6,0),ipady=3)
        self.label(side,t('01   K 单黑实晒校准','01   K print calibration'),11,NAVY,True).pack(fill='x')
        self.labels=[]
        names=[t('不叠 · 1 张','1 film'),t('叠一张 · 2 张','2 films'),t('叠两张 · 3 张','3 films')]
        for i,name in enumerate(names):
            row=tk.Frame(side,bg=WHITE)
            row.pack(fill='x',pady=3)
            self.button(row,name,lambda j=i:self.load(j),BLUE if i<2 else None,width=12).pack(side='left')
            self.button(row,'×',lambda j=i:self.remove(j)).pack(side='right')
            v=tk.StringVar(value=t('必填','Required') if i<2 else t('可选','Optional'))
            self.labels.append(v)
            link=self.label(row,v,9,TEXT,cursor='hand2')
            link.pack(side='left',fill='x',expand=True,padx=6)
            link.bind('<Button-1>',lambda event,j=i:self.see_chart(j))
        self.label(side,t('点击文件名复核采样点 · Y100 越高，纸白越亮','Click a name to inspect · Y100 is paper brightness'),9,TEXT).pack(fill='x')
        self.label(side,t('02   原稿与局部补偿','02   Originals and masks'),11,NAVY,True).pack(fill='x',pady=(10,4))
        self.file_button=self.button(side,t('选择正像原稿…','Choose positive originals…'),self.add,BLUE)
        self.file_button.pack(fill='x')
        for label,var,lo,hi in [(t('起始 K','Start K'),self.knee,0,95),(t('补偿强度','Strength'),self.strength,0,100)]:
            row=tk.Frame(side,bg=WHITE)
            row.pack(fill='x',pady=3)
            self.label(row,label,10,width=10).pack(side='left')
            self.label(row,'%',9,TEXT).pack(side='right')
            self.label(row,var,10,BLUE,True,width=4).pack(side='right')
            tk.Scale(row,variable=var,from_=lo,to=hi,orient='horizontal',showvalue=False,highlightthickness=0,
                     bg=WHITE,troughcolor=PALE,bd=0,sliderlength=16,command=self.schedule).pack(side='left',expand=True,fill='x')
        flags=tk.Frame(side,bg=WHITE)
        flags.pack(fill='x',pady=3)
        for j,(label,v) in enumerate([(t('轻微锐化','Light sharpening'),self.sharp),(t('水平镜像','Mirror'),self.mirror),
                                      (t('可感知意图','Perceptual'),self.perceptual)]):
            tk.Checkbutton(flags,text=label,variable=v,bg=WHITE,activebackground=WHITE,fg=NAVY,
                           font=(self.font,-s(13)),command=self.change_options).grid(row=j//2,column=j%2,sticky='w',padx=(0,10),pady=2)
        row=tk.Frame(side,bg=WHITE)
        row.pack(fill='x',pady=(4,0))
        self.label(row,t('PDF 分辨率','PDF resolution'),9).pack(side='left')
        ttk.Combobox(row,state='readonly',values=['150','300','450','600'],textvariable=self.dpi,width=6).pack(side='left',padx=6)
        self.label(row,'dpi',9,TEXT).pack(side='left')
        tools=tk.Frame(side,bg=WHITE)
        tools.pack(fill='x',pady=(6,0))
        self.button(tools,t('尺寸与打印机','Size & printer'),self.page_setup).pack(side='left',expand=True,fill='x',padx=(0,4))
        self.button(tools,t('导出蓝晒 PNG','Proof PNG'),self.proof_png).pack(side='left',expand=True,fill='x')
        self.dim=tk.StringVar()
        self.label(side,self.dim,9,TEAL,True,wraplength=s(365)).pack(fill='x',pady=(7,0))
        self.info=tk.StringVar()
        self.label(side,self.info,9,TEXT,wraplength=s(366)).pack(fill='x',pady=(4,0))
        preview=tk.Frame(body,bg=WHITE)
        preview.pack(expand=True,fill='both')
        nav=tk.Frame(preview,bg=WHITE)
        nav.pack(fill='x',padx=10,pady=10)
        self.tabs=[]
        for i,title in enumerate([t('原稿','Original'),t('主片','Base'),t('补偿片 1','Mask 1'),t('补偿片 2','Mask 2'),t('蓝晒估样','Proof')]):
            b=self.button(nav,title,lambda j=i:self.select(j))
            b.pack(side='left',padx=2)
            self.tabs.append(b)
        self.caption=tk.StringVar()
        self.label(preview,self.caption,9,TEXT).pack(side='bottom',fill='x',padx=14,pady=10)
        self.canvas=tk.Canvas(preview,bg='#eff4f8',highlightthickness=0)
        self.canvas.pack(fill='both',expand=True,padx=12)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.refresh()

    def help(self):
        mb.showinfo(self.tr('叠片模式','Film stacking'),self.tr(
            '使用 targets/Stack-K101-A4.pdf 的前两页或全部三页。\n\n'
            '1. 用同一设置打印两张或三张完全相同的 101 档 K 靶。分别用单片、双片、三片对齐实晒。每次保持灯距、曝光、纸张和冲洗一致。\n\n'
            '2. 锁定扫描亮度或手机曝光与白平衡。依次导入实晒图片或常规模式保存的纯 K 校准。核对 K100、K0 和纸白读数。\n\n'
            '3. 主片为正常负片。补偿片仅在主片 K 超过起点时加墨，白色区域不喷墨。补偿量由实测关系插值估算，先做小样。\n\n'
            '4. 「尺寸与打印机」可读取纸张和边距。A4 双联先印主片和补偿片 1，再沿虚线裁切。随图像尺寸选项保留至少 15 mm 套准区。单面按 100% 打印，关闭驱动反相、缩放和自动增强。\n\n'
            '5. 让主片靠近纸面，所有三角同向。透光对准左上和右下十字，再核对另两角圆环同心。固定一边，遮住图外标记再曝光。',
            'Use the first two pages or all three pages of targets/Stack-K101-A4.pdf.\n\n'
            'Print identical 101-step K charts. Expose one, two and optionally three registered copies separately. Use the same exposure, paper, processing and locked camera or scanner settings.\n\n'
            'Load the print images or saved K profiles. Check K100, K0 and the white readings. Only the base receives the full negative. Masks add ink above Start K. White stays ink-free. Estimated unequal ink levels need a test print.\n\n'
            'Size & printer reads paper and margins. A4 two-up pairs the base and first mask. Cut along the dashed line. Match image adds at least 15 mm per edge. Print single-sided at 100% with no inversion or enhancement.\n\n'
            'Place the base closest to paper. Match triangles and diagonal crosses, check concentric rings on the other corners and tape one edge. Mask the marks during exposure.'),parent=self.r)

    def run(self,fn,done):
        if self.busy:return
        self.busy=True
        self.r.configure(cursor='watch')
        locked=[]
        def lock(parent):
            for child in parent.winfo_children():
                if isinstance(child,(tk.Scale,tk.Checkbutton,ttk.Combobox)):
                    locked.append((child,str(child.cget('state'))))
                    child.configure(state='disabled')
                elif isinstance(child,tk.Frame):lock(child)
        lock(self.r)
        self.status.set(self.tr('正在处理…','Working…'))
        q=queue.Queue()
        def worker():
            try:q.put(('done',fn(lambda msg:q.put(('progress',msg)))))
            except Exception as exc:q.put(('error',str(exc)))
        def poll():
            while True:
                try:kind,value=q.get_nowait()
                except queue.Empty:
                    self.r.after(70,poll)
                    return
                if kind=='progress':
                    self.status.set(value)
                    continue
                self.busy=False
                self.r.configure(cursor='')
                for ctrl,state in locked:ctrl.configure(state=state)
                if kind=='error':
                    if self.sources:
                        self.perceptual.set(self.current_intent==PERCEPTUAL)
                        if self.opts().dpi!=self.current_dpi:
                            self.busy=True
                            self.dpi.set(str(self.current_dpi))
                            self.busy=False
                    self.status.set(value)
                    mb.showerror(self.tr('请检查输入','Check input'),value,parent=self.r)
                else:
                    self.status.set(self.tr('处理完成','Ready'))
                    done(value)
                    if self.sources and (self.current_intent!=self.opts().intent or self.current_dpi!=self.opts().dpi):
                        self.change_options()
                return
        threading.Thread(target=worker,daemon=True).start()
        self.r.after(70,poll)

    def load(self,i):
        if self.busy:return
        src=fd.askopenfilename(parent=self.r,title=self.tr('选择实晒色阶或纯 K 校准','Select a printed chart or K profile'),
                               filetypes=[('K 101','*.json *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.pdf')])
        if not src:return
        def read(report):
            entries,errors,_=collect([src],report=report)
            if errors:raise ValueError(errors[0])
            rec=entries[0]
            p=rec.profile
            if p.coarse or p.verified or p.recipe is not None:
                raise ValueError(self.tr('仅接受 101 档纯 K 色靶。','Use a 101-step K-only wedge.'))
            return rec
        def done(rec):
            self.records[i]=rec
            self.see_chart(i)
        self.run(read,done)

    def see_chart(self,i):
        if self.busy or not self.records[i]:return
        self.view=-i-1
        self.refresh()

    def remove(self,i):
        if self.busy:return
        self.records[i]=None
        self.select(0)

    def profiles(self):
        return [r.profile if r else None for r in self.records[:3 if self.records[2] else 2]]

    def opts(self):
        return StackOptions(self.knee.get(),self.strength.get(),self.sharp.get(),self.mirror.get(),
                            PERCEPTUAL if self.perceptual.get() else RELATIVE,int(self.dpi.get()),
                            output=self.paper)

    def add(self):
        if self.busy:return
        paths=fd.askopenfilenames(parent=self.r,title=self.tr('选择原稿','Choose originals'),
                                  filetypes=[('PDF / Images','*.pdf *.png *.jpg *.jpeg *.tif *.tiff *.webp *.bmp')])
        if paths:self.read_source(paths)

    def read_source(self,paths):
        opts=self.opts()
        def read(report):
            g=pages(paths[0],opts.dpi,preview=1250,intent=opts.intent)
            try:return next(g)
            finally:g.close()
        def done(data):
            self.current,self.size=data
            self.current_intent=opts.intent
            self.current_dpi=opts.dpi
            self.sources=paths
            self.file_button.config(text=f'{len(paths)}   /   '+Path(paths[0]).name[:30])
            self.select(1 if self.records[0] else 0)
        self.run(read,done)

    def change_options(self):
        if self.busy:return
        if self.sources and (self.current_intent!=self.opts().intent or self.current_dpi!=self.opts().dpi) and not self.busy:
            self.read_source(self.sources)
        else:self.refresh()

    def schedule(self,*args):
        if self.preview_job:self.r.after_cancel(self.preview_job)
        self.preview_job=self.r.after(100,self.refresh)

    def select(self,i):
        self.view=i
        self.refresh()

    def refresh(self):
        t=self.tr
        if self.preview_job:
            self.r.after_cancel(self.preview_job)
            self.preview_job=None
        profiles=self.profiles()
        for i,rec in enumerate(self.records):
            self.labels[i].set((rec.name[:17]+f'   ·   {rec.profile.white:.3f}') if rec else
                               (t('必填','Required') if i<2 else t('可选','Optional')))
        try:
            validate(profiles,self.en)
            valid=True
            self.info.set(t('实测 K100 亮度   ','Measured K100 Y   ')+' → '.join(f'{p.white:.3f}' for p in profiles))
        except ValueError as e:
            valid=False
            self.info.set(str(e))
        for j,b in enumerate(self.tabs):
            b.config(bg=BLUE if j==self.view else '#e6f0fa',fg=WHITE if j==self.view else NAVY,
                     state='normal' if j==0 or (j==1 and profiles[0]) or (valid and (j==4 or j<=len(profiles))) else 'disabled')
        opts=self.opts()
        if self.size:
            try:self.dim.set(sizes_text(self.paper.plan(self.size,True),self.en))
            except ValueError as exc:self.dim.set(str(exc))
        else:self.dim.set(t('默认 A4，支持两张 A5 拼版。','A4 default · two-up available'))
        self.img=None
        if self.view<0:
            rec=self.records[-self.view-1]
            self.img=rec.scan()
            if self.img and rec.xy is not None:
                draw=ImageDraw.Draw(self.img)
                d=max(3,self.img.width/260)
                for x,y in rec.xy:
                    draw.ellipse((x-d,y-d,x+d,y+d),outline='#00e4ae',width=max(1,round(d/3)))
            else:
                self.img=Image.fromarray(np.repeat(rec.profile.rgb[::-1].astype('uint8')[None,:,:],16,axis=0)).resize((1010,160))
            self.caption.set(f'{rec.name[:28]}   ·   Y0 {rec.profile.black:.3f}   /   Y100 {rec.profile.white:.3f}   ·   '+t('待复核 ','Review ')+str(rec.profile.bad.sum()))
        elif self.current is None:
            self.caption.set(t('先校准，再选择需要制版的正像原稿。','Calibrate, then choose your positive originals.'))
        elif self.view==0:
            self.img=self.current
            self.caption.set(t('第一份原稿 · 第 1 页','First original · Page 1'))
        elif self.view==4 and valid:
            self.img=stack_proof(self.current,profiles,opts,self.en)
            self.caption.set(t('按实测曲线估算的蓝晒正像，不含纸边与套准标记。','Estimated positive without paper borders or registration marks.'))
        elif profiles[0] and (self.view==1 or (valid and self.view<=len(profiles))):
            film=make_base(self.current,profiles[0],opts)
            if self.view>1:film=film.point(mask_tables(profiles,opts,self.en)[self.view-2])
            area=100*(1-film.histogram()[0]/(film.width*film.height))
            self.img=ImageOps.invert(film)
            self.caption.set(t('预览喷墨面积','Inked area')+f' {area:.1f}%   ·   '+t('白色不喷墨。套准标记仅在 PDF 显示。','White stays clear. Marks appear in the PDF.'))
        else:self.caption.set(self.info.get())
        self.draw()

    def draw(self):
        c=self.canvas
        c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        if min(w,h)<20:return
        if self.img is None:
            for i in range(3):
                x,y=w/2-81+i*14,h/2-95+i*14
                c.create_rectangle(x,y,x+132,y+76,fill='#e0edf6',outline=BLUE,width=2)
                c.create_line(x+8,y+12,x+16,y+12,fill=BLUE)
                c.create_line(x+12,y+8,x+12,y+16,fill=BLUE)
            c.create_text(w/2,h/2+48,text=self.tr('一张主片，最多两张局部补偿片','One base, up to two local masks'),font=(self.font,-self.px(17),'bold'),fill=NAVY)
            c.create_text(w/2,h/2+85,text=self.tr('用同一张 K 靶分别进行单片、双片、三片实晒。','Expose identical K charts in stacks of 1, 2 or 3.'),font=(self.font,-self.px(13)),fill=TEXT)
            return
        ratio=min((w-16)/self.img.width,(h-16)/self.img.height)
        self.photo=ImageTk.PhotoImage(self.img.resize((max(1,round(self.img.width*ratio)),max(1,round(self.img.height*ratio))),Image.Resampling.LANCZOS))
        c.create_image(w/2,h/2,image=self.photo)

    def page_setup(self):
        if self.busy:return
        if not self.size:return self.add()
        result=edit_layout(self.r,self.size,self.paper,True,self.en)
        if result:
            self.paper=result
            self.refresh()

    def proof_png(self):
        if self.busy:return
        ps=self.profiles()
        try:validate(ps,self.en)
        except ValueError as exc:
            return mb.showwarning('PNG',str(exc),parent=self.r)
        if not self.sources:return self.add()
        folder=fd.askdirectory(parent=self.r,title=self.tr('选择蓝晒正像保存目录','Save positive proofs'))
        if not folder:return
        opts=self.opts()
        def done(files):
            self.select(4)
            self.status.set(f'{len(files)} PNG  ·  {folder}')
            mb.showinfo('PNG',self.status.get(),parent=self.r)
        self.run(lambda report:export_proofs(self.sources,folder,ps,opts,report,True,self.en),done)

    def export(self):
        if self.busy:return
        ps=self.profiles()
        try:validate(ps,self.en)
        except ValueError as e:
            mb.showwarning(self.tr('核对校准','Check profiles'),str(e),parent=self.r)
            return
        if not self.sources:return self.add()
        dest=fd.asksaveasfilename(parent=self.r,defaultextension='.pdf',filetypes=[('PDF','*.pdf')],
                                  initialfile=Path(self.sources[0]).stem+f'-Stack-{len(ps)}.pdf')
        if not dest:return
        opts=self.opts()
        def done(n):
            self.status.set(f'{n} '+self.tr('页 · ','pages · ')+dest)
            mb.showinfo(self.tr('叠片 PDF 已生成','Stack PDF saved'),self.status.get()+'\n\n'+self.tr(
                '按页码分组。主片贴纸，三角同向，四角十字重合。请单面按 100% 打印，勿再次反相。','Group by page. Match triangles and crosses. Print single-sided at 100% with no extra inversion.'),parent=self.r)
        self.run(lambda report:stack_pdf(self.sources,dest,ps,opts,report,self.en),done)
