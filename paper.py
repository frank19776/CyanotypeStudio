# SPDX-License-Identifier: CC-BY-SA-3.0
"""Film layout in physical millimetres, converted to PDF points at the boundary."""
from dataclasses import dataclass
from pathlib import Path
from math import isfinite
import os
import tempfile

MM=72/25.4
SIZES={'A4':(210,297),'A5':(148,210),'A3':(297,420),'Letter':(215.9,279.4)}


@dataclass(frozen=True)
class Paper:
    kind: str='source'
    sheet: tuple=(210.,297.)
    edges: tuple=(0.,0.,0.,0.)
    mode: str='actual'
    value: float=100.
    margin: float=0.
    pairing: str='single'
    device: object=None
    en: bool=False

    def plan(self,size,stack=False):
        def bad(zh,en):
            raise ValueError(en if self.en else zh)
        w,h=[v/MM for v in size]
        if any(not isfinite(x) or x<=0 for x in (w,h,self.value,*self.sheet)) or not 0<=self.margin<=500:
            bad('请填写有效的纸张和图像尺寸。','Enter valid paper and image dimensions.')
        factor={'width':self.value/w,'height':self.value/h,'percent':self.value/100}.get(self.mode,1.)
        iw,ih=w*factor,h*factor
        if self.kind=='source':
            if self.pairing!='single' or self.mode=='fit':
                bad('请先选择固定纸张。','Select a fixed sheet size.')
            border=max(self.margin,15 if stack else 0)
            pw,ph=max(84 if stack else 0,iw+2*border),max(84 if stack else 0,ih+2*border)
        elif self.kind=='auto':
            pw,ph=(297.,210.) if w>h else (210.,297.)
        else:
            pw,ph=self.sheet
        if max(pw,ph)>5080 or min(pw,ph)<1:
            bad('纸张尺寸须在 1 至 5080 毫米之间。','Paper dimensions must be 1–5080 mm.')
        pair=self.pairing!='single'
        if pair:
            if any(abs(a-b)>.6 for a,b in zip(sorted((pw,ph)),(210,297))):
                bad('双联需要 A4 纸，请在打印首选项中选择 A4。','Two-up requires A4. Select A4 in printer preferences.')
            pw,ph=(210.,297.) if pw<ph else (297.,210.)
        horizontal=pair and pw>ph
        cw,ch=(pw/2,ph) if horizontal else (pw,ph/(2 if pair else 1))
        # Both cells use identical offsets even with asymmetric feed margins.
        edges=self.edges if self.kind=='driver' else (0.,)*4
        pad=tuple(max(0,e-6) if stack else e for e in edges)
        l,b,r,t=pad
        frame=(l,b,cw-l-r,ch-b-t)
        if stack and min(frame[2:])<84:
            bad('纸张太小，无法放置套准标记。','Not enough space for registration marks.')
        inset=15 if stack else 0
        left,bottom,right,top=[max(self.margin,v+inset) for v in pad]
        aw,ah=cw-left-right,ch-top-bottom
        if min(aw,ah)<1:bad('边距过大，没有可用空间。','Margins leave no printable area.')
        # Turn the image, never the physical page or registration frame.
        rotate=self.kind!='source' and min(aw/h,ah/w)>min(aw/w,ah/h)+1e-8
        if rotate:iw,ih=ih,iw
        if self.mode in ('fit','shrink'):
            f=min(aw/iw,ah/ih)
            if self.mode=='shrink':f=min(1.,f)
            iw,ih=iw*f,ih*f
        if iw>aw+.01 or ih>ah+.01:
            bad('图像超出可打印范围，请减小尺寸或选择适应可用区域。','Image exceeds printable area. Reduce size or select Fit.')
        rect=(left+(aw-iw)/2,bottom+(ah-ih)/2,iw,ih)
        origins=[(0.,0.)]
        if pair:origins=[(0.,0.),(cw,0.)] if horizontal else [(0.,ch),(0.,0.)]
        return Plan((pw,ph),frame,rect,rotate,origins,edges)


@dataclass
class Plan:
    sheet: tuple
    frame: tuple
    rect: tuple
    rotate: bool
    origins: list
    edges: tuple

    @property
    def image(self):
        return self.rect[2:][::-1] if self.rotate else self.rect[2:]

    def cut(self):
        if len(self.origins)==1:return b''
        w,h=self.sheet
        l,b,r,t=self.edges
        if w>h:
            coords=(w/2,b+1,w/2,h-t-1)
        else:
            coords=(l+1,h/2,w-r-1,h/2)
        x,y,u,v=[n*MM for n in coords]
        return f'q 0 0 0 0.5 K 0.25 w [4 4] 0 d {x} {y} m {u} {v} l S Q\n'.encode()


class Imposer:
    def __init__(self,writer,paper,stack=False):
        self.writer=writer
        self.paper=paper
        self.stack=stack
        self.pending=[]

    def add(self,film,size,page=1,layer=1,total=1):
        plan=self.paper.plan(size,self.stack)
        for _ in range(2 if self.paper.pairing=='repeat' and not self.stack else 1):
            ox,oy=plan.origins[len(self.pending)]
            x,y,w,h=plan.rect
            x+=ox
            y+=oy
            matrix=(0,h,-w,0,x+w,y) if plan.rotate else (w,0,0,h,x,y)
            overlay=plan.cut() if not self.pending else b''
            if self.stack:
                from stacking import marks
                a,b,fw,fh=plan.frame
                overlay+=f'q 1 0 0 1 {(ox+a)*MM} {(oy+b)*MM} cm\n'.encode()
                overlay+=marks((fw*MM,fh*MM),page,layer,total)+b'Q\n'
            self.pending.append((film,tuple(v*MM for v in matrix),overlay))
            self.sheet=tuple(v*MM for v in plan.sheet)
            if len(self.pending)==len(plan.origins):self.flush()

    def flush(self):
        if self.pending:
            self.writer.composite(self.sheet,self.pending)
            self.pending=[]


def pair_pdf(sources,dest,profile,dpi,mirror,intent,tones,paper,report):
    from core import Writer,pages,adjust_tones,plate
    dest=Path(dest)
    if any(Path(f).resolve()==dest.resolve() for f in sources):
        raise ValueError('Choose another destination.' if paper.en else '请勿覆盖原稿。')
    tmp=tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix='.part')
    try:
        with tmp:
            writer=Writer(tmp)
            job=Imposer(writer,paper)
            for src in sources:
                for n,(im,size) in enumerate(pages(src,dpi,intent=intent),1):
                    report(f'{Path(src).name} · {n}')
                    job.add(profile.color(plate(adjust_tones(im,*tones),profile,mirror,intent)),size)
            job.flush()
            writer.finish()
        os.replace(tmp.name,dest)
        return [dest]
    finally:
        Path(tmp.name).unlink(missing_ok=True)
