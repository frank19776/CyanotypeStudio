# SPDX-License-Identifier: CC-BY-SA-3.0
from pathlib import Path
import numpy as np, cv2 as cv
from PIL import Image, ImageOps, ImageCms
import pypdfium2 as pdfium
import io, os, zlib, json, csv, tempfile
BASE=Path(__file__).resolve().parent
if not (BASE/'reference.png').exists(): BASE=BASE.parent
cv.setNumThreads(3)
S=np.arange(256,dtype=np.float32)/255
LIN=np.where(S<=.04045,S/12.92,((S+.055)/1.055)**2.4)
def luminance(a):
    return LIN[a[...,0]]*.22249+LIN[a[...,1]]*.71689+LIN[a[...,2]]*.06062
RELATIVE = ImageCms.Intent.RELATIVE_COLORIMETRIC
PERCEPTUAL = ImageCms.Intent.PERCEPTUAL

def map_lightness(y, black, white):
    """Compress CIE L* between measured endpoints relative to the print white."""
    # L* / 100 for source Y and for the darkest available print tone.
    def lightness(v):
        return np.where(v > (6/29)**3, 1.16*np.cbrt(v)-.16, v*(29/3)**3/100)
    floor = np.clip(black/white, 0., 1.)
    low = float(lightness(floor))
    level = low + (1-low)*lightness(np.clip(y,0.,1.))
    target = np.where(level > .08, ((level+.16)/1.16)**3, level*100/(29/3)**3)
    return np.clip((target-floor)/(1-floor),0.,1.)

