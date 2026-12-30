# SPDX-License-Identifier: CC-BY-SA-3.0
from core import *
from point_editor import PointEditor
from profiles import Record,collect,save_records,from_image,suggested_light
from mixed import read_target,extra,trial,single_four,combine_a5
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from PIL import ImageTk, ImageDraw
import sys,threading,queue,traceback
NAVY='#102f4c'; BLUE='#1467af'; PALE='#ecf2f7'; MUTED='#48627a';GREEN='#007564'; FONT='Microsoft YaHei UI'
TYPES=[('扫描件和文档','*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.pdf'),('全部文件','*.*')]
INTENTS={'相对比色':RELATIVE,'可感知':PERCEPTUAL}
GUIDE="""选择原稿后，点「尺寸与打印机」读取驱动设置，按宽、高或比例调整成像尺寸。双联拼版可选顺序排列或同图两份。PDF 按实际大小 100% 打印。「导出蓝晒 PNG」把校准色调应用到正像原稿，每页一张图片，不带套准标记。\n\n先选 101 档单黑校准，再点「追加 A5 四色」，导入沿纸边裁齐的 A5 四色实晒稿。核对圆点后点「合并并试配」，再应用试配或生成混合靶实晒回读。请保存新校准，原单黑校准仍可选用。

预览下方可调亮度和对比度。加减按钮每次调整一档，归零可恢复默认值。调整在反相前应用到本批全部页面，不改动校准。重新选择原稿会归零。

手动编辑采样点  /  1.4
打开「数据修点」，也可在采样图上点一个圆点进入该档位。A4 拼版可在单黑 101 格与四色靶各通道间切换，A5 四色靶只列出每色 21 个真实测量点。混合靶显示整套配方的比例。
点曲线或表格选点，按 Ctrl 或 Shift 可多选。点「排除所选」或按 Delete，程序保留原始读数，按剩余采样点重新拟合。中间空缺用邻点插值，排除端点后边界采用最近的有效值。建议保留可靠的黑白端点及足够多的中间点。红叉表示已排除，绿色表示手改亮度，橙色仅提示待复核。
双击一行可输入补正前的线性亮度 Y（0–1）。「恢复原值」恢复选中的点，「重置此通道」只清空当前通道的编辑。「撤销」可逐步回退，关闭或取消不应用本次编辑。
偏差阈值只用于筛选，默认 4.5%。偏差取测量值与拟合亮度的绝对差和可用的色块内部中位绝对偏差中较大者，按拟合亮度范围归一。点「选中可疑点」后请复核再排除。四色单色条以单调拟合检查反向偏差。数值跳变也可能来自真实曝光特性。主界面待复核统计仍采用默认阈值。
点「应用修改」更新当前校准和预览，再点「保存校准」或「全部保存」。未编辑的配置保持原有算法。重新定位或重新导入源照片会重新取样，不会自动套用先前排除记录。灯光分布的参考区域与色块分开测量，修点不会手动重设灯补强度。四色试配若已指定墨量，修改曲线时保留原定配方。

逐图读取校准
用「导入色靶」多选实晒照片，或用「载入校准」选择 JSON 和色靶图。每张图片独立计算曲线、纸白与最深蓝、灯光分布和可用的四色信息。A4 拼版同页的四色和单黑数据归为一份。混合靶必须保留可读的配方码。单独 A5 四色稿只有 21 档 K，缺少 101 格的参考间隙，不套用别张的灯光数据。
顶部下拉框按文件名切换当前校准。保存校准只保存所选项，「全部保存」按各自原文件名分别生成 JSON，重名自动编号。每份校准记录源文件名、白场文件名及单独调整的灯补、方向和配方。关闭程序前请保存希望保留的配置。载入 JSON 时保留上次的调整，重新导入照片则重新计算。一次制版对所选原稿统一应用当前校准。
「手机白场」先选一张空白照，再多选同机位、同光线、同曝光的实晒照。拍摄条件不同请分批导入，单独选择对应空白照。无法匹配的照片不会自动生成配置。需要手动定位时请单独打开该张。
程序按每张图的行间底蓝估计补正起点。按拟合密度第 95 与第 5 百分位的差、相对中值和拟合稳定性，给出 0–50% 的保守试晒值。分布接近均匀、信息不足或拍摄质量有警告时从 0 开始。它是经验建议，不能从照片中直接测出实际紫外强度或最佳灯补。镜像、转换意图及输出格式仍归本次制版设置。

晒相灯补正
导入 K 101 格实晒图或已保存的校准后，点右上角「晒相灯补正」。程序从各行的无墨间隙估算平滑的底蓝分布。图中深蓝表示底蓝更深，负片在相应位置会增加遮光量。它不能把手机拍摄亮度、涂布和灯光完全分开。建议用固定机位白场校正或关闭自动增强的扫描仪，在同一灯距、位置和方向拍两次确认。只有中心强、四周弱这一规律可信时，可选择「对称中心」。
滑块设为 0 即关闭。可点「按图估算」恢复该张色靶的建议值。百分比表示应用估算补偿的程度，不是增加多少墨量。无法靠负片提高灯的功率。若四周已是全透明仍偏浅，需先调整曝光条件并重新实晒。旧版「分区制版」与本功能互斥。
「方向」表示将横向校准图的灯光分布顺时针旋转后套到印版上的角度。自动时横版 0°，竖版 90°。灯光图按整页缩放，建议与校准图同幅面、同位置。水平镜像只改变图像内容，不移动灯的热点。保存校准也会保存强度、模型和方向。
「蓝晒估样」预览均匀光线下的连续阶调目标。「灯下估样」叠加目前估计的灯光不均和补偿残差。两者都按实测色彩与明度拟合，不直接显示每一格的局部偏色，均不保证实际纸张能分开所有层次。「负片」显示用于输出的实际遮光分布。实晒校准不足时请先核查数据表。

选择转换意图
「相对比色」是原来的默认模式。它按线性亮度把原稿黑白两端映射到蓝晒实测范围，适合与旧版输出保持一致。
「可感知」按人眼感知明度 L* 重新分配实晒黑白点之间的层次。照片可先在「蓝晒估样」中切换对比，尤其留意暗部和中间调。启用后导出文件名会带“可感知”。
两种模式均使用原来的实晒校准，支持纯 K 和四色增密。切换不会改变色靶测量和配方。带 ICC 的原稿图像使用所选转换意图转为 sRGB。PDF 先由 PDFium 渲染，再按所选模式处理明暗。蓝晒输出用实测单通道曲线，不是全彩印刷 ICC 打样。

四色增密与回读
可导入原 A4 拼版实晒稿，或按四边裁齐的 A5 四色实晒图。单独 A5 四色图只有 21 档 K，曲线中间值为插值。手机白场可拍 A5 四色稿。检查四行圆点及 0%、100% 位置，确认识别结果。单黑靶没有 CMY 数据，不能推断其他墨水的响应。
选择「四色增密」查看各色实晒的相对密度变化。程序以 K100 为基准，按各色单独遮光响应分配约 80% 的附加墨量。这是试配起点，需按透明片可承受的墨量降低或调整。总墨量上限 300% 是软件限制，不代表介质安全值。
「应用试配」可直接出片，单色曲线无法预知叠印效应。建议先「生成混合靶」，原尺寸打印到透明片，按相同条件实晒，再用导入色靶或手机白场拍摄。保留底部识别码。识别后应显示「CMYK 实测」并核对比例，才可作为实测配方使用。如未读出，请重新正拍并保留底部条码。混合靶的编号指整套配方的百分比。切回纯 K 请载入原始 K 校准。印前须让打印流程保留 CMYK 通道，避免驱动重新分色。

手机拍摄与 A4 白场
按实际尺寸横向打印白场页，选无光泽白纸。将手机固定在正上方，避开反光和投影，关闭闪光、HDR、美颜及滤镜，锁定曝光、焦点和白平衡。先拍完整空白页，再把 A5 实晒稿放到中央四个细角标内拍摄。两次都要拍到四个方框和左上实心标志。请使用原始 JPG 或 PNG。
选「手机白场」，依次选择空白照和实晒照。程序校正透视、照明及偏色。若直接拍单张 A5 或 A4 色阶，选「导入色靶」，不应用白场校正。扫描整张 A4 拼版请用此方式。

底蓝补正
从行间无墨区域测量底蓝，抑制离群值并平滑，按局部最大密度归一化每个色块。可在「数据修点」查看补正前后密度及关闭补正。底蓝不可靠时自动停用。不能修复过曝、反光、严重涂布斑点或只有局部纸色改变的情形。
如多次实晒都在同一位置偏深或偏浅，可另开启分区制版。此功能默认关闭，按 A5 同方向全幅映射，只适用于曝光位置和幅面一致的情况，切勿将单次随机斑点固定补偿到所有原稿。

1   扫描实晒色阶
使用之前的 A5 单黑图或 A4 拼版。扫描已冲洗、干燥、显色稳定的蓝晒成品，保留 101 格和页脚。建议 300 dpi 彩色扫描，关闭自动曝光、自动对比度和锐化。可旋转或镜像。扫描 PDF 取第一页。

2   核对定位
圆点应落在每个色块中央，尤其注意 K0 和 K100。橙点表示波动偏大。若错位，选「手动定位」，按原色阶编号逐个点中心。镜像稿也按编号点，不按画面左右点。若色块太暗或大面积并阶，应检查曝光后重晒。保存校准可供同一批纸、药液、透明片、打印设置和曝光复用。

3   制作负片
选择正常正像文件。程序自动反相，原图白色对应 K100，原图黑色对应 K0。若印墨面贴纸后需要纠正左右方向，勾选水平镜像。预览仅显示第一份的第一页，导出处理全部页面。打印时按实际大小，沿用色阶打印设置，关闭再次反相、自动色彩增强和额外曲线。

测量与色彩
按中心区域的中位亮度 Y 计算相对密度 D = −log10(Y / 拟合白点)。K0 在蓝晒上通常是最深蓝。数据来自扫描仪，不能替代反射密度计。色靶图像固定用相对比色和黑点补偿，原稿图像则使用所选意图。未标记的 RGB 按 sRGB，未标记的 CMYK 用通用换算。PDF 使用 PDFium 渲染，专色和复杂印前色彩请先转为带配置的 RGB 图像。

单色映射
按所选意图把源黑白端点映射到实晒黑白点，用单调拟合曲线反查 K。这是单通道校准，不生成全彩 ICC。无色阶可分的区域无法恢复细节。蓝晒预览由样张颜色估算。

输出
PDF 为逐页栅格化的纯 K 或 CMYK 印版，TIFF 每页一张。图像保留原像素，按文件分辨率确定尺寸，缺失时采用所选 dpi。PDF 保留页面尺寸。源文件不修改，文件重名自动编号。全部处理在本机完成。"""
from stack_ui import Launcher
from paper import Paper,pair_pdf
from paper_ui import edit_layout,sizes_text
from proofs import export_proofs
from stacking import StackOptions

