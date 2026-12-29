# SPDX-License-Identifier: CC-BY-SA-3.0
"""Independent, image-derived calibration records."""
from pathlib import Path
from dataclasses import dataclass
import io, json
import numpy as np
from PIL import Image
from core import first,load_profile,set_lamp
from mixed import read_target
from phone import photo

def suggested_light(p):
    """Conservative starting strength, not a measurement of actual UV irradiance."""
    if not p.valid or not p.correct or p.coarse or p.ref<.10:return 0
    x,y=np.meshgrid((20.15+19.65*np.arange(10))/105-1,(16.825+11.35*np.arange(11))/74-1)
    pred=np.stack([np.ones_like(x),x,y,x*x,x*y,y*y],axis=-1)@p.lamp_coeff
    low,high=np.percentile(pred,[5,95])
    spread=(high-low)/p.ref
    if spread<.08 or low<=0:return 0
    reliability=1-np.var(pred-p.field)/max(1e-9,np.var(p.field))
    if reliability<.55 or p.bad.sum()>35:return 0
    return int(5*round(np.clip((spread-.05)*reliability*100,0,50)/5))

def from_image(p,name,white='',manual=False,warning=''):
    p.source=Path(name).name
    p.white_source=Path(white).name if white else ''
    p.manual=bool(manual)
    p.warning=warning
    p.auto_strength=0 if warning else suggested_light(p)
    set_lamp(p,p.auto_strength)
    return p

def kind(p):
    if p is None:return 'Unaligned'
    if p.verified:return 'Mix'
    if p.coarse:return 'CMYK'
    if p.channels is not None:return 'CMYK + K'
    return 'K only'

@dataclass
class Record:
    name: str
    profile: object
    xy: object=None
    encoded: bytes=None
    white: str=''
    warning: str=''
    def scan(self):
        if self.encoded is None:return None
        with Image.open(io.BytesIO(self.encoded)) as im:return im.convert('RGB')
    def title(self):
        return kind(self.profile)+' · '+self.name
    def filename(self):
        return Path(self.name).stem[:100]+'-profile.json'

def encode(im):
    stream=io.BytesIO()
    im.save(stream,format='PNG',compress_level=1)
    return stream.getvalue()

def collect(paths,white=None,report=lambda s:None):
    records=[];errors=[];fallback=None
    for i,src in enumerate(paths):
        name=Path(src).name
        report(f'Reading {i+1} / {len(paths)}    ·    {name}')
        try:
            if Path(src).suffix.lower()=='.json' and not white:
                p=load_profile(src)
                records.append(Record(name,p,warning=p.warning))
                continue
            if white:
                im,warn=photo(src,white)
            else:im,warn=first(src,3400),''
            try:p,xy=read_target(im)
            except Exception:
                if len(paths)==1:fallback=Record(name,None,None,encode(im),Path(white).name if white else '',warn)
                raise
            from_image(p,name,white,warning=warn)
            records.append(Record(name,p,xy,encode(im),p.white_source,warn))
        except Exception as exc:errors.append(name+'  ·  '+str(exc))
    return records,errors,fallback

def save_records(records,folder):
    made=[]
    for entry in records:
        if not entry.profile:continue
        f=Path(folder)/entry.filename()
        n=1
        while True:
            path=f if n==1 else f.with_name(f.stem+f'-{n}.json')
            try:
                with path.open('x',encoding='utf8') as out:out.write(entry.profile.as_json())
            except FileExistsError:n+=1;continue
            made.append(path);break
    return made
