# SPDX-License-Identifier: CC-BY-SA-3.0
"""Full-resolution positive cyanotype proofs, independent of film imposition."""
from pathlib import Path
import tempfile
import os
import numpy as np
from PIL import Image,ImageCms,ImageFilter
from core import lamp_map,pages,softproof,adjust_tones,proof_ramp,plate
from stacking import mask_tables,combined_curve


def stack_proof(im,profiles,opts,en=False,simulate=False):
    """Blend measured positive colour ramps according to local mask response."""
    curve=combined_curve(profiles,opts.max_density,en,opts.knee) if opts.max_density is not None else None
    im=adjust_tones(im,*opts.tones)
    if opts.sharpen:
        im=im.filter(ImageFilter.UnsharpMask(radius=1.,percent=35,threshold=3))
    p=curve.profile if curve else profiles[0]
    # Show the finished print. Neither film mirroring nor lamp pre-compensation
    # belongs in the uniform-light positive proof.
    import copy
    base=copy.copy(p)
    simulate=simulate and (p.radial or (p.valid and p.correct))
    if not simulate:
        base.strength=0
        base.spatial=False
    k=plate(im,base,simulate and opts.mirror,opts.intent)
    if simulate and opts.mirror:
        k=k.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if curve:
        r=(np.sqrt(curve.light)-np.sqrt(p.black))/(np.sqrt(p.white)-np.sqrt(p.black))
        rgb=proof_ramp(p)[np.rint(r.clip(0,1)*1023).astype(int)]
    else:
        rgb=local_ramp(profiles,opts,en)
    return render_stack(k,rgb,p,opts,simulate)


def local_ramp(profiles,opts,en):
    tables=mask_tables(profiles,opts,en)
    p=profiles[0]
    levels=np.linspace(0,100,256)
    ramps=[]
    for profile in profiles:
        y=np.interp(levels,np.arange(101),profile.fit)
        r=(np.sqrt(y)-np.sqrt(profile.black))/(np.sqrt(profile.white)-np.sqrt(profile.black))
        ramps.append(proof_ramp(profile)[np.rint(r.clip(0,1)*1023).astype(int)])
    rel=(np.interp(levels,np.arange(101),p.fit)-p.black)/(p.white-p.black)
    response=.90*rel+.10*levels/100
    rgb=ramps[0].copy()
    for table,measured in zip(tables,ramps[1:]):
        weight=response[table]/np.maximum(response,1e-9)
        rgb+=(measured-rgb)*weight[:,None]
    return rgb


def render_stack(k,rgb,p,opts,simulate):
    if not simulate:
        return Image.fromarray(np.rint(rgb).clip(0,255).astype('uint8')[np.asarray(k)])
    # Apply the lamp once, after stacking. Invert the predicted print luminance
    # to recover the corresponding colour on the combined positive ramp.
    from core import luminance
    lut=np.rint(rgb).clip(0,255).astype('uint8')
    y=np.maximum.accumulate(luminance(lut))
    axis,idx=np.unique(y,return_index=True)
    if len(axis)<2:return Image.fromarray(lut[np.asarray(k)])
    field=lamp_map(p,min(k.width,800),min(k.height,800))
    if opts.mirror:field=field[:,::-1]
    import cv2 as cv
    out=Image.new('RGB',k.size)
    xx=(np.arange(k.width,dtype=np.float32)+.5)*field.shape[1]/k.width-.5
    for start in range(0,k.height,256):
        end=min(start+256,k.height)
        yy=(np.arange(start,end,dtype=np.float32)+.5)*field.shape[0]/k.height-.5
        local=cv.remap(field,*np.meshgrid(xx,yy),cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        raw=y[np.asarray(k.crop((0,start,k.width,end)))]
        adjusted=y[-1]*(raw/y[-1])**local
        out.paste(Image.fromarray(lut[np.rint(np.interp(adjusted,axis,idx)).astype(np.intp)]),(0,start))
    return out


def export_proofs(paths,folder,profiles,opts,report,stack=False,en=False,simulate=False):
    icc=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    made=[]
    for src in paths:
        for i,(im,size) in enumerate(pages(src,opts.dpi,intent=opts.intent),1):
            report(f'{Path(src).name} · {i}')
            if stack:
                out=stack_proof(im,profiles,opts,en,simulate)
            else:
                im=adjust_tones(im,*opts.tones)
                out=Image.new('RGB',im.size)
                step=max(1,2000000//im.width)
                for y in range(0,im.height,step):
                    strip=im.crop((0,y,im.width,min(im.height,y+step)))
                    out.paste(softproof(strip,profiles[0],False,opts.intent),(0,y))
            tag=('Stack-Lamp' if simulate else 'Stack') if stack else 'Print'
            if stack and opts.max_density is not None:tag+=f'-EQ{opts.max_density}'
            base=Path(folder)/(Path(src).stem+f'-Cyanotype-{tag}-{i:03}')
            dest=Path(str(base)+'.png')
            j=1
            while dest.exists():
                j+=1
                dest=Path(str(base)+f'-{j}.png')
            tmp=tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix='.part')
            try:
                with tmp:
                    out.save(tmp,format='PNG',icc_profile=icc,dpi=(out.width*72/size[0],out.height*72/size[1]))
                os.replace(tmp.name,dest)
                made.append(dest)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
    return made
