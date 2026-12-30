# SPDX-License-Identifier: CC-BY-SA-3.0
"""Physical layout editor. Printer settings are private to this export session."""
import tkinter as tk
from tkinter import ttk,messagebox as mb
from paper import Paper,SIZES,MM
from win_paper import installed,read_device


def sizes_text(plan,en):
    pw,ph=plan.sheet
    iw,ih=plan.image
    return (('Sheet ' if en else '纸张 ')+f'{pw:g} × {ph:g} mm  ·  '+
            ('Image ' if en else '成像 ')+f'{iw:.1f} × {ih:.1f} mm')


def edit_layout(parent,size,old,stack=False,en=False,tiff=False):
    def t(zh,eng):return eng if en else zh
    win=tk.Toplevel(parent)
    win.title(t('导出尺寸与打印机','Export size and printer'))
    win.transient(parent)
    win.configure(bg='white')
    win.resizable(False,False)
    scale=min(1.8,max(1,min(win.winfo_screenheight()/760,win.winfo_screenwidth()/1050,win.winfo_fpixels('1i')/96)))
    s=lambda n:round(scale*n)
    font=('Segoe UI' if en else 'Microsoft YaHei UI',-s(13))
    def label(f,text,bold=False,color='#123652',wrap=0):
        opts={'textvariable':text} if isinstance(text,tk.Variable) else {'text':text}
        return tk.Label(f,**opts,bg=f['bg'],fg=color,justify='left',anchor='w',wraplength=s(wrap),
                        font=font+(('bold',) if bold else ()))
    def button(f,name,fn,primary=False):
        return tk.Button(f,text=name,command=fn,relief='flat',bd=0,padx=s(12),pady=s(7),cursor='hand2',
                         bg='#1266a8' if primary else '#e5eff7',fg='white' if primary else '#143958',font=font)
    def row(f):
        frame=tk.Frame(f,bg=f['bg'])
        frame.pack(fill='x',pady=s(3))
        return frame
    title=tk.Frame(win,bg='#102f4c')
    title.pack(fill='x')
    label(title,t('导出尺寸与打印机','Export size and printer'),True,'white').pack(side='left',padx=16,pady=14)
    label(title,t('原稿首页','First page')+f'   {size[0]/MM:.1f} × {size[1]/MM:.1f} mm',False,'#c9e7ff').pack(side='right',padx=16)
    panes=tk.Frame(win,bg='white')
    panes.pack(fill='both',padx=s(15),pady=s(10))
    form=tk.Frame(panes,bg='white')
    form.pack(side='left',fill='y',padx=(0,s(15)))
    preview=tk.Frame(panes,bg='#edf3f8',width=s(320),height=s(400))
    preview.pack(side='right',fill='both')
    preview.pack_propagate(False)
    canvas=tk.Canvas(preview,bg=preview['bg'],width=s(315),height=s(264),highlightthickness=0)
    canvas.pack(pady=6)
    summary=tk.StringVar()
    warning=tk.StringVar()
    label(preview,summary,True,'#007564',298).pack(padx=10,anchor='w')
    label(preview,warning,False,'#883f26',298).pack(padx=10,pady=4,anchor='w')
    result=[None]
    device=old.device
    papers=['source','auto','A4','A5','A3','Letter','custom','driver']
    names=[t('随图像尺寸','Match image'),t('A4 自动横竖','A4 auto'), 'A4','A5','A3','Letter',t('自定义纸张','Custom paper'),t('跟随打印机','From printer')]
    paper=tk.StringVar(value=names[papers.index(old.kind)])
    modes=['actual','fit','shrink','width','height','percent']
    labels=[t('原尺寸 100%','Actual size'),t('适应可用区域','Fit to area'),t('仅缩小过大图像','Shrink only'),t('指定宽度','Set width'),t('指定高度','Set height'),t('缩放百分比','Scale %')]
    mode=tk.StringVar(value=labels[modes.index(old.mode)])
    value=tk.StringVar(value=f'{old.value:g}')
    margin=tk.StringVar(value=f'{old.margin:g}')
    w=tk.StringVar(value=f'{old.sheet[0]:.2f}')
    h=tk.StringVar(value=f'{old.sheet[1]:.2f}')
    choices=[t('单版','One per sheet'),t('A4 双联 · 顺序拼版','A4 two-up · in order')]
    if not stack:choices.append(t('A4 双联 · 同图两份','A4 two-up · duplicate'))
    pairing=['single','pair','repeat']
    pair=tk.StringVar(value=choices[0 if tiff else pairing.index(old.pairing)])
    printer=tk.StringVar(value=device.name if device else '')
    readout=tk.StringVar()
    def field(f,title):
        rr=row(f)
        label(rr,title,True).pack(side='left',padx=(0,s(8)))
        return rr
    def combo(r,var,values,width=22):
        c=ttk.Combobox(r,textvariable=var,values=values,state='readonly',font=font,width=width)
        c.pack(side='left',fill='x',expand=True)
        return c
    def entry(f,var,width=7):
        e=ttk.Entry(f,textvariable=var,width=width,font=font)
        e.pack(side='left',padx=(4,4))
        return e
    label(form,t('01   打印机（可选）','01   Printer (optional)'),True).pack(anchor='w',pady=(0,4))
    try:devices,default=installed()
    except Exception:devices,default=[],''
    if not printer.get():printer.set(default if default in devices else next(iter(devices),''))
    pc=combo(row(form),printer,devices,36)
    def fetch(pref=False):
        nonlocal device
        try:
            win.update_idletasks()
            selected=read_device(printer.get(),win.winfo_id() if pref else None,device)
            if not selected:return
            device=selected
            paper.set(names[-1])
            if mode.get()==labels[0]:mode.set(labels[2])
            update()
        except Exception as exc:
            mb.showerror(t('未读取打印机','Printer unavailable'),str(exc),parent=win)
        finally:
            win.lift()
            win.focus_set()
    rr=row(form)
    for text,fn in [(t('读取纸张和边距','Read paper'),fetch),(t('打印首选项…','Printing preferences…'),lambda:fetch(True))]:
        b=button(rr,text,fn)
        b.pack(side='left',padx=(0,6))
        if not devices:b.config(state='disabled')
    label(form,readout,False,'#45627c',355).pack(anchor='w')
    label(form,t('02   纸张和拼版','02   Sheet and layout'),True).pack(anchor='w',pady=(10,2))
    r=field(form,t('纸张','Paper'))
    pc2=combo(r,paper,names,17)
    def swap():
        a,b=w.get(),h.get()
        w.set(b)
        h.set(a)
    rot=button(r,t('横竖互换','Rotate'),swap)
    rot.pack(side='right',padx=(6,0))
    r=field(form,t('宽 × 高','W × H'))
    we=entry(r,w)
    label(r,'×').pack(side='left')
    he=entry(r,h)
    label(r,'mm').pack(side='left')
    pairbox=combo(field(form,t('版式','Layout')),pair,choices,25)
    if tiff:pairbox.configure(state='disabled')
    r=field(form,t('最小边距','Min. margin'))
    entry(r,margin)
    label(r,'mm').pack(side='left')
    label(form,t('03   成像尺寸 · 锁定比例','03   Image size · locked ratio'),True).pack(anchor='w',pady=(10,2))
    r=row(form)
    mc=combo(r,mode,labels,21)
    val=entry(r,value)
    unit=tk.StringVar()
    label(r,unit).pack(side='left')
    note=t('TIFF 仅写入成像尺寸和分辨率，不添加纸张和裁切线。','TIFF stores image size and resolution only, without paper or cut lines.') if tiff else t('虚线为裁切线。打印时选择实际大小 100%，请勿二次缩放。','Dashed lines indicate cuts. Print at 100% without further scaling.')
    label(form,note,False,'#45627c',350).pack(anchor='w',pady=(4,0))
    actions=tk.Frame(win,bg='white')
    actions.pack(fill='x',padx=14,pady=(0,12))
    def ok():
        if update():
            result[0]=current()
            win.destroy()
    save=button(actions,t('应用尺寸','Apply'),ok,True)
    save.pack(side='right')
    button(actions,t('取消','Cancel'),win.destroy).pack(side='right',padx=8)
    def reset():
        result[0]=Paper('auto',mode='shrink',en=en) if stack else Paper(en=en)
        win.destroy()
    button(actions,t('恢复默认','Reset defaults'),reset).pack(side='left')

    def current():
        kind=papers[names.index(paper.get())]
        sizing=modes[labels.index(mode.get())]
        if kind=='driver' and not device:raise ValueError(t('请先读取打印机设置。','Read printer settings first.'))
        wh=device.paper if kind=='driver' else (float(w.get()),float(h.get())) if kind not in ('source','auto') else (210,297)
        if kind=='driver':
            for x,y in SIZES.values():
                for a,b in ((x,y),(y,x)):
                    if abs(wh[0]-a)<.18 and abs(wh[1]-b)<.18:wh=(a,b)
        v=float(value.get()) if sizing in ('width','height','percent') else 100.
        return Paper(kind,wh,device.edges if kind=='driver' else (0,)*4,sizing,v,float(margin.get()),
                     pairing[choices.index(pair.get())],device,en)

    def update(*args):
        canvas.delete('all')
        kind=papers[names.index(paper.get())]
        sizing=modes[labels.index(mode.get())]
        for item in (we,he):item.configure(state='normal' if kind=='custom' else 'readonly')
        rot.config(state='normal' if kind in (*SIZES,'custom') else 'disabled')
        val.configure(state='normal' if sizing in ('width','height','percent') else 'disabled')
        unit.set('%' if sizing=='percent' else 'mm' if sizing in ('width','height') else '')
        if device:
            x,y=device.paper
            l,b,r,t0=device.edges
            readout.set(t('驱动可印','Printable')+f' {x-l-r:.1f} × {y-b-t0:.1f} mm  ·  '+
                        t('左上右下 ','L/T/R/B ')+f'{l:.1f}/{t0:.1f}/{r:.1f}/{b:.1f}')
        else:readout.set(t('读取后自动使用驱动纸张，不改变系统默认设置。','Read printer settings for this job only.'))
        try:
            spec=current()
            plan=spec.plan(size,stack)
        except (ValueError,OverflowError) as exc:
            summary.set('')
            warning.set(t('请填写有效数值。','Enter valid numbers.') if 'float' in str(exc) else str(exc))
            save.config(state='disabled')
            return False
        save.config(state='normal')
        pw,ph=plan.sheet
        summary.set(sizes_text(plan,en).replace('  ·  ','\n')+f'   ({plan.image[0]*MM/size[0]*100:.1f}%)')
        warning.set(t('按首页计算。其他页面各自等比排版。','First page. Other pages scale independently.')+
                    (t(' 自动旋转 90°。',' Rotated 90°.') if plan.rotate else '')+
                    (t(' 含套准区。',' Includes registration space.') if stack else ''))
        k=min(s(282)/pw,s(238)/ph)
        def box(x,y,a,b):
            return [s(157)+(x-pw/2)*k,s(132)+(ph/2-y-b)*k,s(157)+(x+a-pw/2)*k,s(132)+(ph/2-y)*k]
        canvas.create_rectangle(*box(0,0,pw,ph),fill='#cbd8e2',outline='#98adbe')
        l,b,r,top=plan.edges
        canvas.create_rectangle(*box(l,b,pw-l-r,ph-b-top),fill='white',outline='')
        if len(plan.origins)>1:
            coords=box(0,ph/2,pw,0) if ph>pw else box(pw/2,0,0,ph)
            canvas.create_line(*coords,dash=(4,3),fill='#466079')
        for i,(ox,oy) in enumerate(plan.origins):
            x,y,a,b=plan.rect
            x1,y1,x2,y2=box(ox+x,oy+y,a,b)
            canvas.create_rectangle(x1,y1,x2,y2,fill=['#174f85','#1b7981'][i],outline='')
            canvas.create_text((x1+x2)/2,(y1+y2)/2,text=('1' if spec.pairing=='repeat' else str(i+1)),fill='white',font=font)
            if stack:
                x,y,a,b=plan.frame
                for xx in [x+10,x+a-10]:
                    for yy in [y+10,y+b-10]:
                        u,v,_,_=box(ox+xx,oy+yy,0,0)
                        canvas.create_line(u-3,v,u+3,v)
                        canvas.create_line(u,v-3,u,v+3)
        return True

    def paper_changed(*_):
        kind=papers[names.index(paper.get())]
        if kind=='custom' and (w.get()=='—' or h.get()=='—'):
            w.set('210');h.set('297')
        if kind in SIZES:
            a,b=SIZES[kind]
            w.set(str(a));h.set(str(b))
        if kind not in ('source','auto') and mode.get()==labels[0]:mode.set(labels[2])
        if kind=='auto':mode.set(labels[2])
        if kind=='source' and mode.get() in labels[1:3]:mode.set(labels[0])
        if kind!='driver' and kind!='A4':pair.set(choices[0])
        if kind=='driver' and not device and printer.get():fetch()
        update()

    def paired(*_):
        if pair.get()!=choices[0]:
            if paper.get()!=names[-1]:
                paper.set('A4');w.set('210');h.set('297')
            if mode.get() in labels[:3]:mode.set(labels[1])
        update()

    def choose_mode(*_):
        if mode.get() in labels[1:3] and paper.get()==names[0]:
            paper.set('A4');w.set('210');h.set('297')
        update()
    def select_device(*_):
        nonlocal device
        device=None
        fetch()
        update()
    pc.bind('<<ComboboxSelected>>',select_device)
    pc2.bind('<<ComboboxSelected>>',paper_changed)
    pairbox.bind('<<ComboboxSelected>>',paired)
    mc.bind('<<ComboboxSelected>>',choose_mode)
    for v in (margin,value,w,h,mode,paper,pair):v.trace_add('write',update)
    def sync(*args):
        if paper.get()==names[-1] and device:
            a,b=device.paper
            w.set(f'{a:.1f}');h.set(f'{b:.1f}')
        elif paper.get() in (names[0],names[1]):
            w.set('—');h.set('—')
    paper.trace_add('write',sync)
    sync()
    update()
    win.grab_set()
    parent.wait_window(win)
    return result[0]
