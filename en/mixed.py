# SPDX-License-Identifier: CC-BY-SA-3.0
from core import *
from PIL import ImageDraw,ImageFont
U=np.array([[27+j*8.55,36.25+r*27.5] for r in range(4) for j in range(21)],np.float32)
def colors(im,H,above=False):
    a=np.asarray(im)
    xx,yy=np.meshgrid(np.linspace(-2.15,2.15,17),np.linspace(-6,6,27))
    pts=U[:,None,:]+np.stack([xx.ravel(),yy.ravel()],-1)
    xy=proj(H,pts).reshape(84,-1,2)
    if xy.min()<0 or xy[:,:,0].max()>=im.width or xy[:,:,1].max()>=im.height:return None
    rgb=cv.remap(a,xy,None,cv.INTER_LINEAR)
    y=luminance(rgb)
    med=np.median(y,1).reshape(4,21)[:,::-1]
    std=np.median(abs(y-np.median(y,1)[:,None]),1).reshape(4,21)
    k=med[-1];span=k[-1]-k[0]
    if span<.04 or (k-isotonic(k)).std()>.12*span or np.median(std)>.12*span:return None
    if (np.ptp(med[:3],axis=1)>.012).sum()<1 or (med[:,-1]-med[:,0]<-.03).any():return None
    # Top and bottom whitespace between strips must be dark on the print.
    flank=proj(H,U+[0,-13.2 if above else 13.2]).reshape(84,1,2)
    back=luminance(cv.remap(a,flank,None,cv.INTER_LINEAR)).ravel().reshape(4,21)
    edge=np.mean(med[-1,-6:])-np.mean(back[-1,:6])
    if edge<.15*span:return None
    quality=edge/(span+.01)-np.mean(std)/span+np.mean((med[:,-1]-med[:,0]))*.2
    return quality,med,np.median(rgb,1).reshape(4,21,3)[:,::-1],std[:,::-1],proj(H,U)
def strip_alignment(red):
    # Fit the three inter-row gaps. Bottom paper margin may be cropped.
    h,w=red.shape
    signal=np.median(red[:,int(.119*w):int(.285*w)],axis=1)
    signal=cv.GaussianBlur(signal.astype(np.float32)[:,None],(1,7),1.4).ravel()
    pitch=np.linspace(.122,.139,45)[:,None]*w
    first=np.linspace(.224,.293,64)[None,:]*h
    def sample(offset):
        return signal[np.rint(first+pitch*offset).astype(int).clip(0,h-1)]
    scores=np.zeros((45,64))
    for row in range(3):
        gap=sample(row+.50)
        scores+=np.minimum(sample(row+.29)-gap,sample(row+.71)-gap)
        scores+=.4*(sample(row+.36)+sample(row+.64)-2*gap)
    scores-=180*abs(pitch/w-27.5/210)+100*abs(first/h-36.25/148)
    scores[(first+3.23*pitch>=h)]=-1e4
    i,j=np.unravel_index(scores.argmax(),scores.shape)
    return float(scores[i,j]),first[0,j]/h,pitch[i,0]/h

def single_four(im):
    w,h=im.size
    best=None
    red=np.asarray(im.getchannel('R'))
    for n in range(4):
        corners=np.roll(np.float32([[0,0],[w,0],[w,h],[0,h]]),n,axis=0)
        if not 1.12<np.linalg.norm(corners[1]-corners[0])/np.linalg.norm(corners[2]-corners[1])<1.8:continue
        for dest in [corners,corners[[1,0,3,2]]]:
            rect=np.float32([[0,0],[210,0],[210,148],[0,148]])
            H=cv.getPerspectiveTransform(rect,dest)
            height=round(720*np.linalg.norm(dest[2]-dest[1])/np.linalg.norm(dest[1]-dest[0]))
            view=cv.warpPerspective(red,cv.getPerspectiveTransform(dest,rect*[np.float32(720/210),np.float32(height/148)]),(720,height))
            score,start,step=strip_alignment(view)
            if score<5:continue
            sy=step*148/27.5
            fitted=H@np.array([[1,0,0],[0,sy,start*148-36.25*sy],[0,0,1]])
            # Refine horizontal pitch from repeated dark dividers on the inked end.
            offsets=np.arange(-7,8,.5)[:,None,None]
            scales=np.linspace(.965,1.045,65)[None,:,None]
            edges=720/210*(27+(np.arange(1,9)-.5)*8.55*scales)+offsets
            evidence=np.zeros(edges.shape)
            for row in range(4):
                cy=(start+row*step)*height
                band=step*height*.24
                line=np.median(view[int(cy-band):int(cy+band)],axis=0)
                ix=np.rint(edges).astype(int)
                evidence+=np.minimum(line[ix-5],line[ix+5])-line[ix]
            quality=np.clip(evidence,0,120).sum(axis=2)
            ii,jj=np.unravel_index(quality.argmax(),quality.shape)
            if (evidence[ii,jj]>15).sum()>=4:
                sx=scales[0,jj,0]
                dx=offsets[ii,0,0]*210/720+27*(1-sx)
                fitted=fitted@np.array([[sx,0,dx],[0,1,0],[0,0,1]])
            res=colors(im,fitted,above=True)
            if res is None:continue
            rank=score+min(res[0],1)*8
            if best is None or rank>best[0]:best=(rank,*res[1:])
    if best is None:return None
    _,ch,rgb,noise,xy=best
    def expand(a):return np.interp(np.arange(101),np.arange(21)*5,a)
    p=Profile(expand(ch[3]),np.stack([expand(t) for t in rgb[3].T],axis=1),expand(noise[3]),correct=False,channels=ch,coarse=True)
    p.valid=False
    return p,xy
