"""A/B test Qi GUI window close via native titlebar mouse input.

This is not a human click; it sends actual desktop pointer down/up to the
window's HT(CLOSE) caption zone, rather than sending WM_CLOSE directly.
"""
from __future__ import annotations
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import subprocess
import time

BASE = Path(__file__).resolve().parent
U = C.WinDLL("user32", use_last_error=True)

class POINT(C.Structure):
    _fields_=[("x",C.c_long),("y",C.c_long)]
class RECT(C.Structure):
    _fields_=[("left",C.c_long),("top",C.c_long),("right",C.c_long),("bottom",C.c_long)]

U.FindWindowW.argtypes=[W.LPCWSTR,W.LPCWSTR]
U.FindWindowW.restype=W.HWND
U.GetWindowRect.argtypes=[W.HWND,C.POINTER(RECT)]
U.GetWindowRect.restype=W.BOOL
U.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
U.SendMessageW.restype=W.LPARAM
U.SetForegroundWindow.argtypes=[W.HWND]
U.SetForegroundWindow.restype=W.BOOL
U.GetCursorPos.argtypes=[C.POINTER(POINT)]
U.GetCursorPos.restype=W.BOOL
U.SetCursorPos.argtypes=[C.c_int,C.c_int]
U.SetCursorPos.restype=W.BOOL
U.mouse_event.argtypes=[W.DWORD,W.DWORD,W.DWORD,W.DWORD,C.c_size_t]
U.WindowFromPoint.argtypes=[POINT]
U.WindowFromPoint.restype=W.HWND
U.GetForegroundWindow.argtypes=[]
U.GetForegroundWindow.restype=W.HWND
U.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
U.SetWindowPos.restype=W.BOOL

def run_one(exe: str, title: str, cls: str):
    name=BASE / exe
    with subprocess.Popen([str(name)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        original=POINT()
        U.GetCursorPos(C.byref(original))
        hwnd=0
        try:
            for _ in range(35):
                hwnd=U.FindWindowW(cls,title)
                if hwnd or proc.poll() is not None: break
                time.sleep(.1)
            if not hwnd:raise RuntimeError(f"{exe}: GUI absent, return={proc.poll()}")
            rect=RECT()
            assert U.GetWindowRect(hwnd,C.byref(rect))
            print(f"{exe}: hwnd={hwnd} rect=({rect.left},{rect.top},{rect.right},{rect.bottom})")
            candidate=None
            for dy in (15,20,25,30,10):
                for dx in (22,30,40,48,12):
                    x,y=rect.right-dx,rect.top+dy
                    raw=(x&0xffff)|((y&0xffff)<<16)
                    hit=U.SendMessageW(hwnd,0x84,0,raw)
                    if hit==20: # HTCLOSE
                        candidate=(x,y)
                        break
                if candidate:break
            if not candidate:
                x,y=rect.right-22,rect.top+15
                raw=(x&0xffff)|((y&0xffff)<<16)
                hit=U.SendMessageW(hwnd,0x84,0,raw)
                print(f"  NO HTCLOSE: caption zone {x},{y} reports hit-test={hit}")
            else:
                x,y=candidate
                print(f"  hit-test HTCLOSE at {x},{y}")
            # Keep the target above other windows for the injected pointer click.
            # This prevents another foreground app from intercepting the test.
            U.SetWindowPos(hwnd,-1,0,0,0,0,3)
            U.SetForegroundWindow(hwnd)
            U.SetCursorPos(x,y)
            time.sleep(.18)
            actual=U.WindowFromPoint(POINT(x,y))
            print(f"  pointer target={actual} expected={hwnd} foreground={U.GetForegroundWindow()}")
            U.mouse_event(0x0002,0,0,0,0)
            time.sleep(.08)
            U.mouse_event(0x0004,0,0,0,0)
            exited=proc.wait(timeout=2) if proc.poll() is not None else None
            if exited is None:
                try: exited=proc.wait(timeout=2)
                except subprocess.TimeoutExpired: pass
            alive=proc.poll() is None
            print(f"  caption_click -> alive={alive} exit={proc.poll()}")
            if alive:
                return False, ""
            stdout,stderr=proc.communicate(timeout=2)
            print(f"  stdout={stdout.decode(errors='replace').strip()!r} stderr={stderr.decode(errors='replace').strip()!r}")
            return proc.returncode==0,stdout.decode(errors='replace')
        finally:
            if hwnd:
                U.SetWindowPos(hwnd,-2,0,0,0,0,3)
            U.SetCursorPos(original.x,original.y)
            if proc.poll() is None:
                proc.kill()
                proc.communicate(timeout=2)

if __name__=="__main__":
    import sys
    if "--allow-mouse" not in sys.argv:
        print("DISABLED: this test moves the shared desktop pointer.")
        print("Explicit opt-in is required: python click_compare.py --allow-mouse")
        sys.exit(2)
    for name,title,cls in [
       ("step1.exe","AI Quota - Qi Step 1","Static"),
       ("step1_callback.exe","AI Quota - Qi direct callback","AIQuotaQiDirectCallback")]:
        try:
            print("PASS" if run_one(name,title,cls)[0] else "FAIL")
        except Exception as e:
            print(type(e).__name__+": "+str(e))
