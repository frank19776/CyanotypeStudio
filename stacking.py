# SPDX-License-Identifier: CC-BY-SA-3.0
"""K-only local stacking from one-, two- and three-film cyanotype wedges."""
from pathlib import Path
from dataclasses import dataclass
import os
import tempfile

import numpy as np
from PIL import ImageFilter
from core import Writer, plate, pages, adjust_tones, RELATIVE

MM = 72 / 25.4


@dataclass(frozen=True)
class StackOptions:
    knee: int = 70
    strength: int = 100
    sharpen: bool = False
    mirror: bool = False
    intent: int = RELATIVE
    dpi: int = 300
    paper: str = 'A4'
    tones: tuple = (0, 0)
    output: object = None


def validate(profiles, en=False):
    if len(profiles) not in (2, 3) or any(p is None for p in profiles):
        raise ValueError('Load one- and two-film prints first.' if en else '请先导入不叠和加叠一张的实晒稿。')
    for i,p in enumerate(profiles):
        if p.coarse or p.verified or p.recipe is not None:
            raise ValueError('Use 101-step K-only profiles.' if en else '请使用 101 档纯 K 校准，不能使用四色试配或混合靶。')
        if i and p.white <= profiles[i-1].white:
            raise ValueError((f'Film {i+1} shows no K100 gain. Check order, exposure and scan settings.'
                              if en else f'第 {i+1} 层未测到 K100 提白增益。请检查顺序、曝光和扫描设置，或移除可选第三层。'))


def mask_tables(profiles, opts, en=False):
    """Only equal-coverage stacks are measured. Estimate unequal coverage locally.

    Treat the extra clear films as a nuisance offset, using K0 for each stack.
    At each base K, interpolate a target in print Y between the baseline and
    the measured envelope. Fill layer 2 first, then 3. Invert the base wedge
    for fractional coverage, and enforce a nondecreasing mask.
    """
    validate(profiles,en)
    if not 0 <= opts.knee < 100 or not 0 <= opts.strength <= 100:
        raise ValueError('Invalid mask controls')
    k=np.linspace(0,100,256)
    curves=np.array([np.interp(k,np.arange(101),p.fit) for p in profiles])
    base=curves[0]
    rel=(base-base[0])/(base[-1]-base[0])
    # Estimate the no-ink response of the extra carriers at the same base K.
    floor=base+(curves[-1,0]-base[0])*(1-rel)
    corrected=curves+(curves[-1:,0:1]-curves[:,0:1])*(1-rel)
    envelope=np.maximum.accumulate(corrected,axis=0)
    t=np.clip((k-opts.knee)/(100-opts.knee),0,1)
    blend=t*t*(3-2*t)*opts.strength/100
    # Extend the white endpoint only where the measured stack has headroom.
    target=floor+blend*np.minimum(envelope[-1]-floor,
                                  rel*(envelope[-1,-1]-floor[-1]))
    tables=[]
    # Stabilize the inverse near flat sections, where tiny Y changes could
    # otherwise create visible steps at the edge of a mask.
    response=.90*rel+.10*k/100
    x,indices=np.unique(response,return_index=True)
    for low,high in zip(envelope,envelope[1:]):
        gain=high-low
        fraction=np.divide(target-low,gain,out=np.zeros_like(gain),where=gain>1e-8).clip(0,1)
        ink=np.interp(response*fraction,x,indices)
        ink=np.convolve(np.pad(ink,2,mode='edge'),np.array([1,4,6,4,1])/16,mode='valid')
        if tables:
            ink=np.minimum(ink,tables[-1])
        ink=np.minimum(np.arange(256),np.maximum.accumulate(ink))
        ink[k<=opts.knee]=0
        if opts.strength==100:ink[-1]=255
        tables.append(np.rint(ink).astype(np.uint8).tolist())
    return tables


