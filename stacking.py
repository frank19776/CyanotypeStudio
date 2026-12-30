# SPDX-License-Identifier: CC-BY-SA-3.0
"""K-only local stacking from one-, two- and three-film cyanotype wedges."""
from pathlib import Path
from copy import copy
from dataclasses import dataclass
import os
import tempfile

import numpy as np
from PIL import Image, ImageFilter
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
    max_density: int | None = None


def validate(profiles, en=False):
    if len(profiles) not in (2, 3) or any(p is None for p in profiles):
        raise ValueError('Load one- and two-film prints first.' if en else '请先导入不叠和加叠一张的实晒稿。')
    for i,p in enumerate(profiles):
        if p.coarse or p.verified or p.recipe is not None:
            raise ValueError('Use 101-step K-only profiles.' if en else '请使用 101 档纯 K 校准，不能使用四色试配或混合靶。')
        if i and p.white <= profiles[i-1].white:
            raise ValueError((f'Film {i+1} shows no K100 gain. Check order, exposure and scan settings.'
                              if en else f'第 {i+1} 层未测到 K100 提白增益。请检查顺序、曝光和扫描设置，或移除可选第三层。'))


@dataclass
class StackCurve:
    axis: np.ndarray
    light: np.ndarray
    inks: np.ndarray
    profile: object

    def separate(self, index, layer):
        return Image.fromarray(self.inks[layer][np.asarray(index)])


def combined_curve(profiles, limit, en=False, knee=70):
    """One inverse curve, with the full stack assigned to equivalent K=limit.

    The first span follows the single-film wedge to Start K. Each later
    span brings in one mask, ending on a measured equal-ink stack. In a
    three-film job the second film catches up halfway from Start K to K100.
    The unmeasured mixed-ink response is estimated in log Y, anchored at
    both measured joins. The cap changes the equivalent-K calibration, never
    the available white or the number of films.
    """
    validate(profiles,en)
    if not isinstance(limit,(int,np.integer)) or not 100 <= limit <= 200:
        raise ValueError('Use 100–200%.' if en else '等效密度上限应在 100%～200% 之间。')
    if not isinstance(knee,(int,np.integer)) or not 0 <= knee < 100:
        raise ValueError('Invalid Start K' if en else '起始 K 应在 0%～99% 之间。')
    n=len(profiles)
    # Full-ink anchors on the common scale, e.g. 100, 125, 150.
    scale=np.linspace(1,limit/100,n)
    seams=np.linspace(knee,100,n)
    stops=seams*scale
    grid=np.arange(101)
    targets=np.array([np.interp(k,grid,q.fit) for k,q in zip(seams,profiles)])
    if n==3 and not targets[0]<targets[1]<targets[2]:
        # Crossing wedges cannot support a local reversal in the inverse.
        targets[1]=np.exp(np.mean(np.log(np.maximum(targets[[0,2]],1e-7))))
    p=copy(profiles[0])
    p.white=profiles[-1].white
    axis=np.linspace(0,knee,round(knee*2.55)+1)
    light=np.interp(axis,grid,p.fit)
    inks=np.zeros((n,len(axis)))
    inks[0]=axis
    for j in range(1,n):
        # Sample each span before quantizing individual films. Earlier
        # layers rise together and the incoming layer starts clear.
        t=np.linspace(0,1,256)
        x=stops[j-1]+(stops[j]-stops[j-1])*t
        layer=np.zeros((n,len(t)))
        layer[:j]=seams[j-1]+(seams[j]-seams[j-1])*t
        layer[j]=seams[j]*t
        response=np.log(np.maximum(np.interp(x/scale[j],grid,profiles[j].fit),1e-7))
        span=response[-1]-response[0]
        # A saturated upper wedge has little usable shape information.
        confidence=.98*min(1.,span/.03)
        f=(1-confidence)*t+confidence*(response-response[0])/max(span,1e-12)
        lo,hi=targets[j-1:j+1]
        segment=np.exp(np.log(lo)+f*np.log(hi/lo))
        segment[-1]=hi
        axis=np.r_[axis,x[1:]]
        light=np.r_[light,segment[1:]]
        inks=np.c_[inks,layer[:,1:]]
    axis[-1]=limit
    inks=np.rint(inks*255/100).clip(0,255).astype(np.uint8)
    levels,first,count=np.unique(light,return_index=True,return_counts=True)
    centers=first+(count-1)/2
    centers[0],centers[-1]=0,len(axis)-1
    p.lut=np.rint(np.interp(np.linspace(p.black,p.white,65536),levels,centers)).astype(np.int32)
    # Pool retained colours by measured light for a continuous positive proof.
    p.work=np.concatenate([q.work[q.kept] for q in profiles])
    p.proof_rgb=np.concatenate([q.proof_rgb[q.kept] for q in profiles])
    return StackCurve(axis,light,inks,p)


def mask_tables(profiles, opts, en=False):
    """Only equal-coverage stacks are measured. Estimate unequal coverage locally.

    Treat the extra clear films as a nuisance offset, using K0 for each stack.
    At each base K, interpolate a target in print Y between the baseline and
    the measured envelope. Fill layer 2 first, then 3. Invert the base wedge
    for fractional coverage, and enforce a nondecreasing mask.
    """
    validate(profiles,en)
    if opts.max_density is not None:
        raise ValueError('A combined curve must be separated before clipping base K.')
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
    curve=combined_curve(profiles,opts.max_density,en,opts.knee) if opts.max_density is not None else None
    tables=None if curve else mask_tables(profiles,opts,en)
    total=len(curve.inks) if curve else len(profiles)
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
                    base=make_base(im,curve.profile if curve else profiles[0],opts)
                    for j in range(1,total+1):
                        report(f'{Path(src).name}    ·    P{count:03d}    ·    {j}/{total}')
                        if curve:film=curve.separate(base,j-1)
                        else:film=base if j==1 else base.point(tables[j-2])
                        if opts.output:job.add(film,size,count,j,total)
                        else:writer.page(film,sheet,rect,marks(sheet,count,j,total))
            if opts.output:job.flush()
            writer.finish()
        os.replace(tmp.name,dest)
        return len(writer.ids)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