def to8(im):
    """Scale 12/16/32-bit and floating-point images down to 8-bit without clipping."""
    if im.mode not in ('I;16','I;16L','I;16B','I;16N','I','F'): return im
    a=np.asarray(im)
    bits,signed=16,False
    tags=getattr(im,'tag_v2',None)
    if tags is not None:
        b=tags.get(258);b=(b,) if isinstance(b,int) else (b or ())
        if b and len(set(b))==1 and 1<=b[0]<=32: bits=int(b[0])
        sf=tags.get(339);sf=(sf,) if isinstance(sf,int) else (sf or ())
        signed=bool(sf) and sf[0]==2
    if im.mode=='F':
        lo,span=float(a.min()),float(a.max())-float(a.min())
        span=span or 1.
    else:
        lo=-float(1<<(bits-1)) if signed else 0.
        span=float((1<<bits)-1)
    out=np.empty(a.shape,np.uint8)
    step=max(1,8000000//max(1,a.shape[1]))
    for y in range(0,a.shape[0],step):
        out[y:y+step]=np.clip(np.rint((a[y:y+step].astype(np.float32)-lo)*(255./span)),0,255).astype(np.uint8)
    new=Image.fromarray(out,'L')
    if 'icc_profile' in im.info: new.info['icc_profile']=im.info['icc_profile']
    return new
def srgb(im,intent=RELATIVE):
    im=to8(im)
    alpha=im.convert('RGBA').getchannel('A') if 'A' in im.getbands() or 'transparency' in im.info else None
    icc=im.info.get('icc_profile')
    if im.mode not in ('RGB','CMYK','L','LAB'): im=im.convert('L' if im.mode=='LA' else 'RGB')
    if icc:
        try:
            im=ImageCms.profileToProfile(im,ImageCms.ImageCmsProfile(io.BytesIO(icc)),ImageCms.createProfile('sRGB'),outputMode='RGB',renderingIntent=intent,flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
        except Exception as e: raise ValueError('Embedded ICC conversion failed. Convert to sRGB first.') from e
    else: im=im.convert('RGB')
    if alpha is not None: im.paste('white',mask=ImageOps.invert(alpha))
    return im
def pages(path,dpi=300,preview=0,intent=RELATIVE):
    if Path(path).suffix.lower()=='.pdf':
        doc=pdfium.PdfDocument(str(path))
        try:
            for i in range(len(doc)):
                pg=doc[i]
                try:
                    w,h=pg.get_size()
                    sc=preview/max(w,h) if preview else dpi/72
                    if w*h*sc*sc>115e6: raise ValueError('Page too large. Reduce the output resolution.')
                    bm=pg.render(scale=sc)
                    try: im=bm.to_pil().convert('RGB').copy()
                    finally: bm.close()
                finally: pg.close()
                yield im,(w,h)
        finally: doc.close()
    else:
        with Image.open(path) as img:
            for n in range(getattr(img,'n_frames',1) if img.format=='TIFF' else 1):
                img.seek(n)
                if img.width*img.height>115e6: raise ValueError('Image exceeds 115 megapixels. Resize it first.')
                dx,dy=img.info.get('dpi',(dpi,dpi))
                if min(dx,dy)<10: dx=dy=dpi
                if img.getexif().get(274,1)>=5: dx,dy=dy,dx
                im=ImageOps.exif_transpose(img)
                size=(im.width*72/dx,im.height*72/dy)
                if preview: im.thumbnail((preview,preview))
                yield srgb(im,intent),size
def first(path,limit,intent=RELATIVE):
    g=pages(path,preview=limit,intent=intent)
    try: return next(g)[0]
    finally:g.close()
P=np.array([[20.15+i%10*19.65,22.5+i//10*11.35] for i in range(101)],np.float32)
corners=[0,9,90,99]
def proj(H,pts=P):
    return cv.perspectiveTransform(np.float32(pts).reshape(1,-1,2),np.float64(H))[0]
def manual(coords):
    return cv.getPerspectiveTransform(P[corners],np.float32(coords[:4]))
def candidates(a):
    h,w=a.shape
    for flip in (False,True):
        for r in range(4):
            q=np.roll(np.float32([[0,0],[w,0],[w,h],[0,h]]),r,axis=0)
            if flip:q=q[[1,0,3,2]]
            for height in [148,297]:
                yield cv.getPerspectiveTransform(np.float32([[0,148-height],[210,148-height],[210,148],[0,148]]),q)
    ref=np.asarray(Image.open(BASE/'reference.png').convert('L'))
    sift=cv.SIFT_create(nfeatures=5600,contrastThreshold=.024)
    kp,d=sift.detectAndCompute(ref,None)
    matcher=cv.FlannBasedMatcher(dict(algorithm=1,trees=4),dict(checks=56))
    for flip in (False,True):
        g=cv.flip(a,1) if flip else a
        g=cv.normalize(255-g,None,0,255,cv.NORM_MINMAX)
        kp2,d2=sift.detectAndCompute(g,None)
        if d2 is None or len(d2)<12: continue
        good=[m for m,n in matcher.knnMatch(d,d2,k=2) if m.distance<.77*n.distance]
        if len(good)<10: continue
        src=np.float32([kp[m.queryIdx].pt for m in good])/7
        dst=np.float32([kp2[m.trainIdx].pt for m in good])
        if flip:dst[:,0]=w-1-dst[:,0]
        H,mask=cv.estimateAffine2D(src,dst,ransacReprojThreshold=4,maxIters=6000)
        if H is not None and mask.sum()>=8: yield np.vstack([H,[0,0,1]])
        H,mask=cv.findHomography(src,dst,cv.RANSAC,4)
        if H is not None and mask.sum()>=12 and np.ptp(src[mask.ravel()>0],axis=0).min()>58:yield H
def score(gray,H):
    h,w=gray.shape
    q=proj(H)
    if not np.isfinite(q).all() or q.min()<0 or q[:,0].max()>=w or q[:,1].max()>=h:return -1
    sx=np.linalg.norm(q[0]-q[9])/177
    sy=np.linalg.norm(q[0]-q[90])/102
    if sx<1 or not .65<sx/sy<1.55:return -1
    def at(x,y):
        p=proj(H,P+[x,y])
        return cv.remap(gray,p[:,0].copy().reshape(-1,1),p[:,1].copy().reshape(-1,1),cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).ravel().astype(float)
    mid=np.mean([at(x,y) for x in [-3,0,3] for y in [-2.8,0,2.8]],axis=0)
    back=np.mean([at(6.2,0),at(-6.1,0),at(0,5.65),at(0,-5.65)],axis=0)
    dif=mid[:50]-back[:50]
    span=np.median(mid[:12])-np.median(mid[-12:])
    if span<12 or np.median(dif)<5:return -1
    return np.mean(np.clip(dif,-span,span))/span+.5*np.mean(dif>span*.14)-np.std(np.diff(mid))/span
def detect(im):
    g=cv.cvtColor(np.asarray(im),cv.COLOR_RGB2GRAY)
    sc=min(1,1940/max(g.shape))
    a=cv.resize(g,None,fx=sc,fy=sc,interpolation=cv.INTER_AREA)
    a=cv.GaussianBlur(a,(3,3),.65)
    best=-1; out=None
    for H in candidates(a):
        s=score(a,H)
        if s>best:best=s;out=H
    if best<.21:return None
    H=np.diag([1/sc,1/sc,1])@out
    try:return refine(im,H)
    except (cv.error,np.linalg.LinAlgError):return H

def refine(im,H):
    src=cv.cvtColor(np.asarray(im),cv.COLOR_RGB2GRAY)
    # Refine the extrapolated lower rows with small targets on the printed numerals.
    ref=np.asarray(Image.open(BASE/'reference.png').convert('L'))
    M=np.diag([7.,7.,1.])@np.linalg.inv(H)
    g=255-cv.warpPerspective(src,M,(1470,1036))
    def high(x):
        x=x.astype(np.float32)
        return cv.GaussianBlur(x,(3,3),.7)-cv.GaussianBlur(x,(0,0),3.)
    a,b=high(ref),high(g)
    pairs=[]
    for i,(px,py) in enumerate(P):
        x=int((px-9)*7);y=int(py*7)
        t=a[y-13:y+14,x-23:x+22]
        box=b[y-36:y+37,x-68:x+67]
        m=cv.matchTemplate(box,t,cv.TM_CCOEFF_NORMED)
        _,s,_,(dx,dy)=cv.minMaxLoc(m)
        if s>.46:pairs.append([x,y,dx-45,dy-23,s])
    if len(pairs)<15:return H
    pts=np.float32(pairs)
    A,mask=cv.findHomography(pts[:,:2],pts[:,:2]+pts[:,2:4],cv.RANSAC,5)
    if A is None or mask.sum()<15 or np.ptp(pts[mask.ravel()>0,1])<535:return H

    nh=np.linalg.inv(M)@A@np.diag([7.,7.,1.])
    delta=proj(A,7*P)-7*P
    if np.abs(delta).max()>60:return H
    return nh

def isotonic(vals):
    pools=[]
    for v in vals:
        pools.append((float(v),1))
        while len(pools)>1 and pools[-2][0]>pools[-1][0]:
            b,n=pools.pop();a,m=pools.pop()
            pools.append(((a*m+b*n)/(m+n),m+n))
    return np.array([a for a,n in pools for _ in range(n)])
def measure(im,H,zero=None):
    arr=np.asarray(im)
    u,v=np.meshgrid(np.linspace(-2.5,2.5,25),np.linspace(-2.35,2.35,25))
    pts=P[:,None,:]+np.stack([u.ravel(),v.ravel()],axis=1)
    xy=proj(H,pts).reshape(101,-1,2)
    if zero is not None:xy[-1]+=np.array(zero)-xy[-1].mean(0)
    if not np.isfinite(xy).all() or xy.min()<0 or xy[:,:,0].max()>=im.width or xy[:,:,1].max()>=im.height:raise ValueError('Keep all 101 patches including the separate 0% patch.')
    samples=cv.remap(arr,xy,None,cv.INTER_LINEAR)[::-1]
    y=luminance(samples)
    raw=np.median(y,axis=1)
    rgb=np.median(samples,axis=1)
    noise=np.median(np.abs(y-raw[:,None]),axis=1)
    # Clear film lanes between rows give a local maximum-blue density.
    gx,gy=np.meshgrid(np.linspace(-4.25,4.25,31),np.linspace(-.42,.42,7))
    centers=np.float32([[20.15+j*19.65,16.825+r*11.35] for r in range(11) for j in range(10)])
    gaps=centers[:,None,:]+np.stack([gx.ravel(),gy.ravel()],axis=1)
    gapxy=proj(H,gaps).reshape(110,-1,2)
    vals=luminance(cv.remap(arr,gapxy,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE))
    gaps=np.quantile(vals,.32,axis=1).reshape(11,10)
    return Profile(raw,rgb,noise,gaps),xy.mean(1)
def smooth_fit(values):
    # Smooth in density only when the patch readings have substantial reversals.
    iso=isotonic(values)
    span=iso[-1]-iso[0]
    if span<=0 or np.std(values-iso)<.004*span:return iso
    v=np.log(np.maximum(values,.000001))
    D=np.diff(np.eye(len(v)),2,axis=0)
    weight=np.ones(len(v))
    for _ in range(5):
        weight[-1]=16
        z=np.linalg.solve(np.diag(weight)+350*(D.T@D),weight*v)
        scale=max(.012,1.48*np.median(np.abs(v-z)))
        weight=np.minimum(1,1.65*scale/np.maximum(1e-6,np.abs(v-z)))
    y=isotonic(np.exp(z))
    # No nearly flat interval should cause a large tonal leap on inversion.
    y[0]=min(y[0],iso[0]);y[-1]=iso[-1]
    y=np.minimum(y,y[-1])
    t=np.linspace(0,1,len(y))
    z=np.pad(y,(4,4),mode='edge')
    z[-4:]=y[-1]+np.arange(1,5)*(y[-1]-y[-2])
    z=np.convolve(z,np.array([1,8,28,56,70,56,28,8,1])/256,mode='valid')
    z[0]=y[0];z[-1]=y[-1]
    return .98*z+.02*(z[0]+(z[-1]-z[0])*t)

def fit_lamp(field):
    # Broad, robust quadratic in page coordinates excludes isolated brush marks.
    x,y=np.meshgrid((20.15+19.65*np.arange(10))/105-1,(16.825+11.35*np.arange(11))/74-1)
    A=np.stack([np.ones_like(x),x,y,x*x,x*y,y*y],axis=-1).reshape(-1,6)
    b=field.ravel()
    w=np.ones_like(b)
    for _ in range(6):
        coef=np.linalg.lstsq(A*w[:,None],b*w,rcond=None)[0]
        e=np.abs(A@coef-b)
        w=np.minimum(1,.055/np.maximum(e,.0001))**.5
    return coef

def lamp_map(p,width,height,orientation=None,manual=None):
    angle=p.turn if orientation is None else orientation
    if angle==-1:angle=90 if height>width else 0
    manual=p.radial if manual is None else manual
    x=np.linspace(-1,1,241,dtype=np.float32)[None,:]
    y=np.linspace(-1,1,171,dtype=np.float32)[:,None]
    if manual:
        surf=1.20-.23*x*x-.17*y*y
    else:
        x=np.clip(x,-.82,.88);y=np.clip(y,-.77,.77)
        c=p.lamp_coeff.astype(np.float32)
        surf=(c[0]+c[1]*x+c[2]*y+c[3]*x*x+c[4]*x*y+c[5]*y*y)/max(p.ref,.001)
        surf=cv.GaussianBlur(surf,(0,0),4.)
    surf=np.rot90(np.clip(surf,.7,1.42),-(angle//90))
    return cv.resize(surf,(width,height),interpolation=cv.INTER_LINEAR)

def set_lamp(p,amount,turn=-1,radial=False):
    if turn not in (-1,0,90,180,270) or not 0<=amount<=100:raise ValueError('Invalid lamp correction.')
    p.strength=int(amount);p.turn=int(turn);p.radial=bool(radial)
    if not p.radial and not (p.valid and p.correct):p.strength=0
    if p.strength:p.spatial=False

def proof_ramp(p):
    # Fit hue as a function of measured light, independent of where patches fell.
    # This cannot reintroduce reversals in the original K-indexed RGB samples.
    axis=np.linspace(np.sqrt(p.black),np.sqrt(p.white),1024)
    raw=np.sqrt(p.work)
    weight=np.exp(-.5*((axis[:,None]-raw[None,:])/.052)**2)
    color=weight@p.proof_rgb/np.maximum(1.e-25,weight.sum(1,keepdims=True))
    rgb=np.clip(color/255.,0,1)
    light=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    light*=axis[:,None]**2/np.maximum(light@np.array([.22249,.71689,.06062]),.00001)[:,None]
    rgb=np.where(light<=.0031308,12.92*light,1.055*light**(1/2.4)-.055)
    return np.stack([isotonic(c) for c in rgb.T],axis=1).clip(0,1)*255

def compensated_y(target,p,local):
    power=(1/local)**(p.strength/100.)
    # A clear negative cannot add light. Ease into the low-light limit
    # instead of clipping an entire range of shadow detail to zero ink.
    floor=max(p.black/p.white,1e-6)
    ratio=np.clip(target/p.white,floor,1.)
    d=np.log(ratio)/np.log(floor)
    power=power/(1+np.maximum(0,power-1)*d*d)
    return np.maximum(floor,ratio**power)

def softproof(im,p,mirror,intent=RELATIVE,simulate=False):
    # Continuous-tone estimate. Predict the retained exposure error only when requested.
    lum=luminance(np.asarray(im))
    if intent==PERCEPTUAL:lum=map_lightness(lum,p.black,p.white)
    target=p.black+(p.white-p.black)*lum
    if simulate and (p.radial or (p.valid and p.correct)):
        local=lamp_map(p,*im.size)
        if mirror:local=local[:,::-1]
        encoded=compensated_y(target,p,local)
        if p.spatial:encoded=np.maximum(p.black/p.white,(target/p.white)**np.clip(1/local,.75,1.33))
        target=p.white*encoded**local
    ramp=proof_ramp(p)
    q=((np.sqrt(np.maximum(0,target))-np.sqrt(p.black))/(np.sqrt(p.white)-np.sqrt(p.black))*1023).clip(0,1023)
    return Image.fromarray(np.rint(ramp[np.rint(q).astype(np.int32)]).astype('uint8'))

def fill_samples(values, edits, step=1):
    original=np.array(values,dtype=float)
    out=original.copy();keep=np.ones(len(out),bool)
    for key,value in edits.items():
        k=int(key)
        if not 0<=k<=100 or k%step or str(k)!=key:raise ValueError('Invalid channel.')
        if value is None:keep[k//step]=False
        elif not isinstance(value,(int,float)) or not 0<=value<=1:raise ValueError('Y must be between 0 and 1.')
        else:out[k//step]=value
    if keep.sum()<2:raise ValueError('Keep at least two valid samples per channel.')
    idx=np.arange(len(out))
    return np.interp(idx,idx[keep],out[keep]),keep

class Profile:
    def __init__(self,raw,rgb,noise,gaps=None,correct=True,channels=None,recipe=None,verified=False,coarse=False,strength=0,turn=-1,radial=False,spatial=False,source="",white_source="",manual=False,auto_strength=None,warning="",edits=None,cmyk_source=""):
        self.cmyk_source=Path(str(cmyk_source)).name
        self.source=Path(str(source)).name;self.white_source=Path(str(white_source)).name
        self.manual=bool(manual);self.auto_strength=auto_strength;self.warning=str(warning)
        self.raw,self.rgb,self.noise=map(lambda a:np.asarray(a,float),(raw,rgb,noise))
        if self.raw.shape!=(101,) or self.rgb.shape!=(101,3) or self.noise.shape!=(101,) or not all(np.isfinite(v).all() for v in [self.raw,self.rgb,self.noise]) or self.raw.min()<0 or self.raw.max()>1.001:raise ValueError('Invalid profile.')
        self.gaps=np.asarray(gaps if gaps is not None else np.full((11,10),self.raw[0]),float)
        if self.gaps.shape!=(11,10) or not np.isfinite(self.gaps).all():raise ValueError('Invalid sample.')
        self.correct=correct
        self.spatial=False
        self.channels=None if channels is None else np.asarray(channels,float)
        if self.channels is not None and (self.channels.shape!=(4,21) or not np.isfinite(self.channels).all()):raise ValueError('Invalid chart data.')
        self.coarse=bool(coarse)
        self.edits={g:dict(v) for g,v in (edits or {}).items() if v}
        self.main_group='K' if self.coarse else 'main'
        groups=([] if self.coarse else ['main'])+([] if self.channels is None else list('CMYK'))
        if set(self.edits)-set(groups) or not groups:raise ValueError('Edits do not match this chart.')
        self.effective_channels=None
        if self.channels is not None:
            self.effective_channels=np.stack([fill_samples(row,self.edits.get(g,{}),5)[0] for g,row in zip('CMYK',self.channels)])
        step=5 if self.coarse else 1
        real=np.arange(0,101,step)
        overrides=self.edits.get(self.main_group,{})
        work,keep=fill_samples(self.raw[::step],overrides,step)
        self.work=np.interp(np.arange(101),real,work)
        self.kept=np.ones(101,bool)
        self.kept[real]=keep
        self.edited=np.zeros(101,bool)
        for key,value in overrides.items():self.edited[int(key)]=value is not None
        # Excluded colour samples must not leak back through the soft proof.
        self.proof_rgb=self.rgb
        if overrides:
            good=real[keep]
            rgb=self.rgb[good].copy()
            for j,k in enumerate(good):
                if self.edited[k]:
                    lin=LIN[np.clip(np.rint(rgb[j]),0,255).astype(np.uint8)]
                    base=float(lin@[.22249,.71689,.06062])
                    lin=lin*self.work[k]/base if base>1e-7 else np.full(3,self.work[k])
                    rgb[j]=np.interp(np.clip(lin,0,1),LIN,np.arange(256))
            self.proof_rgb=np.stack([np.interp(np.arange(101),good,c) for c in rgb.T],axis=1)
        white=max(.0001,isotonic(self.work)[-1])
        field=-np.log10(np.maximum(self.gaps,.0001)/white)
        med=float(np.median(field))
        self.valid=bool(med>.14 and abs(-np.log10(max(self.work[0],.0001)/white)-med)<.65 and (field<.45*med).mean()<.16)
        self.field=cv.GaussianBlur(cv.medianBlur(field.astype('float32'),3),(0,0),.72,borderType=cv.BORDER_REPLICATE)
        self.ref=float(np.median(self.field))
        self.delta=float(np.ptp(self.field))
        local=np.r_[self.field[-1,0],((self.field[:-1]+self.field[1:])*.5).ravel()[::-1]]
        self.factor=np.ones(101)
        if self.valid and self.correct:
            self.factor=np.clip(self.ref/np.maximum(.05,local),.75,1.33)
        self.norm=white*(np.maximum(self.work,1e-7)/white)**self.factor
        if not self.kept.all():
            valid=np.flatnonzero(self.kept)
            self.norm=np.interp(np.arange(101),valid,self.norm[valid])
        self.fit=smooth_fit(self.norm)
        self.black,self.white=self.fit[[0,-1]]
        span=self.white-self.black
        if span<.035 or self.work[100]-self.work[0]<.02: raise ValueError('K100 should be lighter than K0. Check alignment, exposure and scan orientation.')
        if np.sqrt(np.mean((self.fit-self.norm)**2))/span>.145:raise ValueError('Unexpected patch order. Check alignment or rescan.')
        self.d=-np.log10(np.maximum(self.raw,1e-6)/self.white)
        self.dc=-np.log10(np.maximum(self.norm,1e-6)/self.white)
        self.bad=((abs(self.fit-self.norm)>.045*span)|(self.noise>.045*span))&self.kept&~self.edited
        if self.coarse:self.bad[np.arange(101)%5!=0]=False
        x,idx,n=np.unique(self.fit,return_index=True,return_counts=True)
        k=idx+(n-1)/2
        k[0]=0;k[-1]=100
        self.lut=np.rint(np.interp(self.black+np.linspace(0,1,65536)*span,x,k)*2.55).clip(0,255).astype('uint8')
        self.levels=len(np.unique(isotonic(self.norm)))
        if self.coarse:self.valid=False
        self.lamp_coeff=fit_lamp(self.field)
        self.spatial=bool(spatial and self.valid and self.correct)
        set_lamp(self,strength,turn,radial)
        self.recipe=None
        self.verified=bool(verified)
        self.standard=self.lut.copy()
        self.set_mix(recipe)
    def set_mix(self,recipe):
        if recipe is None:
            self.recipe=None;self.lut=self.standard.copy();return
        c=np.asarray(recipe,float)
        if c.shape!=(4,) or not np.isfinite(c).all() or min(c)<0 or max(c)>100 or c[3]!=100 or sum(c)>300 or sum(c)<=100:raise ValueError('Use 0–100% per CMY channel and a total above 100% up to 300%.')
        self.recipe=c.tolist()
        self.lut=self.standard.copy()
        if not self.verified and self.channels is not None:
            # Single-ink response is a proxy only. Measured overprint replaces it.
            x=np.arange(101)
            responses=self.responses()
            est=sum(np.interp(x*t/100,np.arange(21)*5,row) for t,row in zip(c,responses))
            if est[-1]>.01:
                base=-np.log10(np.maximum(self.fit,1e-7)/self.white)
                target=1-base/max(1e-7,base[0])
                mix=np.interp(target,est/est[-1],x)
                mix[0]=0;mix[-1]=100
                self.lut=np.rint(np.interp(self.standard/2.55,x,mix)*2.55).clip(0,255).astype('uint8')
    def responses(self):
        rows=self.effective_channels if self.effective_channels is not None else self.channels
        a=np.array([isotonic(np.log10(np.maximum(v,1e-6))) for v in rows])
        return a-a[:,:1]
    def recommend(self):
        strength=self.responses()[:3].mean(1)
        weight=strength/strength.sum() if strength.sum()>.01 else np.ones(3)/3
        return [*np.rint(5+65*weight).astype(int).tolist(),100]
    @property
    def mode_name(self):
        if self.recipe is None:return 'K only'
        return 'Measured CMYK' if self.verified else 'Trial CMYK'
    def color(self,k):
        if self.recipe is None:return k
        return Image.merge('CMYK',tuple(k.point([round(i*v/100) for i in range(256)]) for v in self.recipe))
    def save(self,path):
        Path(path).write_text(self.as_json(),encoding='utf8')
    def as_json(self):
        return json.dumps(dict(edits=self.edits,cmyk_source=self.cmyk_source,source=self.source,white_source=self.white_source,manual=self.manual,auto_strength=self.auto_strength,warning=self.warning,raw=self.raw.tolist(),rgb=self.rgb.tolist(),noise=self.noise.tolist(),gaps=self.gaps.tolist(),correct=self.correct,channels=None if self.channels is None else self.channels.tolist(),recipe=self.recipe,verified=self.verified,coarse=self.coarse,strength=self.strength,turn=self.turn,radial=self.radial,spatial=self.spatial),ensure_ascii=False)
    def revised(self,**changes):
        args=json.loads(self.as_json());args.update(changes)
        new=Profile(**args)
        new.extra_xy=getattr(self,'extra_xy',None)
        return new
    def mark(self,group,k):
        d=self.edits.get(group,{})
        return '' if str(k) not in d else ('Excluded' if d[str(k)] is None else 'Manual')
    def csv(self,path):
        with open(path,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['Mix (%)' if self.verified else 'K (%)','Scan Y','Raw density D','Corrected D','Factor','Fit Y','Y median absolute deviation','R','G','B','Review','State','Manual Y (before correction)'])
            for i in range(100,-1,-1):w.writerow([i,*[round(x[i],6) for x in (self.raw,self.d,self.dc,self.factor,self.fit,self.noise)],*self.rgb[i].astype(int),'Yes' if self.bad[i] else '',self.mark(self.main_group,i) or ('Interpolated' if self.coarse and i%5 else 'Measured'),round(self.work[i],6)])
def load_profile(path):
    if Path(path).stat().st_size>200000:raise ValueError('Profile too large.')
    return Profile(**json.loads(Path(path).read_text(encoding='utf8')))
def plate(im,pr,mirror,intent=RELATIVE):
    # A combined stack indexes more than 256 states before separation.
    out=Image.new('I' if pr.lut.dtype==np.int32 else 'L',im.size)
    lamp=None
    if pr.strength:
        lamp=lamp_map(pr,min(im.width,650),min(im.height,650),orientation=(pr.turn if pr.turn!=-1 else 90 if im.height>im.width else 0))
        if mirror:lamp=lamp[:,::-1].copy()
        lamp_x=(np.arange(im.width,dtype=np.float32)+.5)*(lamp.shape[1]/im.width)-.5
    use=pr.spatial and pr.valid and pr.correct and lamp is None
    if use:
        gx=((np.arange(im.width,dtype=np.float32)+.5)/im.width*210-20.15)/19.65
        if mirror:gx=gx[::-1]
    for y in range(0,im.height,256):
        a=np.asarray(im.crop((0,y,im.width,min(y+256,im.height))))
        lum=luminance(a)
        if intent==PERCEPTUAL:
            lum=map_lightness(lum,pr.black,pr.white)
        if lamp is not None:
            lamp_y=(np.arange(y,y+a.shape[0],dtype=np.float32)+.5)*(lamp.shape[0]/im.height)-.5
            xx,yy=np.meshgrid(lamp_x,lamp_y)
            field=cv.remap(lamp,xx,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            target=pr.black+(pr.white-pr.black)*lum
            lum=(pr.white*compensated_y(target,pr,field)-pr.black)/(pr.white-pr.black)
        if use:
            gy=((np.arange(y,y+a.shape[0],dtype=np.float32)+.5)/im.height*148-16.825)/11.35
            xx,yy=np.meshgrid(gx,gy)
            field=cv.remap(pr.field,xx,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            factor=np.clip(pr.ref/np.maximum(.05,field),.75,1.33)
            target=pr.black+(pr.white-pr.black)*lum
            lum=(pr.white*(target/pr.white)**factor-pr.black)/(pr.white-pr.black)
        k=pr.lut[np.rint(lum*65535).clip(0,65535).astype('uint16')]
        out.paste(Image.fromarray(k),(0,y))
    return ImageOps.mirror(out) if mirror else out
def cmyk(k):
    if k.mode=='CMYK':return k
    z=Image.new('L',k.size)
    return Image.merge('CMYK',(z,z,z,k))
class Writer:
    def __init__(self,f):
        self.f=f;self.off={};self.ids=[]
        f.write(b'%PDF-1.5\n%\xe2\xe3\xcf\xd3\n')
    def obj(self,i,data):
        self.off[i]=self.f.tell();self.f.write(('%d 0 obj\n'%i).encode()+data+b'\nendobj\n')
    def page(self,k,size,rect=None,overlay=b""):
        x,y,iw,ih=rect if rect is not None else (0,0,*size)
        self.composite(size,[(k,(iw,0,0,ih,x,y),overlay)])

    def composite(self,size,items):
        w,h=size
        i=3+len(self.off)
        self.ids.append(i)
        font='/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >>' if any(r[2] for r in items) else ''
        refs=' '.join(f'/K{n} {i+2+n} 0 R' for n in range(len(items)))
        self.obj(i,f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w:.5f} {h:.5f}] /Resources << {font} /XObject << {refs} >> >> /Contents {i+1} 0 R >>'.encode())
        cmd=bytearray()
        for n,(k,matrix,overlay) in enumerate(items):
            coords=' '.join(f'{v:.6f}' for v in matrix)
            cmd.extend(f'q {coords} cm /K{n} Do Q\n'.encode()+overlay)
            self.image_object(i+2+n,k)
        self.obj(i+1,f'<< /Length {len(cmd)} >>\nstream\n'.encode()+cmd+b'\nendstream')

    def image_object(self,obj_id,k):
        comp=zlib.compressobj(4)
        data=bytearray()
        for y in range(0,k.height,256):
            data.extend(comp.compress(cmyk(k.crop((0,y,k.width,min(k.height,y+256)))).tobytes()))
        data.extend(comp.flush())
        self.obj(obj_id,f'<< /Type /XObject /Subtype /Image /Width {k.width} /Height {k.height} /ColorSpace /DeviceCMYK /BitsPerComponent 8 /Interpolate false /Filter /FlateDecode /Length {len(data)} >>\nstream\n'.encode()+data+b'\nendstream')
    def finish(self):
        if not self.ids: raise ValueError('No pages to export.')
        self.obj(1,b'<< /Type /Catalog /Pages 2 0 R >>')
        self.obj(2,('<< /Type /Pages /Count %d /Kids ['%len(self.ids)+' '.join(f'{i} 0 R' for i in self.ids)+'] >>').encode())
        off=self.f.tell();n=len(self.off)+1
        self.f.write(f'xref\n0 {n}\n0000000000 65535 f \n'.encode())
        for i in range(1,n):self.f.write(f'{self.off[i]:010d} 00000 n \n'.encode())
        self.f.write(f'trailer\n<< /Size {n} /Root 1 0 R >>\nstartxref\n{off}\n%%EOF\n'.encode())
def adjust_tones(im, brightness=0, contrast=0):
    """Adjust RGB originals around mid-gray before the negative transform."""
    if not brightness and not contrast:
        return im
    values = np.arange(256, dtype=float)
    gain = 1 + contrast / 100 if contrast < 0 else 1 + contrast / 50
    values = (values - 127.5) * gain + 127.5 + brightness * 1.275
    return im.point(np.rint(values).clip(0, 255).astype(int).tolist() * 3)

def export(src,folder,pr,dpi,mirror,fmt,report,intent=RELATIVE,tones=(0,0),paper=None):
    folder=Path(folder)
    made=[]
    def target(postfix):
        stem=Path(src).stem+('-K' if not pr.recipe else '-CMYK' if pr.verified else '-CMYK-trial')+('-Perceptual' if intent==PERCEPTUAL else '')+(f'-Lamp{pr.strength}' if pr.strength else '')+postfix
        path=folder/(stem+fmt)
        n=1
        while path.exists():
            n+=1;path=folder/(stem+f'-{n}'+fmt)
        return path
    tmp=None
    try:
        if fmt=='.pdf':
            tmp=tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix='.part')
            writer=Writer(tmp)
        if paper and fmt=='.pdf':
            from paper import Imposer
            job=Imposer(writer,paper)
        for i,(im,size) in enumerate(pages(src,dpi,intent=intent),1):
            report(f'{Path(src).name}   ·   Page {i}')
            k=pr.color(plate(adjust_tones(im,*tones),pr,mirror,intent))
            if fmt=='.pdf':
                if paper:job.add(k,size)
                else:writer.page(k,size)
            else:
                if paper:
                    size=tuple(mm*72/25.4 for mm in paper.plan(size).image)
                path=target(f'-{i:03}')
                tmp=tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix='.part')
                cmyk(k).save(tmp,format='TIFF',compression='tiff_lzw',dpi=(k.width*72/size[0],k.height*72/size[1]))
                tmp.close();os.rename(tmp.name,path);made.append(path)
        if fmt=='.pdf':
            if paper:job.flush()
            writer.finish();tmp.close();path=target('')
            os.rename(tmp.name,path);made.append(path)
        return made
    finally:
        if tmp:
            tmp.close();Path(tmp.name).unlink(missing_ok=True)