def make_base(im,p,opts):
    im=adjust_tones(im,*opts.tones)
    if opts.sharpen:
        im=im.filter(ImageFilter.UnsharpMask(radius=1.0,percent=35,threshold=3))
    return plate(im,p,opts.mirror,opts.intent)


def layout(size,paper):
    w,h=size
    if min(w,h)<=0:raise ValueError('Invalid page size')
    border=15*MM
    if paper=='A4':
        pw,ph=(297*MM,210*MM) if w>h else (210*MM,297*MM)
        scale=min(1,(pw-2*border)/w,(ph-2*border)/h)
        w,h=w*scale,h*scale
    else:
        pw,ph=w+2*border,h+2*border
        if min(pw,ph)<84*MM:
            pw=max(pw,84*MM);ph=max(ph,84*MM)
    return (pw,ph),((pw-w)/2,(ph-h)/2,w,h)


def marks(sheet,page,layer,total):
    """Vector marks remain in physical sheet coordinates even for mirrored film."""
    w,h=(v/MM for v in sheet)
    cmd=['q',f'{MM:.8f} 0 0 {MM:.8f} 0 0 cm','0 0 0 1 K 0 0 0 1 k 0.15 w']
    for x,y in [(10,h-10),(w-10,h-10),(10,10),(w-10,10)]:
        cmd.extend([f'q 1 0 0 1 {x:.5f} {y:.5f} cm',
                    '-3.5 0 m 3.5 0 l 0 -3.5 m 0 3.5 l S'])
        r=1.55+.42*(layer-1)
        c=.55228475*r
        cmd.append(f'{r} 0 m {r} {c} {c} {r} 0 {r} c {-c} {r} {-r} {c} {-r} 0 c '
                   f'{-r} {-c} {-c} {-r} 0 {-r} c {c} {-r} {r} {-c} {r} 0 c S Q')
    # Only the upper-left corner has a triangle. Small, separate layer ticks
    # remain readable when all films are stacked.
    cmd.append(f'16 {h-12} m 18 {h-8} l 20 {h-12} l h f')
    cmd.append(f'{22+layer*3} {h-11.5} 1.6 3 re f')
    label='BASE' if layer==1 else f'MASK {layer-1}'
    cmd.append(f'BT /F1 2.65 Tf 16 9 Td (P{page:03d}    {layer}/{total}    {label}) Tj ET')
    cmd.append(f'BT /F1 2.4 Tf {w-34} {h-11} Td (100%   /   K) Tj ET')
    cmd.append(f'{w-37} 10 m {w-17} 10 l {w-37} 8.5 m {w-37} 11.5 l {w-17} 8.5 m {w-17} 11.5 l S')
    cmd.append(f'BT /F1 2.1 Tf {w-31} 11.5 Td (20 mm) Tj ET Q')
    return ('\n'.join(cmd)+'\n').encode('ascii')


def stack_pdf(sources,destination,profiles,opts,report=lambda msg:None,en=False):
    tables=mask_tables(profiles,opts,en)
    dest=Path(destination)
    if any(Path(s).resolve()==dest.resolve() for s in sources):
        raise ValueError('Choose a different output file.' if en else '请勿覆盖原稿。')
    tmp=tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix='.part')
    count=0
    try:
        with tmp:
            writer=Writer(tmp)
            if opts.output:
                from paper import Imposer
                job=Imposer(writer,opts.output,True)
            for src in sources:
                for im,size in pages(src,opts.dpi,intent=opts.intent):
                    count+=1
                    sheet,rect=layout(size,opts.paper)
                    base=make_base(im,profiles[0],opts)
                    for j,table in enumerate([None]+tables,1):
                        report(f'{Path(src).name}    ·    P{count:03d}    ·    {j}/{len(profiles)}')
                        film=base if table is None else base.point(table)
                        if opts.output:job.add(film,size,count,j,len(profiles))
                        else:writer.page(film,sheet,rect,marks(sheet,count,j,len(profiles)))
            if opts.output:job.flush()
            writer.finish()
        os.replace(tmp.name,dest)
        return len(writer.ids)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
