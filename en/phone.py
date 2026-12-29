# SPDX-License-Identifier: CC-BY-SA-3.0
from core import *
from itertools import combinations
def rectify(im):
    a=np.asarray(im)
    g=cv.cvtColor(a,cv.COLOR_RGB2GRAY)
    sc=min(1,2000/max(g.shape))
    b=cv.resize(g,None,fx=sc,fy=sc,interpolation=cv.INTER_AREA)
    refs=np.float32([[14,14],[283,14],[283,196],[14,196]])
    best=None;top=.0
    for cutoff in [cv.threshold(b,0,255,cv.THRESH_BINARY_INV+cv.THRESH_OTSU)[0],100,155]:
        cs,h=cv.findContours((b<=cutoff).astype('uint8'),cv.RETR_TREE,cv.CHAIN_APPROX_SIMPLE)
        if h is None:continue
        pts=[]
        for i,c in enumerate(cs):
            j=h[0,i,2]
            if j<0 or h[0,j,2]<0:continue
            area=cv.contourArea(c)
            if not b.size*.00007<area<b.size*.013:continue
            if not .23<cv.contourArea(cs[j])/area<.69:continue
            q=cv.approxPolyDP(c,cv.arcLength(c,True)*.045,True)
            if len(q)!=4 or not cv.isContourConvex(q):continue
            pts.append(q[:,0].mean(0))
        if not 4<=len(pts)<=12:continue
        for group in combinations(pts,4):
            q=cv.convexHull(np.float32(group)).reshape(-1,2)
            if len(q)!=4 or cv.contourArea(q)<b.size*.095: continue
            for flip in (1,-1):
                for r in range(4):
                    src=np.roll(q[::flip],r,axis=0).copy()
                    H=cv.getPerspectiveTransform(refs,src)
                    ratio=np.linalg.norm(src[0]-src[1])/max(1,np.linalg.norm(src[0]-src[3]))
                    if not .91<ratio<2.47:continue
                    coords=np.float32([[x,y] for x in (25,26.5,28) for y in (12.5,14,15.5)]+[[x,y] for x in (22,27,31) for y in (8,20)])
                    p=proj(H,coords)
                    t=cv.remap(b,p.reshape(-1,1,2),None,cv.INTER_LINEAR).ravel().astype(float)
                    s=(np.mean(t[9:])-np.mean(t[:9]))/255
                    if s>top:top=s;best=src
        if top>.45:break
    if top<.22:raise ValueError('Keep all four white-field markers and the start mark visible. Avoid shadows and cropping.')
    H=cv.getPerspectiveTransform(best/sc,refs*8)
    return cv.warpPerspective(a,H,(2376,1680),flags=cv.INTER_LINEAR)
def photo(shot,white):
    src=rectify(first(shot,4000))
    bg=rectify(first(white,4000))
    # Compare white margins to correct small global changes between exposures.
    y,x=np.mgrid[0:1680:8,0:2376:8]
    ref=((x>100)&(x<260)|(x>2110)&(x<2270))&(y>280)&(y<1400)
    ratio=LIN[src[y[ref],x[ref]]]/np.maximum(.02,LIN[bg[y[ref],x[ref]]])
    drift=np.median(ratio,axis=0)
    if drift.min()<.56 or drift.max()>1.8:raise ValueError('White field too small. Lock exposure and white balance and retake.')
    bg=bg[248:1432,348:2028];a=src[248:1432,348:2028]
    low=cv.resize(LIN[bg],(105,74),interpolation=cv.INTER_AREA)
    if np.quantile(low,.02)<.09 or np.quantile(low,.02)<.33*np.median(low):raise ValueError('White field too dark or obstructed. Select the blank page first.')
    blur=cv.GaussianBlur(low,(0,0),1.65)
    field=cv.resize(blur,(1680,1184),interpolation=cv.INTER_CUBIC)
    corrected=np.clip(LIN[a]/np.maximum(field*drift,.025)*.9,0,1)
    out=np.where(corrected<.0031308,12.92*corrected,1.055*corrected**(1/2.4)-.055)
    warn=[]
    if (bg>=253).any(axis=2).mean()>.05:warn.append('Clipped highlights. Reduce exposure.')
    if np.percentile(np.abs(ratio/drift-1),90)>.14:warn.append('Lighting changed between shots. Check both images.')
    return Image.fromarray(np.rint(out*255).clip(0,255).astype('uint8')),' '.join(warn)
