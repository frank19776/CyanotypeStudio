# SPDX-License-Identifier: CC-BY-SA-3.0
"""Read printer geometry using private DEVMODE data. Never start a print job."""
import sys
import ctypes as c
from dataclasses import dataclass

@dataclass(frozen=True)
class Device:
    name: str
    paper: tuple
    edges: tuple   # left, bottom, right, top in millimetres
    mode: bytes = b''


def _bind(dll,fn,restype,*args):
    func=getattr(dll,fn)
    func.argtypes=args
    func.restype=restype
    return func


def installed():
    if sys.platform!='win32':
        return [],''
    spool=c.WinDLL('winspool.drv',use_last_error=True)
    P,W,D=c.c_void_p,c.c_wchar_p,c.c_ulong
    class Info(c.Structure):
        _fields_=[('name',W),('server',W),('attrs',D)]
    enum=_bind(spool,'EnumPrintersW',c.c_int,D,W,D,P,D,P,P)
    default=_bind(spool,'GetDefaultPrinterW',c.c_int,W,P)
    n=D()
    count=D()
    enum(6,None,4,None,0,c.byref(n),c.byref(count))
    if not n.value:return [],''
    buf=c.create_string_buffer(n.value)
    if not enum(6,None,4,buf,n.value,c.byref(n),c.byref(count)):
        raise c.WinError(c.get_last_error())
    names=[p.name for p in (Info*count.value).from_buffer(buf)]
    n=D(1024)
    s=c.create_unicode_buffer(n.value)
    return names,s.value if default(s,c.byref(n)) else ''


def read_device(name,owner=None,previous=None):
    spool=c.WinDLL('winspool.drv',use_last_error=True)
    gdi=c.WinDLL('gdi32',use_last_error=True)
    P,W,I=c.c_void_p,c.c_wchar_p,c.c_int
    op=_bind(spool,'OpenPrinterW',I,W,P,P)
    close=_bind(spool,'ClosePrinter',I,P)
    props=_bind(spool,'DocumentPropertiesW',c.c_long,P,P,W,P,P,c.c_ulong)
    create=_bind(gdi,'CreateICW',P,W,W,W,P)
    delete=_bind(gdi,'DeleteDC',I,P)
    caps=_bind(gdi,'GetDeviceCaps',I,P,I)
    h=P()
    if not op(name,c.byref(h),None):raise c.WinError(c.get_last_error())
    try:
        n=props(None,h,name,None,None,0)
        if n<=0:raise OSError('DocumentPropertiesW')
        buf=c.create_string_buffer(n)
        if props(None,h,name,buf,None,2)!=1:raise OSError('DEVMODE')
        if owner:
            if previous and previous.name==name and len(previous.mode)==n:
                buf.raw=previous.mode
            out=c.create_string_buffer(n)
            result=props(owner,h,name,out,buf,2|4|8)
            if result==2:return None
            if result!=1:raise OSError('DocumentPropertiesW')
            buf=out
        dc=create('WINSPOOL',name,None,buf)
        if not dc:raise c.WinError(c.get_last_error())
        try:
            dx,dy,pw,ph,left,top,aw,ah=[caps(dc,i) for i in (88,90,110,111,112,113,8,10)]
            if min(dx,dy,pw,ph,aw,ah)<=0:raise OSError('GetDeviceCaps')
            x,y=25.4/dx,25.4/dy
            paper=(pw*x,ph*y)
            margins=tuple(max(0,v) for v in (left*x,(ph-top-ah)*y,(pw-left-aw)*x,top*y))
            return Device(name,paper,margins,buf.raw)
        finally:delete(dc)
    finally:close(h)
