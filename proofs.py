# SPDX-License-Identifier: CC-BY-SA-3.0
"""Full-resolution positive cyanotype proofs, independent of film imposition."""
from pathlib import Path
import tempfile
import os
import numpy as np
from PIL import Image,ImageCms,ImageFilter
from core import pages,softproof,adjust_tones,proof_ramp,plate
from stacking import mask_tables


def stack_proof(im,profiles,opts,en=False):
    """Blend measured positive colour ramps according to local mask response."""
    tables=mask_tables(profiles,opts,en)
    if opts.sharpen:
        im=im.filter(ImageFilter.UnsharpMask(radius=1.,percent=35,threshold=3))
    p=profiles[0]
    # Show the finished print. Neither film mirroring nor lamp pre-compensation
    # belongs in the uniform-light positive proof.
    import copy
    base=copy.copy(p)
    base.strength=0
    base.spatial=False
    k=plate(im,base,False,opts.intent)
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
    return Image.fromarray(np.rint(rgb).clip(0,255).astype('uint8')[np.asarray(k)])


def export_proofs(paths,folder,profiles,opts,report,stack=False,en=False):
    icc=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    made=[]
    for src in paths:
        for i,(im,size) in enumerate(pages(src,opts.dpi,intent=opts.intent),1):
            report(f'{Path(src).name} · {i}')
            im=adjust_tones(im,*opts.tones)
            if stack:
                out=stack_proof(im,profiles,opts,en)
            else:
                out=Image.new('RGB',im.size)
                step=max(1,2000000//im.width)
                for y in range(0,im.height,step):
                    strip=im.crop((0,y,im.width,min(im.height,y+step)))
                    out.paste(softproof(strip,profiles[0],False,opts.intent),(0,y))
            tag='Stack' if stack else 'Print'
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
