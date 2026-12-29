# SPDX-License-Identifier: CC-BY-SA-3.0
"""Preview and edit measured values without overwriting the scan."""
import copy
import tkinter as tk
from tkinter import ttk, messagebox as mb, filedialog as fd, simpledialog
import numpy as np
from core import isotonic
from profiles import suggested_light

def series(p,g):
    if g=='main':
        return np.arange(101),p.raw,p.work,p.norm,p.fit,p.noise
    j='CMYK'.index(g)
    orig=p.channels[j]
    use=orig if p.effective_channels is None else p.effective_channels[j]
    if p.coarse and g=='K':
        return np.arange(0,101,5),orig,use,p.norm[::5],p.fit[::5],p.noise[::5]
    return np.arange(0,101,5),orig,use,use,isotonic(use),np.zeros(21)

def flagged(p,g,threshold):
    xs,orig,use,measured,fit,noise=series(p,g)
    deviation=np.maximum(np.abs(measured-fit),noise)/max(float(np.ptp(fit)),.01)
    return [int(x) for x,d in zip(xs,deviation) if d*100>threshold and not p.mark(g,x)]

def edit(p,g,indices,action,value=None):
    edits=copy.deepcopy(p.edits)
    d=edits.setdefault(g,{})
    for k in indices:
        if action=='restore':d.pop(str(k),None)
        elif action=='set':d[str(k)]=float(value)
        elif action=='exclude':d[str(k)]=None
        else:raise ValueError('未知操作')
    return p.revised(edits=edits)