def extra(im,H,p):
    res=colors(im,H@np.array([[1.,0,0],[0,1,-149],[0,0,1]]))
    if res is not None:
        p.channels=res[1];p.extra_xy=res[-1]
    else:
        code=decode(im,H)
        if code:
            p.verified=True;p.set_mix(code)
def bits(c):
    data=[int(t) for t in c[:3]]
    return '10110010'+''.join(f'{v:07b}' for v in data)+format((data[0]*3+data[1]*5+data[2]*7)%127,'07b')
def decode(im,H):
    loc=proj(H,[[51.35+2.7*i,y] for i in range(36) for y in (134,135,136,137,138)])
    if loc.min()<0 or loc[:,0].max()>=im.width or loc[:,1].max()>=im.height:return None
    vals=np.median(luminance(cv.remap(np.asarray(im),loc.reshape(36,5,2),None,cv.INTER_LINEAR)),axis=1)
    if np.ptp(vals)<.04:return None
    code=''.join('1' if v>(min(vals)+max(vals))/2 else '0' for v in vals)
    c=[int(code[i:i+7],2) for i in [8,15,22]]+[100]
    if max(c)<=100 and 100<sum(c)<=300 and bits(c)==code:return c
def trial(path,recipe):
    # Retain original K chart landmarks, replace all patches with actual ink percentages.
    a=Image.open(BASE/'reference.png').convert('L').resize((2940,2072),Image.Resampling.LANCZOS)
    im=cmyk(ImageOps.invert(a));d=ImageDraw.Draw(im)
    def box(x,y,w,h,col):
        d.rectangle((round(x*14),round(y*14),round((x+w)*14)-1,round((y+h)*14)-1),fill=col)
    empty=(0,0,0,0);black=(0,0,0,255)
    for i,(x,y) in enumerate(P[:-1]):
        box(x-5.23,y-4.96,10.46,9.92,empty)
        box(x-5,y-4.7,10,9.4,tuple(round(round(255*(100-i)/100)*v/100) for v in recipe))
    box(5,4,200,10,empty)
    box(45,130,159,13,empty)
    font=ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arialbd.ttf'),66)
    d.text((112,82),'CMYK   /   '+ '    '.join(f'{name} {int(t)}%' for name,t in zip('CMYK',recipe))+'     /     MIX  100 - 0%',fill=black,font=font)
    for i,v in enumerate(bits(recipe)):
        if v=='1':box(50.2+i*2.7,132.3,2.3,7.4,black)
    with open(path,'wb') as f:
        w=Writer(f);w.page(im,(210*72/25.4,148*72/25.4));w.finish()
def read_target(im):
    H=detect(im)
    if H is not None:
        try:
            p,xy=measure(im,H)
            extra(im,H,p)
            return p,xy
        except ValueError:pass
    res=single_four(im)
    if res is None:raise ValueError('No match. Align the K chart manually or crop to the A5 CMYK chart.')
    return res


def combine_a5(base, chart, filename):
    """Keep full-resolution K and lamp readings separate from the four strips."""
    if base.coarse or base.verified or not chart.coarse or chart.channels is None:
        raise ValueError("Expected a K chart and a separate A5 CMYK chart.")
    merged=base.revised(channels=chart.channels.copy(),recipe=None,
                        cmyk_source=Path(filename).name,
                        edits={'main':base.edits.get('main',{})})
    merged.extra_xy=None
    return merged
