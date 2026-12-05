"""Compare GDI handle counts for Step2 and Step3. No mouse interaction."""
import ctypes as C
import subprocess,time
from ctypes import wintypes as W
from pathlib import Path

BASE=Path(__file__).parent
user32=C.WinDLL('user32')
CALL=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
user32.EnumWindows.argtypes=[CALL,W.LPARAM]
user32.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
user32.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
user32.GetGuiResources.argtypes=[C.c_void_p,W.DWORD]
user32.InvalidateRect.argtypes=[W.HWND,C.c_void_p,W.BOOL]
user32.UpdateWindow.argtypes=[W.HWND]
user32.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
def find(pid,cls):
    found=[]
    @CALL
    def cb(hwnd,unused):
        actual=W.DWORD()
        user32.GetWindowThreadProcessId(hwnd,C.byref(actual))
        if actual.value==pid:
            buf=C.create_unicode_buffer(128)
            user32.GetClassNameW(hwnd,buf,128)
            if buf.value==cls:found.append(hwnd)
        return True
    user32.EnumWindows(cb,0)
    return found[0] if found else None
def probe(exe,cls):
    with subprocess.Popen([str(BASE/exe)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as p:
        try:
            hwnd=None
            for i in range(60):
                hwnd=find(p.pid,cls)
                if hwnd or p.poll() is not None:break
                time.sleep(.05)
            if not hwnd: raise RuntimeError(f"{exe} missing HWND")
            counters=[0,16,32,64,128,256,512,1024]
            samples=[]
            count=0
            for n in counters:
                for _ in range(n-count):
                    if not user32.InvalidateRect(hwnd,None,True):raise RuntimeError("invalidate failed")
                    if not user32.UpdateWindow(hwnd):raise RuntimeError("update failed")
                count=n
                handles=user32.GetGuiResources(C.c_void_p(p._handle),0)
                samples.append((n,handles))
            user32.SendMessageW(hwnd,0x10,0,0)
            out,err=p.communicate(timeout=5)
            print(exe,samples,"exit",p.returncode,out.strip(),err.strip(),flush=True)
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate(timeout=5)

probe('step2_cstr.exe','AIQuotaQiGDI')
probe('step3_liquid.exe','AIQuotaQiLiquid')