class App:
    def __init__(self,r,back=None):
        self.r=r;r.title('蓝晒制版 2.1.0   /   Cyanotype Studio');r.configure(bg=PALE)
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
        self.en=False
        self.paper=Paper(en=self.en)
        self.records=[];self.record_index=-1
        self.q=queue.Queue();self.busy=False;self.profile=None;self.scan=None;self.xy=None;self.files=[];self.pic=None;self.points=None;self.current=None;self.buttons=[]
        self.intent_name=tk.StringVar(value='相对比色');self.intent=RELATIVE;self.previews={}
        self.mode='scan';self.mirror=tk.BooleanVar();self.dpi=tk.StringVar(value='300');self.fmt=tk.StringVar(value='PDF')
        self.status=tk.StringVar(value='先导入蓝晒成品的扫描件，或载入已保存的校准。')
        self.scantitle=tk.StringVar(value='等待扫描稿');self.docname=tk.StringVar(value='可多选 PDF、TIFF、PNG 或 JPEG 等')
        self.title=tk.StringVar(value='定位预览');self.metric=tk.StringVar(value='相对密度 D   /   透明稿 K 值')
        self.help=tk.StringVar(value='请保留完整的 101 个色块和底部的 0% 对照格。')
        head=tk.Frame(r,bg=NAVY,height=px(62));head.pack(fill='x');head.pack_propagate(False)
        if back:self.btn(head,'‹ 切换模式',back,'dark').pack(side='left',padx=(12,0))
        self.label(head,'蓝晒制版',17,'white',True).pack(side='left',padx=(22,15))
        self.label(head,'CYANOTYPE   /   K',9,'#a1cbe8',True).pack(side='left')
        self.btn(head,'使用说明',self.guide,kind='dark').pack(side='right',padx=18,pady=12)
        self.lamp_button=self.btn(head,'晒相灯补正',self.lamp_dialog,kind='dark')
        self.lamp_button.pack(side='right',pady=12)
        self.btn(head,'追加 A5 四色',self.append_a5,kind='dark').pack(side='right',padx=8,pady=12)
        foot=tk.Frame(r,bg='#dfeaf3',height=px(34));foot.pack(side='bottom',fill='x');foot.pack_propagate(False)
        self.label(foot,self.status,9,NAVY).pack(side='left',padx=18)
        body=tk.Frame(r,bg=PALE);body.pack(fill='both',expand=True,padx=14,pady=12)
        rail=tk.Frame(body,bg='white',width=px(348));rail.pack(side='right',fill='y',padx=(12,0));rail.pack_propagate(False)
        side=tk.Frame(rail,bg='white');side.pack(fill='both',expand=True,padx=16,pady=10)
        profile_bar=tk.Frame(side,bg='white');profile_bar.pack(fill='x')
        self.label(profile_bar,'校准',10,NAVY,True).pack(side='left',padx=(0,5))
        self.btn(profile_bar,'全部保存',self.save_all).pack(side='right',padx=(5,0))
        self.pick=ttk.Combobox(profile_bar,state='readonly',width=16)
        self.pick.pack(side='left',fill='x',expand=True)
        self.pick.bind('<<ComboboxSelected>>',lambda _:self.select_record(self.pick.current()))
        self.label(side,self.scantitle,9,MUTED).pack(anchor='w',pady=(1,5))
        self.row(side,[('导入色靶',self.open_scan,'blue'),('手机白场',lambda:self.open_scan(True),'blue'),('载入校准',self.load,'light')])
        self.row(side,[('手动定位',self.manual_start,''),('保存校准',self.save,''),('数据修点',self.table,'')])
        self.label(side,self.metric,9,BLUE,True).pack(anchor='w',pady=(9,1))
        self.plot=tk.Canvas(side,bg='white',highlightthickness=0,height=36);self.plot.pack(fill='both',expand=True)
        self.plot.bind('<Configure>',lambda e:self.graph())
        tk.Frame(side,bg='#dce6ef',height=1).pack(fill='x',pady=7)
        line=tk.Frame(side,bg='white');line.pack(fill='x')
        self.mode_label=tk.StringVar(value='02    纯 K 负片')
        self.label(line,self.mode_label,10,NAVY,True).pack(side='left')
        self.btn(line,'四色增密',self.mixer).pack(side='right')
        self.label(side,self.docname,9,MUTED).pack(anchor='w',pady=(2,5))
        self.btn(side,'选择原稿文件…',self.add).pack(fill='x')
        opts=tk.Frame(side,bg='white');opts.pack(fill='x',pady=7)
        self.label(opts,'格式',9).pack(side='left')
        ttk.Combobox(opts,values=['PDF','TIFF'],width=5,textvariable=self.fmt,state='readonly').pack(side='left',padx=(6,12))
        self.label(opts,'分辨率',9).pack(side='left')
        ttk.Combobox(opts,values=['150','300','450','600'],width=5,textvariable=self.dpi,state='readonly').pack(side='left',padx=6)
        self.label(opts,'dpi',9).pack(side='left')
        self.row(side,[('尺寸与打印机',self.page_setup,''),('导出蓝晒 PNG',self.proof_png,'')])
        tk.Checkbutton(side,text='水平镜像（按接触印相方向选择）',variable=self.mirror,bg='white',fg=NAVY,activebackground='white',command=self.refresh).pack(anchor='w')
        row=tk.Frame(side,bg='white');row.pack(fill='x',pady=(1,5))
        self.label(row,'转换意图',9,MUTED).pack(side='left',padx=(0,8))
        self.intent_buttons=[]
        for name in INTENTS:
            radio=tk.Radiobutton(row,text=name,value=name,variable=self.intent_name,
                font=(FONT,10),command=self.change_intent,bg='white',activebackground='white',
                fg=BLUE,selectcolor='#ebf4fb',cursor='hand2',padx=4)
            radio.pack(side='left',padx=3)
            self.intent_buttons.append(radio)
        self.btn(side,'导出印版',self.output,'blue').pack(fill='x',ipady=3)
        left=tk.Frame(body,bg='white');left.pack(side='left',expand=True,fill='both')
        top=tk.Frame(left,bg='white');top.pack(fill='x',padx=12,pady=10)
        self.label(top,self.title,11,NAVY,True).pack(side='left')
        for mode,text in [('light','灯下估样'),('proof','蓝晒估样'),('plate','负片'),('doc','原稿'),('scan','采样')]:
            self.btn(top,text,lambda m=mode:self.switch(m)).pack(side='right',padx=2)
        self.label(left,self.help,9,MUTED).pack(side='bottom',pady=10,anchor='w',padx=15)
        self.tones=[tk.IntVar(value=0),tk.IntVar(value=0)]
        self.tone_job=None
        controls=tk.Frame(left,bg='white')
        controls.pack(side='bottom',fill='x',padx=12,pady=(6,0))
        controls.columnconfigure(2,weight=1)
        self.tone_scales=[]
        for i,label in enumerate(('亮度', '对比度')):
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
        self.btn(controls,'归零',self.reset_tones).grid(row=0,column=5,rowspan=2)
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
        if self.busy:self.status.set('正在处理，请完成后再关闭。')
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
                if cb=='warning':mb.showwarning('白场质量提示',a);continue
                if cb=='progress':self.status.set(a);continue
                self.busy=False;self.r.configure(cursor='')
                self.pick.config(state='readonly')
                for radio in self.intent_buttons+self.tone_scales:radio.config(state='normal')
                if cb is None:self.status.set('处理未完成，请检查文件。');mb.showerror('无法处理',a)
                else:cb(a)
        except queue.Empty:pass
        finally:self.r.after(70,self.poll)
    def guide(self):
        w=tk.Toplevel(self.r);w.title('蓝晒制版  /  使用说明');w.geometry(f'{self.px(670)}x{self.px(565)}')
        sc=ttk.Scrollbar(w);sc.pack(side='right',fill='y')
        t=tk.Text(w,wrap='char',fg=NAVY,bg='white',padx=20,pady=16,spacing2=5,spacing3=5,relief='flat',yscrollcommand=sc.set)
        sc.config(command=t.yview);t.pack(fill='both',expand=True);t.insert('1.0',GUIDE);t.config(state='disabled')
    def open_scan(self,phone=False):
        white=None
        if phone:
            white=fd.askopenfilename(title='第 1 步  /  选择未放蓝晒稿的 A4 空白定位页照片',filetypes=TYPES)
            if not white:return
        paths=fd.askopenfilenames(title='第 2 步  /  多选同条件的 A5 实晒照' if phone else '选择实晒色靶，可多选，每图单独校准',filetypes=TYPES)
        if paths:self.import_records(paths,white)
    def import_records(self,paths,white=None):
        def work():
            return collect(paths,white,lambda text:self.q.put(('progress',text)))
        def done(result):
            entries,errors,fallback=result
            if entries:
                self.register(entries)
                warnings=[v.name+'   '+v.warning for v in entries if v.warning]
                if warnings:mb.showwarning('白场复核','\n'.join(warnings[:6]))
                if len(entries)>1:self.status.set(f'已分别生成或载入 {len(entries)} 份校准。下拉框中选择要用于原稿的那一份。')
            if fallback:
                if mb.askyesno('没有匹配到色靶','本图没有自动生成校准。若为单黑或混合实晒图，是否手动点选 5 个色块？'):
                    self.register([fallback]);self.manual_start()
                else:self.status.set('未添加校准。原选择保持不变。')
            elif errors:
                mb.showwarning('以下文件未生成校准',f'本次载入 {len(entries)} 份，跳过 {len(errors)} 份。需要手动定位时请单独导入该图。\n\n'+'\n'.join(errors[:6]))
                if not entries:self.status.set('未添加校准。原选择保持不变。')
        self.run('正在逐图读取校准…',work,done)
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
        about=('混合配方 '+self.recipe_text()) if p.verified else ('含四色数据，可点「四色增密」' if p.channels is not None else '单黑校准')
        self.status.set(f'当前 {index+1}/{len(self.records)}   ·   {rec.name}   ·   '+about+'   ·   '+self.lamp_text())
    def save_all(self):
        if not any(r.profile for r in self.records):return mb.showinfo('全部保存','请先导入实晒色靶。')
        folder=fd.askdirectory(title='为每张色靶分别保存一份校准')
        if folder:
            paths=save_records(self.records,folder)
            self.status.set(f'已分别保存 {len(paths)} 份校准至 {folder}')
            mb.showinfo('保存完成',self.status.get())
    def recipe_text(self):
        return '   '.join(f'{name} {int(v)}%' for name,v in zip('CMYK',self.profile.recipe or [0,0,0,100]))
    def append_a5(self):
        base=self.profile
        if not base or base.coarse or base.verified or self.points is not None:
            return mb.showinfo('追加 A5 四色','请先选择一份 101 档单黑校准。')
        rec=self.records[self.record_index]
        path=fd.askopenfilename(title='追加 A5 四色',filetypes=TYPES)
        if not path:return
        def read():
            image=first(path,2600)
            result=single_four(image)
            if result is None:raise ValueError('未识别到 A5 四色实晒稿。请按纸张四边裁齐，保留完整四行色块。')
            chart,xy=result
            return image,xy,combine_a5(base,chart,path)
        def review(data):
            image,xy,merged=data
            win=tk.Toplevel(self.r)
            win.title('追加 A5 四色');win.configure(bg='white');win.transient(self.r);win.grab_set()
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
            self.label(f,'请核对 84 个圆点的位置，并确认透明片、曝光和冲洗条件与单黑靶一致。',9).pack(pady=4)
            def accept():
                win.destroy()
                name=Path(rec.name).stem[:36]+' + '+Path(path).stem[:36]+'.png'
                self.register([Record(name,merged,rec.xy,rec.encoded,rec.white,rec.warning)])
                self.mixer()
            self.row(f,[('取消',win.destroy,''),('合并并试配',accept,'blue')])
        self.run('正在识别 A5 四色靶…',read,review)
    def mixer(self):
        p=self.profile
        if p and p.channels is None and not p.verified:return self.append_a5()
        if not p:
            return mb.showinfo('四色增密','请先导入蓝晒后的 A4 拼版（含四色靶），或按四边裁齐的 A5 四色靶。单独 K 靶无法测量其他墨水的遮光效果。')
        if p.verified:
            return mb.showinfo('CMYK 实测',self.recipe_text()+'\n实测曲线与此配方绑定。更改配方请重新导入原始四色靶。')
        win=tk.Toplevel(self.r);win.title('四色增密   /   试配与回读');win.configure(bg='white');win.transient(self.r);win.grab_set()
        f=tk.Frame(win,bg='white');f.pack(padx=22,pady=18)
        self.label(f,'四色遮光响应与试配比例',14,NAVY,True).pack(anchor='w')
        self.label(f,'ΔD 为各单色从 0% 到 100% 的实晒密度变化，并非透明片的紫外密度。',9).pack(anchor='w',pady=6)
        grid=tk.Frame(f,bg=PALE);grid.pack(fill='x',pady=6)
        if p.cmyk_source:self.label(f,'A5 CMYK · '+p.cmyk_source[:48],9,BLUE).pack(anchor='w')
        vals=[];summary=tk.StringVar()
        def changed(*unused):
            try:
                total=sum(int(v.get()) for v in vals)
                summary.set(f'峰值总墨量 {total}%     /     请根据透明片吸墨能力调整')
            except ValueError:summary.set('请填写整数百分比。')
        for i,(ch,val,row) in enumerate(zip('CMYK',p.recipe or p.recommend(),p.responses())):
            grid.columnconfigure(i,weight=1)
            self.label(grid,ch,13,BLUE,True).grid(row=0,column=i,pady=6)
            self.label(grid,f'ΔD  {row[-1]:.3f}',9).grid(row=1,column=i)
            v=tk.StringVar(value=str(int(val)));vals.append(v);v.trace_add('write',changed)
            tk.Spinbox(grid,from_=0,to=100,width=6,textvariable=v,state='disabled' if ch=='K' else 'normal').grid(row=2,column=i,pady=9,padx=8)
        changed();self.label(f,summary,10,GREEN,True).pack(anchor='w',pady=5)
        self.label(f,'单色数据只能估算叠印。先生成混合靶，实晒后重新导入，核对配方。',9).pack(anchor='w',pady=5)
        def recipe():
            try:
                a=[int(v.get()) for v in vals]
                if min(a)<0 or max(a)>100 or not 100<sum(a)<=300:raise ValueError()
                return a
            except ValueError:mb.showwarning('请调整配方','单色为 0–100% 整数，峰值总量大于 100% 且不高于 300%。',parent=win)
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
                trial(dest,a);mb.showinfo('已生成混合靶','按 A5 原尺寸打印、实晒后重新导入。核对底部识别码和顶端配方。',parent=win)
        def save():
            dst=fd.asksaveasfilename(parent=win,defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='CMYK-84.csv')
            if dst:
                with open(dst,'w',encoding='utf-8-sig',newline='') as fdout:
                    w=csv.writer(fdout);w.writerow(['通道','墨量 %','实测 Y','拟合遮光响应 ΔD','采用 Y','状态'])
                    for ch,row,fit in zip('CMYK',p.channels,p.responses()):
                        for j in range(21):w.writerow([ch,j*5,row[j],fit[j],(p.effective_channels if p.effective_channels is not None else p.channels)['CMYK'.index(ch),j],p.mark(ch,j*5) or '保留'])
        self.row(f,[('恢复纯 K',lambda:apply(False),''),('四色 CSV',save,''),('应用试配',lambda:apply(True),''),('生成混合靶',print_trial,'blue')])
    def lamp_text(self):
        p=self.profile
        if p and p.spatial:return '旧版分区制版'
        if not p or not p.strength:return '灯补关闭'
        angle='自动' if p.turn==-1 else str(p.turn)+'°'
        return f'灯补 {p.strength}%  ·  '+('对称中心' if p.radial else '实测拟合')+'  ·  '+angle
    def lamp_dialog(self):
        p=self.profile
        if p is None:return mb.showinfo('晒相灯补正','请先导入实晒色靶，或载入已保存的校准。')
        win=tk.Toplevel(self.r);win.title('晒相灯补正  /  底蓝分布');win.transient(self.r);win.grab_set()
        win.configure(bg='white');win.resizable(False,False)
        f=tk.Frame(win,bg='white');f.pack(padx=20,pady=12)
        self.label(f,'晒相灯补正',14,NAVY,True).pack(anchor='w')
        ok=p.valid and p.correct
        hint='从 110 处行间底蓝估计。深蓝区域加大遮光，浅蓝区域减少遮光。' if ok else '此校准无可靠的行间底蓝，暂用对称中心模型。'
        self.label(f,hint,9).pack(anchor='w',pady=4)
        opt=tk.Frame(f,bg='white');opt.pack(fill='x')
        radial=tk.BooleanVar(value=p.radial or not ok)
        level=tk.IntVar(value=p.strength)
        dirs={'自动':-1,'0°':0,'90°':90,'180°':180,'270°':270}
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
            for i,(txt,col) in enumerate([('底蓝较深','#0a3667'),('接近中值','#4183b1'),('底蓝较浅','#bfddee')]):
                y=48+46*i
                canvas.create_rectangle(296,y-9,316,y+9,outline='',fill=col)
                canvas.create_text(331,y,text=txt,anchor='w',fill=NAVY,font=(FONT,10))
            note='此图建议关闭或手动试晒' if not suggested else f'此图试晒建议 {suggested}%'
            message.set(f'当前强度 {level.get()}%    /    '+note)
        for value,label in [(False,'实测拟合'),(True,'对称中心')]:
            tk.Radiobutton(opt,text=label,variable=radial,value=value,bg='white',command=redraw,state='normal' if (ok or value) else 'disabled').pack(side='left')
        angle=ttk.Combobox(opt,width=6,textvariable=turn,values=list(dirs),state='readonly')
        angle.pack(side='right');angle.bind('<<ComboboxSelected>>',redraw)
        self.label(opt,'方向',9).pack(side='right',padx=5)
        tk.Scale(f,from_=0,to=100,resolution=5,variable=level,orient='horizontal',showvalue=False,command=redraw,bg='white',activebackground=BLUE,troughcolor='#c4dfef',highlightthickness=0).pack(fill='x',pady=6)
        self.label(f,'自动方向按横版 0°、竖版顺时针 90°。请保持晒印位置和幅面一致。',9).pack(anchor='w')
        self.label(f,'补正会替代旧版分区制版。手持反光和涂布差异会影响估计结果。',9).pack(anchor='w',pady=(2,8))
        def apply():
            p.spatial=False
            set_lamp(p,level.get(),dirs[turn.get()],radial.get())
            win.destroy()
            if self.current and self.points is None and self.mode!='plate':self.mode='light'
            self.update_profile();self.status.set(self.lamp_text()+'   /   保存校准可保留设置。')
        def choose(n):
            level.set(n);redraw()
        self.row(f,[('关闭补正',lambda:choose(0),''),('按图估算',lambda:(radial.set(not ok),choose(suggested)),''),('取消',win.destroy,''),('应用',apply,'blue')])
        redraw()
    def update_profile(self):
        p=self.profile
        if self.record_index>=0:
            entry=self.records[self.record_index]
            entry.profile=p;entry.xy=self.xy
            self.refresh_names()
        self.lamp_button.config(text='晒相灯补正'+(f'  {p.strength}%' if p and p.strength else ''))
        self.mode_label.set('02    '+(p.mode_name if p else '纯 K')+' 负片')
        if p:
            state='底蓝已补正' if p.valid and p.correct else '底蓝未补正'
            self.scantitle.set(f'101 格  ·  {state}  ·  复核 {int(p.bad.sum())} 格'+('  ·  分区开' if p.spatial else ''))
            if p.coarse:self.scantitle.set('四色 84 格   ·   K 21 档插值   ·   请核对定位')
            elif p.channels is not None:self.scantitle.set(f'四色 + K   ·   {state}   ·   复核 {p.bad.sum()} 格')
            elif p.verified:self.scantitle.set(self.recipe_text())
            self.metric.set(f'相对密度 D    ·    黑点 {(-np.log10(max(p.black,1e-6)/p.white)):.3f}    /    白点 0')
            self.status.set('已读取校准。请检查采样点和密度曲线，再选择正像原稿。' if self.scan else '校准已载入，可直接选择原稿。')
        else:
            self.scantitle.set('请完成手动定位');self.metric.set('相对密度 D   /   透明稿 K 值')
        self.graph();self.refresh()
    def manual_start(self):
        if not self.scan:return mb.showinfo('手动定位','请先导入实晒扫描稿。')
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
            except Exception as exc:self.points=[];mb.showwarning('请重新定位',str(exc))
        self.refresh()
    def hover(self,e):
        if self.busy or self.points is not None or self.mode!='scan' or self.xy is None:return
        if self.profile.coarse:
            d=np.linalg.norm(self.xy*self.scale+[self.x-e.x,self.y-e.y],axis=1);i=int(d.argmin())
            if d.min()<22:self.status.set(f'{"CMYK"[i//21]} {100-i%21*5}%    /    扫描 Y {self.profile.channels[i//21,20-i%21]:.4f}')
            return
        d=np.linalg.norm(self.xy*self.scale+[self.x-e.x,self.y-e.y],axis=1);i=100-int(d.argmin())
        if d.min()<18:self.status.set(f'K {i}%     ·     相对密度 {self.profile.d[i]:.4f}     ·     扫描 Y {self.profile.raw[i]:.5f}     ·     拟合 Y {self.profile.fit[i]:.5f}')
    def save(self):
        if not self.profile:return mb.showinfo('保存校准','需要先识别一张实晒扫描件。')
        path=fd.asksaveasfilename(defaultextension='.json',filetypes=[('蓝晒校准','*.json')],initialfile=self.records[self.record_index].filename() if self.record_index>=0 else '蓝晒校准.json')
        if path:self.profile.save(path);self.status.set('已保存校准文件。')
    def load(self):
        paths=fd.askopenfilenames(title='载入照片或已保存的校准，可多选',filetypes=[('校准和实晒色靶','*.json *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.pdf'),('校准文件','*.json')])
        if paths:self.import_records(paths)
    def table(self,group=None,k=None):
        if not self.profile:return mb.showinfo('数据修点','请先导入并完成校准。')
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
        if status=='已排除':
            for sign in [-1,1]:
                self.canvas.create_line(x-5,y-sign*5,x+5,y+sign*5,width=3,fill='#fa3546')
        elif status=='手动值':
            self.canvas.create_rectangle(x-5,y-5,x+5,y+5,fill='#009668',outline='white')
    def graph(self):
        c=self.plot;c.delete('all');w=c.winfo_width()-16;h=c.winfo_height()-21
        if h<15 or w<50:return
        p=self.profile
        for j in range(5):c.create_line(12,6+(h-6)*j/4,w,6+(h-6)*j/4,fill='#dce6ee')
        for i in [0,25,50,75,100]:c.create_text(13+(w-13)*i/100,h+10,text=f'{i}%',font=(FONT,8),fill=MUTED)
        if not p:c.create_text(w/2,h/2,text='导入后显示实测点与拟合曲线',fill=MUTED);return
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
            self.status.set(name+'   ·   '+('按感知明度 L* 映射到实晒范围' if nxt==PERCEPTUAL else '按线性亮度映射，保留黑点补偿')+'   ·   自动反相')
        if self.files and nxt not in self.previews:
            # Keep the old selection if decoding the new preview fails.
            self.intent_name.set('相对比色' if self.intent==RELATIVE else '可感知')
            path=self.files[0]
            self.run('正在更新'+name+'预览…',lambda:first(path,1500,nxt),apply)
        else:
            apply(self.previews.get(nxt,self.current))
    def add(self):
        files=fd.askopenfilenames(title='选择正常正像原稿，可多选',filetypes=TYPES)
        if not files:return
        def done(im):
            for v in self.tones:v.set(0)
            self.previews={self.intent:im};self.files=files;self.current=im;self.docname.set(f'{len(files)} 份   /   '+Path(files[0]).name[:24])
            self.status.set('预览为第一份的第一页，导出时会处理全部文件和页面。')
            self.switch('plate' if self.profile else 'doc')
        self.run('正在生成原稿预览…',lambda:first(files[0],1500,self.intent),done)
    def switch(self,mode):
        if mode!='scan' and self.current is None:return self.add()
        if mode in ('plate','proof','light') and self.profile is None:return mb.showinfo('需要校准','请先导入扫描稿或载入校准。')
        self.mode=mode;self.points=None;self.refresh()
    def refresh(self):
        p=self.profile
        if self.mode=='scan':
            self.title.set('色阶定位' if self.scan else ('校准色带' if p else '扫描示例'))
            self.pic=self.scan if self.scan else self.demo
            self.help.set('核对圆点是否在色块中心。点击圆点修正，橙点待查，红叉已排除。' if self.scan else '点击示例，导入实晒稿。手机拍摄可使用右侧「手机白场」。')
            if p and p.channels is not None:self.help.set('核对四色各行的位置和方向，确认后点「四色增密」生成试配方。')
            if p and not self.scan:
                self.pic=Image.fromarray(np.repeat(p.rgb[::-1].astype('uint8')[None,:,:],18,axis=0)).resize((1212,216),Image.Resampling.NEAREST)
                self.help.set('已保存的实测色带，左端 K100，右端 K0。')
            if self.points is not None:
                n=len(self.points)
                self.help.set('请点选 '+['K100（第一行首格）','K91（第一行末格）','K10（第十行首格）','K1（第十行末格）','K0（页脚单独一格）'][n]+' 中心    ·    右键撤销，Esc 退出')
                self.title.set(f'定位 {n+1} / 5')
        elif self.mode=='doc':
            self.title.set('原稿');self.pic=adjust_tones(self.current,*self.tone_values());self.help.set('正像原稿    /    第 1 页')
        elif self.current and p:
            if self.mode in ('proof','light'):
                light=self.mode=='light'
                self.pic=softproof(adjust_tones(self.current,*self.tone_values()),p,self.mirror.get(),self.intent,light)
                self.title.set('灯下估样' if light else '蓝晒估样')
                note='均匀光线下的阶调目标'
                if light:
                    note='估计灯光及补正残差   /   '+self.lamp_text()
                    if not (p.radial or (p.valid and p.correct)):note='无可靠灯光数据，当前显示均匀估样'
                self.help.set(self.intent_name.get()+'   /   '+note)
            else:
                k=plate(adjust_tones(self.current,*self.tone_values()),p,self.mirror.get(),self.intent)
                self.pic=p.color(k).convert('RGB') if p.recipe else ImageOps.invert(k);self.title.set(p.mode_name+' 负片')
                self.help.set(self.intent_name.get()+'   /   已反相    /    '+('已水平镜像' if self.mirror.get() else '未镜像')+'    /    打印时请勿再次反相。')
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
        if not self.profile or self.points is not None:return mb.showinfo('需要校准','请先完成色阶定位，或载入校准。')
        if not self.files:return self.add()
        src=self.records[self.record_index].name if self.record_index>=0 else '当前校准'
        if not mb.askokcancel('核对校准',f'当前校准  {src}\n共 {len(self.files)} 份原稿，待复核色块 {self.profile.bad.sum()} 格。\n请确认采样位置正确，打印设置与实晒色阶一致。\n{self.lamp_text()}。\n转换意图为{self.intent_name.get()}，将导出已反相的{self.profile.mode_name}负片，{self.recipe_text()}。'+('已镜像。' if self.mirror.get() else '不镜像。')):return
        folder=fd.askdirectory(title='选择印版输出文件夹')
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
                try:made+=export(src,*args,lambda s:self.q.put(('progress','正在制版    /    '+s)),intent=intent,tones=tones,paper=paper)
                except Exception as e:errors.append(Path(src).name+'   '+str(e))
            return made,errors
        def done(result):
            made,errors=result;msg=f'已输出 {len(made)} 个文件至 {folder}'
            self.status.set(msg)
            if errors:mb.showwarning('部分文件未完成',msg+'\n'+'\n'.join(errors[:6]))
            else:mb.showinfo('制版完成',msg+'\n\n打印时请保持原尺寸，关闭二次反相和自动增强。')
        self.run('开始制版…',work,done)
def enable_native_dpi():
    # Declare system DPI awareness before the first Tk window is created.
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()

def start():
    r=tk.Tk()
    r.report_callback_exception=lambda ty,v,t:mb.showerror('操作未完成',str(v))
    launcher=Launcher(r,App,False);r.mainloop()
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
        sw=StackWindow(tk.Toplevel(r),False,lambda:None)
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