class PointEditor:
    def __init__(self,app,group=None,point=None):
        self.app=app;self.p=app.profile;self.history=[]
        p=self.p;w=self.w=tk.Toplevel(app.r)
        w.title('编辑采样点   /   '+(p.source or '当前校准'))
        w.geometry(f'{min(app.px(1000),w.winfo_screenwidth()-46)}x{min(app.px(674),w.winfo_screenheight()-86)}')
        w.minsize(app.px(850),app.px(520));w.transient(app.r);w.grab_set()
        w.configure(bg='white')
        def row(bottom=False):
            f=tk.Frame(w,bg='white');f.pack(side='bottom' if bottom else 'top',fill='x',padx=13,pady=4)
            return f
        def button(parent,label,cmd,accent=False,right=False):
            b=tk.Button(parent,text=label,command=cmd,cursor='hand2',relief='flat',bd=0,bg='#1467af' if accent else '#e7f0f9',fg='white' if accent else '#102f4c',padx=10,pady=5,font=('Microsoft YaHei UI',10))
            b.pack(side='right' if right else 'left',padx=3)
            return b
        def label(parent,text):
            return tk.Label(parent,**({'text':text} if isinstance(text,str) else {'textvariable':text}),bg='white',fg='#365a76',font=('Microsoft YaHei UI',9))
        top=row()
        self.groups={}
        if not p.coarse:self.groups['混合配方 · 101 格' if p.verified else '单黑 K · 101 格']='main'
        if p.channels is not None:
            for key in 'CMYK':self.groups['四色靶 '+key+' · 21 格']=key
        self.choice=ttk.Combobox(top,state='readonly',values=list(self.groups),width=19)
        self.choice.current(list(self.groups.values()).index(group or p.main_group))
        self.choice.pack(side='left',padx=3)
        self.choice.bind('<<ComboboxSelected>>',lambda e:self.render(True))
        self.correct=tk.BooleanVar(value=bool(p.correct and p.valid))
        self.spatial=tk.BooleanVar(value=bool(p.spatial))
        tk.Checkbutton(top,text='底蓝补正',bg='white',variable=self.correct,command=self.option,state='normal' if p.valid else 'disabled').pack(side='left')
        self.zone=tk.Checkbutton(top,text='分区制版',bg='white',variable=self.spatial,command=self.option)
        self.zone.pack(side='left')
        self.count=tk.StringVar();label(top,self.count).pack(side='right',padx=4)
        bottom=row(True)
        button(bottom,'应用修改',self.apply,True,True);button(bottom,'取消',w.destroy,False,True)
        button(bottom,'导出数据 CSV',self.csv)
        self.note=tk.StringVar();label(bottom,self.note).pack(side='left',padx=6)
        self.chart=tk.Canvas(w,height=119,bg='#f0f5f9',highlightthickness=0,cursor='crosshair')
        self.chart.pack(fill='x',padx=16,pady=3)
        self.chart.bind('<Configure>',lambda e:self.plot())
        self.chart.bind('<Button-1>',self.on_chart)
        bar=row()
        label(bar,'偏差阈值').pack(side='left',padx=3)
        self.sensitivity=tk.DoubleVar(value=4.5)
        tk.Scale(bar,orient='horizontal',from_=0.5,to=20,resolution=.5,bg='white',length=145,showvalue=False,variable=self.sensitivity,highlightthickness=0,command=lambda _:self.render()).pack(side='left')
        self.tlabel=tk.StringVar();label(bar,self.tlabel).pack(side='left',padx=4)
        button(bar,'选中可疑点',self.choose_suspects)
        label(bar,'橙色待查    红叉排除    绿色手动值').pack(side='right')
        act=row()
        button(act,'排除所选',lambda:self.modify('exclude'),True)
        button(act,'恢复原值',lambda:self.modify('restore'))
        button(act,'修改亮度 Y',self.enter_value)
        button(act,'撤销',self.undo)
        button(act,'重置此通道',self.reset)
        label(act,'Ctrl / Shift 多选，双击改值').pack(side='right')
        center=tk.Frame(w,bg='white');center.pack(expand=True,fill='both',padx=16,pady=(2,4))
        bar=ttk.Scrollbar(center);bar.pack(side='right',fill='y')
        cols=['档位 %','原始 Y','采用 Y','原始 D','补正 D','拟合 Y','偏差 %','状态']
        self.tv=ttk.Treeview(center,columns=cols,show='headings',selectmode='extended',yscrollcommand=bar.set)
        bar.config(command=self.tv.yview)
        for c in cols:self.tv.heading(c,text=c);self.tv.column(c,width=88,minwidth=64,anchor='center')
        for tag,color,bg in [('待复核','#935211','#fff3de'),('已排除','#ad3340','#ffebed'),('手动值','#006953','#e1f6ef')]:
            self.tv.tag_configure(tag,foreground=color,background=bg)
        self.tv.pack(fill='both',expand=True)
        self.tv.bind('<Double-1>',self.double_click)
        self.tv.bind('<<TreeviewSelect>>',lambda e:self.plot())
        self.tv.bind('<Delete>',lambda e:self.modify('exclude'))
        w.bind('<Control-z>',lambda e:self.undo())
        w.bind('<Escape>',lambda e:w.destroy())
        self.render(True)
        if point is not None:self.select([point])
    @property
    def g(self):return self.groups[self.choice.get()]
    def selected(self):return [int(i) for i in self.tv.selection()]
    def select(self,ks):
        self.tv.selection_set([str(x) for x in ks])
        if ks:self.tv.see(str(ks[0]));self.tv.focus(str(ks[0]))
        self.plot()
    def on_chart(self,e):
        step=1 if self.g=='main' else 5
        k=round((e.x-26)/max(1,self.chart.winfo_width()-52)*100/step)*step
        self.select([min(100,max(0,k))])
    def double_click(self,e):
        target=self.tv.identify_row(e.y)
        if target:self.select([int(target)]);self.enter_value()
    def option(self):
        p=self.p
        use=self.correct.get()
        zone=self.spatial.get() and use
        if zone and not p.spatial and not mb.askokcancel('分区制版','分区制版将替代晒相灯补正。请确认曝光位置固定。',parent=self.w):
            self.render();return
        self.replace(lambda:p.revised(correct=use,spatial=zone,strength=0 if zone else p.strength))
    def replace(self,op):
        try:q=op()
        except Exception as exc:
            mb.showwarning('本次修改未生效',str(exc),parent=self.w);self.render();return
        self.history.append(self.p);self.p=q;self.render()
    def modify(self,action,value=None):
        ks=self.selected()
        if not ks:
            mb.showinfo('选择采样点','先在表格或曲线上选择要处理的点。',parent=self.w);return
        self.replace(lambda:edit(self.p,self.g,ks,action,value))
    def enter_value(self):
        ks=self.selected()
        if len(ks)!=1:return mb.showinfo('修改亮度','请选中一个采样点。',parent=self.w)
        x=ks[0]
        value=series(self.p,self.g)[2][x if self.g=='main' else x//5]
        v=simpledialog.askfloat('手动调整',f'{x}% 档的线性亮度 Y（0–1，越大越亮）\n输入补正前的亮度，不是墨量百分比。',initialvalue=round(value,6),minvalue=0,maxvalue=1,parent=self.w)
        if v is not None:self.modify('set',v)
    def undo(self):
        if self.history:self.p=self.history.pop();self.render()
    def reset(self):
        if self.g in self.p.edits:
            self.replace(lambda:edit(self.p,self.g,list(self.p.edits[self.g]),'restore'))
    def choose_suspects(self):
        self.select(self.suspects)
        if not self.suspects:self.note.set('当前通道没有超过阈值的点。')
    def render(self,reset=False):
        p=self.p;g=self.g
        self.correct.set(bool(p.valid and p.correct));self.spatial.set(p.spatial)
        self.zone.configure(state='normal' if p.valid and p.correct else 'disabled')
        self.suspects=flagged(p,g,self.sensitivity.get())
        self.tlabel.set(f'{self.sensitivity.get():.1f}%')
        xs,raw,use,measured,fit,noise=series(p,g)
        if reset:self.tv.delete(*self.tv.get_children())
        white=p.white if g=='main' else max(.0001,fit[-1])
        for j in reversed(range(len(xs))):
            x=int(xs[j]);state=p.mark(g,x) or ('待复核' if x in self.suspects else '保留')
            d=-np.log10(max(.000001,raw[j])/white)
            dc=-np.log10(max(.000001,measured[j])/white)
            delta=100*max(abs(measured[j]-fit[j]),noise[j])/max(.01,np.ptp(fit))
            vals=[x,f'{raw[j]:.5f}',f'{use[j]:.5f}',f'{d:.4f}',f'{dc:.4f}',f'{fit[j]:.5f}','—' if state=='已排除' else f'{delta:.2f}',state]
            if not self.tv.exists(str(x)):self.tv.insert('','end',iid=str(x),values=vals,tags=(state,))
            else:self.tv.item(str(x),values=vals,tags=(state,))
        if reset:self.tv.yview_moveto(0)
        changes=p.edits.get(g,{})
        count=sum(v is None for v in changes.values())
        self.count.set(f'待查 {len(self.suspects)}    排除 {count}    手动 {len(changes)-count}    有效 {len(xs)-count}')
        self.note.set('端点已排除，边界采用最近有效值。' if any(changes.get(i,1) is None for i in ['0','100']) else '蓝线为拟合亮度，排除点用邻点插值。')
        self.plot()
    def plot(self):
        if not hasattr(self,'tv') or not hasattr(self,'suspects'):return
        p=self.p;g=self.g;c=self.chart
        w=c.winfo_width();h=c.winfo_height()
        if w<100:return
        xs,orig,use,meas,fit,noise=series(p,g)
        maxi=max(.02,max(meas),max(fit),max(orig))
        def xy(x,y):return (26+(w-52)*x/100,h-23-(h-35)*y/maxi)
        c.delete('all')
        for i in [0,25,50,75,100]:
            x,y=xy(i,0)
            c.create_line(x,9,x,y,fill='#cedce7')
            c.create_text(x,h-10,text=f'{i}%',font=('Arial',9),fill='#3f6077')
        c.create_line(*[xy(x,y) for x,y in zip(xs,fit)],width=2,fill='#165899')
        chosen=set(self.selected())
        for j,k in enumerate(xs):
            label=p.mark(g,k)
            x,y=xy(k,orig[j] if label=='已排除' else meas[j])
            if label=='已排除':
                for sign in (-1,1):c.create_line(x-3,y-sign*3,x+3,y+sign*3,fill='#ca3544',width=2)
            else:
                color='#008164' if label else '#ef8418' if k in self.suspects else '#59add4'
                c.create_oval(x-2.5,y-2.5,x+2.5,y+2.5,fill=color,outline='')
            if k in chosen:c.create_oval(x-5,y-5,x+5,y+5,outline='#102f4c',width=1.5)
    def apply(self):
        p=self.p
        p.auto_strength=suggested_light(p) if not p.warning else 0
        self.app.profile=p;self.w.destroy();self.app.update_profile()
        n=sum(len(g) for g in p.edits.values())
        self.app.status.set(f'已应用当前校准，共 {n} 处采样调整。请保存校准以便下次使用。')
    def csv(self):
        import csv
        dst=fd.asksaveasfilename(parent=self.w,defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='蓝晒采样数据.csv')
        if not dst:return
        p=self.p
        if self.g=='main':p.csv(dst);return
        xs,raw,use,measured,fit,noise=series(p,self.g)
        with open(dst,'w',encoding='utf-8-sig',newline='') as out:
            writer=csv.writer(out);writer.writerow(['通道','档位 %','原始 Y','采用 Y','拟合 Y','状态'])
            for x,r,y,f in zip(xs,raw,use,fit):writer.writerow([self.g,x,r,y,f,p.mark(self.g,x) or ('待复核' if x in self.suspects else '保留')])
