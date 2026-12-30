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
from lamp_ui import choose_lamp
from core import adjust_tones
from paper import Paper
from paper_ui import edit_layout,sizes_text
from proofs import export_proofs,stack_proof
from stacking import StackOptions, validate, make_base, mask_tables, stack_pdf, combined_curve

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
        r.title('Cyanotype Studio 2.2.0-beta.1 · English (AI-translated)' if en else '蓝晒制版 2.2.0-beta.1  /  Cyanotype Studio')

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
                         cursor='hand2',padx=self.px(10),pady=self.px(kw.pop('pady_override',6)),**kw)


class Launcher(Style):
    def __init__(self,r,app,en):
        self.setup(r,en)
        self.windows={}
        self.app=app
        t=self.tr
        top=tk.Frame(r,bg=NAVY)
        top.pack(fill='x')
        self.label(top,'CYANOTYPE STUDIO    /    2.2.0-beta.1',10,'#9cd9ed',True).pack(anchor='w',padx=28,pady=(22,0))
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
        self.single=tk.BooleanVar(value=False)
        self.limit=tk.IntVar(value=200)
        self.curve=None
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
        self.label(head,'  /  2.2.0-beta.1   K  ·  '+t('实验性功能','Experimental'),10,'#aed8e6').pack(side='left')
        self.button(head,t('校准与套准说明','Calibration & alignment'),self.help,'#294e6b').pack(side='right',padx=14)
        self.lamp_button=self.button(head,t('晒相灯补正','Lamp correction'),self.lamp_dialog,'#294e6b')
        self.lamp_button.pack(side='right')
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
        mode=tk.Frame(side,bg=WHITE)
        mode.pack(fill='x',pady=(6,3))
        self.label(mode,t('02   原稿与补偿','02   Originals'),11,NAVY,True).pack(side='left')
        self.single_button=tk.Checkbutton(mode,text=t('单曲线 · 实验性','Single curve (experimental)'),variable=self.single,
                                         bg=WHITE,activebackground=WHITE,fg=TEAL,font=(self.font,-s(13),'bold'),
                                         command=self.change_options)
        self.single_button.pack(side='right')
        self.file_button=self.button(side,t('选择正像原稿…','Choose positive originals…'),self.add,BLUE)
        self.file_button.pack(fill='x')
        controls=tk.Frame(side,bg=WHITE)
        controls.pack(fill='x')
        knee_box=tk.Frame(controls,bg=WHITE)
        knee_box.pack(fill='x')
        self.local_box=tk.Frame(controls,bg=WHITE)
        self.ext_box=tk.Frame(controls,bg=WHITE)
        for label,var,lo,hi in [(t('起始 K','Start K'),self.knee,0,95),(t('补偿强度','Strength'),self.strength,0,100),
                                (t('叠满等效 K','Full stack K'),self.limit,100,200)]:
            row=tk.Frame(knee_box if var is self.knee else self.ext_box if var is self.limit else self.local_box,bg=WHITE)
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
        for i,title in enumerate([t('原稿','Original'),t('主片','Base'),t('补偿片 1','Mask 1'),t('补偿片 2','Mask 2'),t('蓝晒估样','Proof'),t('灯下估样','Lamp proof')]):
            b=self.button(nav,title,lambda j=i:self.select(j))
            b.pack(side='left',padx=2)
            self.tabs.append(b)
        self.caption=tk.StringVar()
        self.label(preview,self.caption,9,TEXT).pack(side='bottom',fill='x',padx=14,pady=10)
        self.tone_controls(preview)
        self.canvas=tk.Canvas(preview,bg='#eff4f8',highlightthickness=0)
        self.canvas.pack(fill='both',expand=True,padx=12)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.refresh()

    def row(self,parent,items):
        line=tk.Frame(parent,bg=WHITE)
        line.pack(fill='x')
        for i,(label,cmd,kind) in enumerate(items):
            line.columnconfigure(i,weight=1,uniform='lamp')
            self.button(line,label,cmd,BLUE if kind=='blue' else None).grid(row=0,column=i,sticky='ew',padx=2)

    def lamp_dialog(self):
        if self.busy:return
        p=self.profiles()[0]
        def done():
            if self.current is not None:
                self.view=5 if all(self.profiles()) and self.tabs[5].cget('state')=='normal' else 1
            self.refresh()
            self.status.set(self.tr('已按单片校准更新整组叠片灯补。','Updated the shared lamp field for this stack.'))
        return choose_lamp(self,p,done)

    def tone_controls(self,parent):
        self.tones=[tk.IntVar(value=0),tk.IntVar(value=0)]
        self.tone_scales=[]
        box=tk.Frame(parent,bg=WHITE)
        box.pack(side='bottom',fill='x',padx=12,pady=(2,5))
        box.columnconfigure(2,weight=1)
        box.columnconfigure(4,minsize=self.px(45))
        for i,name in enumerate([self.tr('亮度','Brightness'),self.tr('对比度','Contrast')]):
            var=self.tones[i]
            self.label(box,name,10,NAVY,True).grid(row=i,column=0,sticky='w',padx=(0,8))
            for col,step,text in [(1,-1,'−'),(3,1,'+')]:
                self.button(box,text,lambda v=var,d=step:self.step_tone(v,d),pady_override=1).grid(row=i,column=col,pady=1)
            slider=tk.Scale(box,variable=var,from_=-100,to=100,orient='horizontal',showvalue=False,
                            highlightthickness=0,bg=WHITE,troughcolor=PALE,bd=0,sliderlength=16,command=self.tone_change)
            slider.grid(row=i,column=2,sticky='ew',padx=7)
            self.tone_scales.append(slider)
            self.label(box,var,10,BLUE,True).grid(row=i,column=4)
        self.button(box,self.tr('归零','Reset'),self.reset_tones).grid(row=0,column=5,rowspan=2)
        graph=tk.Frame(parent,bg=WHITE)
        graph.pack(side='bottom',fill='x',padx=12)
        head=tk.Frame(graph,bg=WHITE)
        head.pack(fill='x')
        self.curve_label=tk.StringVar()
        self.label(head,self.curve_label,9,NAVY,True).pack(side='left')
        self.colors=['#1765ae','#007868','#b94c23']
        self.legend=tk.Frame(head,bg=WHITE)
        for i in reversed(range(3)):
            self.label(self.legend,self.tr(f'● {i+1} 张',f'● {i+1}'),9,self.colors[i],True).pack(side='right',padx=5)
        self.plot=tk.Canvas(graph,bg='#f1f6fa',height=self.px(98),highlightthickness=0,cursor='crosshair')
        self.plot.pack(fill='x',pady=3)
        self.plot.bind('<Configure>',lambda e:self.graph())
        self.plot.bind('<Motion>',lambda e:self.graph(e.x))
        self.plot.bind('<Leave>',lambda e:self.graph())

    def step_tone(self,var,step):
        if self.busy:return
        var.set(max(-100,min(100,var.get()+step)))
        self.tone_change()

    def reset_tones(self):
        if self.busy:return
        for v in self.tones:v.set(0)
        self.tone_change()

    def tone_change(self,*args):
        if self.current is not None and self.view<0:
            self.view=4 if self.tabs[4].cget('state')=='normal' else 0
        self.schedule()

    def graph(self,mouse=None):
        c=self.plot
        c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        if w<100 or h<40:return
        s=self.px
        left,right,top,bot=s(38),w-s(23),s(10),h-s(20)
        self.curve_label.set(self.tr('相对密度 D / 透明片 K · 共用最亮白点','Density D / Film K · shared white'))
        data=[(j,p) for j,p in enumerate(self.profiles()) if p is not None]
        font=(self.font,-s(11))
        curve=self.curve
        if self.single.get():
            if curve is None:
                self.curve_label.set(self.tr('单曲线','Single curve'))
                c.create_text(w/2,h/2,text=self.tr('请先核对单片、双片校准','Check one- and two-film profiles'),font=font,fill=TEXT)
                return
            title=self.tr('单曲线 · 相对密度 D / 等效 K','Single curve · Density D / equivalent K')
            self.curve_label.set(f'{title}   0–{int(curve.axis[-1])}%')
        if not data:
            c.create_text(w/2,h/2,text=self.tr('导入校准后显示各层实测点和拟合曲线','Load profiles to compare samples and fitted curves'),font=font,fill=TEXT)
            return
        white=curve.profile.white if curve else max(p.white for j,p in data)
        def density(y):
            return np.log10(white/np.maximum(y,1e-6))
        mx=max(.1,float(density(curve.profile.black)) if curve else max(float(density(p.black)) for j,p in data))
        xmax=curve.axis[-1] if curve else 100
        def x(k):return left+(right-left)*k/xmax
        def y(d):return bot-(bot-top)*max(0,min(mx,d))/mx
        for v in (0,mx/2,mx):
            c.create_line(left,y(v),right,y(v),fill='#cddde9')
            c.create_text(left-4,y(v),text=f'{v:.2f}',anchor='e',fill=TEXT,font=font)
        ticks=[k for k in range(0,200,25) if k<=xmax-15]+[int(xmax)]
        for k in ticks:
            c.create_text(x(k),bot+s(10),text=f'{k}%',fill=TEXT,font=font)
        if curve:
            if xmax>100:
                c.create_rectangle(x(100),top,right,bot,fill='#dcefe9',outline='',tags='extension')
                c.tag_lower('extension')
                c.create_line(x(100),top,x(100),bot,fill='#88a9be',dash=(3,3))
            ds=density(curve.light)
            c.create_line(*[(x(k),y(d)) for k,d in zip(curve.axis,ds)],fill=TEAL,width=2,tags='fit')
            for i in (0,len(ds)-1):
                xx,yy=x(curve.axis[i]),y(ds[i])
                c.create_oval(xx-3,yy-3,xx+3,yy+3,fill=TEAL,outline=WHITE)
            if mouse is not None:
                i=np.argmin(abs(curve.axis-xmax*(mouse-left)/(right-left)))
                xx=x(curve.axis[i])
                c.create_line(xx,top,xx,bot,fill=NAVY,dash=(2,2))
                inks=' + '.join(f'{v*100/255:.0f}%' for v in curve.inks[:,i].astype(float))
                self.curve_label.set(self.tr('等效 K','Eq. K')+f' {curve.axis[i]:.1f}%    /    D {ds[i]:.3f}    /    {inks}')
            return
        for j,p in data:
            col=self.colors[j]
            for k,d in enumerate(density(p.norm)):
                if p.kept[k]:
                    c.create_oval(x(k)-1.2,y(d)-1.2,x(k)+1.2,y(d)+1.2,fill=col,outline='')
            c.create_line(*[(x(k),y(d)) for k,d in enumerate(density(p.fit))],fill=col,width=2,tags='fit')
        if mouse is not None:
            k=max(0,min(100,round(100*(mouse-left)/(right-left))))
            c.create_line(x(k),top,x(k),bot,fill=NAVY,dash=(2,2))
            self.curve_label.set(f'K{k}   /   D    '+'    '.join(f'{j+1} → {density(p.fit[k]):.3f}' for j,p in data))

    def help(self):
        mb.showinfo(self.tr('叠片模式','Film stacking'),self.tr(
            '使用 targets/Stack-K101-A4.pdf 的前两页或全部三页。\n\n'
            '实验性功能「单曲线」默认关闭。启用后按起始 K 开始叠加，按叠满等效 K 拟合一条曲线。设为 150% 时，所有片均为 K100 的实测白点位于 150%。此值不限制各片墨量。中间值为估算，建议先试晒。\n\n'
            '常规叠片曲线用各层最亮的 K100 作共同白点。移动鼠标查看各层密度。亮度和对比度作用于本批原稿。晒相灯补正只按单片灯场计算一次。选择「灯下估样」后导出 PNG 可保留灯光残差估算。\n\n'
            '1. 用同一设置打印两张或三张完全相同的 101 档 K 靶。分别用单片、双片、三片对齐实晒。每次保持灯距、曝光、纸张和冲洗一致。\n\n'
            '2. 锁定扫描亮度或手机曝光与白平衡。依次导入实晒图片或常规模式保存的纯 K 校准。核对 K100、K0 和纸白读数。\n\n'
            '3. 默认模式下，主片为正常负片。补偿片仅在主片 K 超过起点时加墨，白色区域不喷墨。补偿量由实测关系插值估算，先做小样。\n\n'
            '4. 「尺寸与打印机」可读取纸张和边距。A4 双联先印主片和补偿片 1，再沿虚线裁切。随图像尺寸选项保留至少 15 mm 套准区。单面按 100% 打印，关闭驱动反相、缩放和自动增强。\n\n'
            '5. 让主片靠近纸面，所有三角同向。透光对准左上和右下十字，再核对另两角圆环同心。固定一边，遮住图外标记再曝光。',
            'Use the first two pages or all three pages of targets/Stack-K101-A4.pdf.\n\n'
            'Single curve is experimental and off by default. It adds masks from Start K. Full stack K sets the equivalent endpoint. At 150%, all films at K100 still reach the full measured white. Test intermediate tones on paper.\n\n'
            'Default curves share the brightest measured K100. Hover to compare densities. Tone controls apply to the batch. Lamp correction uses the single-film field once. Select Lamp proof before exporting PNG to include estimated residuals.\n\n'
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
                            tones=tuple(v.get() for v in self.tones),output=self.paper,
                            max_density=self.limit.get() if self.single.get() else None)

    def add(self):
        if self.busy:return
        paths=fd.askopenfilenames(parent=self.r,title=self.tr('选择原稿','Choose originals'),
                                  filetypes=[('PDF / Images','*.pdf *.png *.jpg *.jpeg *.tif *.tiff *.webp *.bmp')])
        if paths:self.read_source(paths,reset=True)

    def read_source(self,paths,reset=False):
        opts=self.opts()
        def read(report):
            g=pages(paths[0],opts.dpi,preview=1250,intent=opts.intent)
            try:return next(g)
            finally:g.close()
        def done(data):
            if reset:
                for var in self.tones:var.set(0)
            self.current,self.size=data
            self.current_intent=opts.intent
            self.current_dpi=opts.dpi
            self.sources=paths
            self.file_button.config(text=f'{len(paths)}   /   '+Path(paths[0]).name[:30])
            self.select((1 if self.records[0] else 0) if reset else self.view)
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
        opts=self.opts()
        self.curve=None
        total=len(profiles)
        if self.single.get():
            self.local_box.pack_forget()
            self.ext_box.pack(fill='x')
            self.legend.pack_forget()
        else:
            self.ext_box.pack_forget()
            self.local_box.pack(fill='x')
            self.legend.pack(side='right')
        for i,rec in enumerate(self.records):
            self.labels[i].set((rec.name[:17]+f'   ·   {rec.profile.white:.3f}') if rec else
                               (t('必填','Required') if i<2 else t('可选','Optional')))
        try:
            if self.single.get():
                self.curve=combined_curve(profiles,opts.max_density,self.en,opts.knee)
            else:validate(profiles,self.en)
            valid=True
            if self.curve:
                self.info.set(t(f'{total} 张均为 K100 → 等效 {opts.max_density}%',f'{total} × K100 → {opts.max_density}% equivalent')+f'   ·   Y {profiles[-1].white:.3f}')
            else:self.info.set(t('实测 K100 亮度   ','Measured K100 Y   ')+' → '.join(f'{p.white:.3f}' for p in profiles))
        except ValueError as e:
            valid=False
            self.info.set(str(e))
        level=profiles[0].strength if profiles[0] else 0
        self.lamp_button.configure(text=t('晒相灯补正','Lamp correction')+f'  {level}%')
        self.graph()
        for j,b in enumerate(self.tabs):
            b.config(bg=BLUE if j==self.view else '#e6f0fa',fg=WHITE if j==self.view else NAVY,
                     state='normal' if j==0 or (j==1 and profiles[0] and not self.single.get()) or (valid and (j>=4 or j<=total)) else 'disabled')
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
            self.img=adjust_tones(self.current,*opts.tones)
            self.caption.set(t('第一份原稿 · 第 1 页','First original · Page 1'))
        elif self.view in (4,5) and valid:
            self.img=stack_proof(self.current,profiles,opts,self.en,simulate=self.view==5)
            self.caption.set(t('按实测曲线估算的蓝晒正像，不含纸边与套准标记。','Estimated positive without paper borders or registration marks.'))
            if self.view==5:
                p=profiles[0]
                self.caption.set(t('实测灯场与补正后残差','Lamp field and residual exposure')+f'  ·  {level}%' if p.radial or (p.valid and p.correct) else t('缺少灯场数据，显示均匀光估样','No lamp data. Showing uniform light.'))
        elif profiles[0] and ((self.view==1 and not self.single.get()) or (valid and self.view<=total)):
            if self.curve:
                index=make_base(self.current,self.curve.profile,opts)
                film=self.curve.separate(index,self.view-1)
            else:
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
            self.select(5 if simulate else 4)
            self.status.set(f'{len(files)} PNG  ·  {folder}')
            mb.showinfo('PNG',self.status.get(),parent=self.r)
        simulate=self.view==5
        self.run(lambda report:export_proofs(self.sources,folder,ps,opts,report,True,self.en,simulate),done)

    def export(self):
        if self.busy:return
        ps=self.profiles()
        try:validate(ps,self.en)
        except ValueError as e:
            mb.showwarning(self.tr('核对校准','Check profiles'),str(e),parent=self.r)
            return
        if not self.sources:return self.add()
        opts=self.opts()
        suffix=f'-EQ{opts.max_density}' if opts.max_density is not None else ''
        dest=fd.asksaveasfilename(parent=self.r,defaultextension='.pdf',filetypes=[('PDF','*.pdf')],
                                  initialfile=Path(self.sources[0]).stem+f'-Stack-{len(ps)}{suffix}.pdf')
        if not dest:return
        def done(n):
            self.status.set(f'{n} '+self.tr('页 · ','pages · ')+dest)
            mb.showinfo(self.tr('叠片 PDF 已生成','Stack PDF saved'),self.status.get()+'\n\n'+self.tr(
                '按页码分组。主片贴纸，三角同向，四角十字重合。请单面按 100% 打印，勿再次反相。','Group by page. Match triangles and crosses. Print single-sided at 100% with no extra inversion.'),parent=self.r)
        self.run(lambda report:stack_pdf(self.sources,dest,ps,opts,report,self.en),done)
