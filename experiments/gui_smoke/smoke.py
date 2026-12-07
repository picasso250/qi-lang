"""Windows-only black-box smoke: no mouse movement, no desktop-wide input."""
from pathlib import Path
import ctypes as C
from ctypes import wintypes as W
import subprocess
import time
import sys

U=C.WinDLL("user32",use_last_error=True)
G=C.WinDLL("gdi32",use_last_error=True)
P=C.c_void_p
CB=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
def bind(dll,name,result,*args):
    f=getattr(dll,name)
    f.restype=result
    f.argtypes=args
    return f
enum=bind(U,"EnumWindows",W.BOOL,CB,W.LPARAM)
owner=bind(U,"GetWindowThreadProcessId",W.DWORD,W.HWND,C.POINTER(W.DWORD))
cls=bind(U,"GetClassNameW",C.c_int,W.HWND,W.LPWSTR,C.c_int)
visible=bind(U,"IsWindowVisible",W.BOOL,W.HWND)
client=bind(U,"GetClientRect",W.BOOL,W.HWND,C.POINTER(W.RECT))
getdc=bind(U,"GetDC",P,W.HWND)
releasedc=bind(U,"ReleaseDC",C.c_int,W.HWND,P)
memdc=bind(G,"CreateCompatibleDC",P,P)
bitmap=bind(G,"CreateCompatibleBitmap",P,P,C.c_int,C.c_int)
select=bind(G,"SelectObject",P,P,P)
delete=bind(G,"DeleteObject",W.BOOL,P)
deletedc=bind(G,"DeleteDC",W.BOOL,P)
printwin=bind(U,"PrintWindow",W.BOOL,W.HWND,P,W.UINT)
pixel=bind(G,"GetPixel",W.DWORD,P,C.c_int,C.c_int)
post=bind(U,"PostMessageW",W.BOOL,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
invalidate=bind(U,"InvalidateRect",W.BOOL,W.HWND,P,W.BOOL)
update=bind(U,"UpdateWindow",W.BOOL,W.HWND)
resources=bind(U,"GetGuiResources",W.DWORD,P,W.DWORD)
context=bind(U,"GetWindowDpiAwarenessContext",P,W.HWND)
equal=bind(U,"AreDpiAwarenessContextsEqual",W.BOOL,P,P)
dpi=bind(U,"GetDpiForWindow",W.UINT,W.HWND)
bind(U,"SetProcessDpiAwarenessContext",W.BOOL,P)(P(-4))
resize=bind(U,"SetWindowPos",W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
def find(pid):
    handles=[]
    @CB
    def visit(h,_):
        n=W.DWORD()
        owner(h,C.byref(n))
        if n.value==pid:
            name=C.create_unicode_buffer(128)
            cls(h,name,128)
            if name.value=="QiGuiWindowV1" and visible(h):
                handles.append(h)
        return True
    assert enum(visit,0)
    return handles[0] if handles else 0
def size(h):
    r=W.RECT()
    assert client(h,C.byref(r))
    return r.right,r.bottom
def rgb(r,g,b):return r|(g<<8)|(b<<16)
def colors(h):
    w,hgt=size(h)
    s=getdc(h)
    assert s
    m=memdc(s)
    b=bitmap(s,w,hgt)
    assert m and b
    old=select(m,b)
    assert old
    try:
        assert printwin(h,m,1)
        return tuple(pixel(m,x*w//320,y*hgt//200) for x,y in ((40,80),(40,120),(250,150)))
    finally:
        select(m,old)
        delete(b)
        deletedc(m)
        releasedc(h,s)
def wait_for(fn,timeout=5):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        v=fn()
        if v:return v
        time.sleep(.05)
    raise AssertionError("timeout")
def run(exe):
    with subprocess.Popen([str(exe)],stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        try:
            try:
                h=wait_for(lambda:find(p.pid))
            except AssertionError:
                if p.poll() is not None:
                    print("START ERROR",p.returncode,p.communicate(),flush=True)
                raise
            assert equal(context(h),P(-4)), "not per-monitor v2"
            print("DPI",dpi(h),"client",size(h),flush=True)
            print("PIXELS",colors(h),flush=True)
            initial=wait_for(lambda: colors(h)==(rgb(220,30,80),rgb(100,90,220),rgb(16,24,39)))
            w,hh=size(h)
            x,y=40*w//320,35*hh//200
            assert post(h,514,0,x|(y<<16))
            wait_for(lambda:colors(h)[0]==rgb(30,220,80))
            print("PASS timer + queued button click + native pixel values",flush=True)
            for _ in range(32):
                invalidate(h,None,False);update(h)
            before=resources(P(p._handle),0)
            for _ in range(128):
                invalidate(h,None,False);update(h)
            after=resources(P(p._handle),0)
            assert after<=before+2,(before,after)
            print("PASS 128 repaints, GDI handles",before,after,flush=True)
            assert resize(h,None,0,0,560,420,0x16)
            wait_for(lambda:size(h)!=(w,hh) and colors(h)[0]==rgb(30,220,80))
            print("PASS resize preserves state",size(h),flush=True)
            assert post(h,16,0,0)
            out,err=p.communicate(timeout=5)
            assert p.returncode==0 and b"GUI_CLOSED" in out,(p.returncode,out,err)
            print("PASS close exit 0",flush=True)
        finally:
            if p.poll() is None:p.kill();p.wait()
if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
