# SPDX-License-Identifier: CC-BY-SA-3.0
"""The exposure field belongs to a single lamp, shared by all stacked films."""
import tkinter as tk
from tkinter import ttk, messagebox as mb
import numpy as np
from PIL import Image, ImageTk
from core import lamp_map, set_lamp
from profiles import suggested_light


def choose_lamp(ui,p,done):
    def t(zh,en):return en if ui.en else zh
    title=t('晒相灯补正','Lamp correction')
    if p is None:
        return mb.showinfo(title,t('请先导入单片实晒稿或纯 K 校准。','Load the single-film print or K profile first.'),parent=ui.r)
    win=tk.Toplevel(ui.r)
    win.title(title)
    win.transient(ui.r)
    win.configure(bg='white')
    win.resizable(False,False)
    win.grab_set()
    f=tk.Frame(win,bg='white')
    f.pack(padx=18,pady=14)
    ui.label(f,title,14,'#102f4c',True).pack(anchor='w')
    ok=p.valid and p.correct
    hint=t('根据单片的 110 个行间采样点估算。深蓝处增加阻光。','Estimated from 110 gaps. Darker blue adds more blocking ink.') if ok else t('无可靠的行间数据，可试用对称中心模型。','No reliable gap data. Try the centered model.')
    ui.label(f,hint,9).pack(anchor='w',pady=4)
    opt=tk.Frame(f,bg='white')
    opt.pack(fill='x')
    radial=tk.BooleanVar(value=p.radial or not ok)
    level=tk.IntVar(value=p.strength)
    dirs={t('自动','Auto'):-1,'0°':0,'90°':90,'180°':180,'270°':270}
    turn=tk.StringVar(value=next(k for k,v in dirs.items() if v==p.turn))
    dim=ui.current.size if ui.current else (210,148)
    canvas=tk.Canvas(f,width=ui.px(460),height=ui.px(192),bg='#ecf2f7',highlightthickness=0)
    canvas.pack(fill='x',pady=5)
    message=tk.StringVar()
    ui.label(f,message,9,'#1467af',True).pack(anchor='w')
    suggested=0 if p.warning else suggested_light(p)
    def redraw(*_):
        w,h=(246,174) if dim[0]>=dim[1] else (123,174)
        field=lamp_map(p,ui.px(w),ui.px(h),dirs[turn.get()],radial.get())
        scaled=np.clip((field-.70)/.72,0,1)
        a=np.uint8([211,235,244]+scaled[...,None]*[-206,-191,-150])
        canvas.img=ImageTk.PhotoImage(Image.fromarray(a))
        canvas.delete('all')
        canvas.create_image(ui.px(138),ui.px(96),image=canvas.img)
        legend=[(t('底蓝较深','Deep blue'),'#0a3667'),(t('接近中值','Median'),'#4183b1'),(t('底蓝较浅','Pale blue'),'#bfddee')]
        for i,(txt,col) in enumerate(legend):
            y=48+46*i
            canvas.create_rectangle(ui.px(296),ui.px(y-9),ui.px(316),ui.px(y+9),outline='',fill=col)
            canvas.create_text(ui.px(331),ui.px(y),text=txt,anchor='w',fill='#102f4c')
        note=t('建议关闭或手动试晒','Leave off or test manually') if not suggested else t('试晒建议 ','Suggested trial ')+f'{suggested}%'
        message.set(t('强度 ','Strength ')+f'{level.get()}%    /    '+note)
    for value,label in [(False,t('实测拟合','Measured')),(True,t('对称中心','Centered'))]:
        tk.Radiobutton(opt,text=label,variable=radial,value=value,bg='white',command=redraw,
                       state='normal' if ok or value else 'disabled').pack(side='left')
    angle=ttk.Combobox(opt,width=6,textvariable=turn,values=list(dirs),state='readonly')
    angle.pack(side='right')
    angle.bind('<<ComboboxSelected>>',redraw)
    ui.label(opt,t('方向','Rotation'),9).pack(side='right',padx=5)
    tk.Scale(f,from_=0,to=100,resolution=5,variable=level,orient='horizontal',showvalue=False,command=redraw,
             bg='white',activebackground='#1467af',troughcolor='#c4dfef',highlightthickness=0).pack(fill='x',pady=6)
    ui.label(f,t('自动方向按横版 0°、竖版顺时针 90°。请保持曝光位置和幅面一致。','Auto uses 0° landscape and 90° clockwise portrait. Match size and position.'),9).pack(anchor='w')
    ui.label(f,t('补正会替代旧版分区制版。反光和涂布会影响估计结果。','Replaces zone mapping. Glare and coating can affect estimates.'),9).pack(anchor='w',pady=(2,8))
    def apply():
        p.spatial=False
        set_lamp(p,level.get(),dirs[turn.get()],radial.get())
        win.destroy()
        done()
    def choose(n):
        level.set(n)
        redraw()
    ui.row(f,[(t('关闭补正','Disable'),lambda:choose(0),''),
              (t('按图估算','Estimate'),lambda:(radial.set(not ok),choose(suggested)),''),
              (t('取消','Cancel'),win.destroy,''),(t('应用','Apply'),apply,'blue')])
    redraw()
    return win
