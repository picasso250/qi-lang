"""Qi Step 3: deterministic clipped liquid pixels/repaint/resource/close test.

Only window messages, never moves the actual desktop cursor.
"""
from __future__ import annotations
import ctypes as C
import subprocess
import time
from pathlib import Path
from ctypes import wintypes as W
import sys

HERE=Path(__file__).resolve().parent
EXE=HERE / (sys.argv[1] if len(sys.argv) > 1 else 'step3_liquid.exe')
U=C.WinDLL('user32',use_last_error=True)
G=C.WinDLL('gdi32',use_last_error=True)
PTR=C.c_void_p
U.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
U.GetWindowThreadProcessId.restype=W.DWORD
CALLBACK=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
U.EnumWindows.argtypes=[CALLBACK,W.LPARAM]
U.EnumWindows.restype=W.BOOL
U.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
U.GetClassNameW.restype=C.c_int

def find_window_for_pid(pid):
    handles=[]
    @CALLBACK
    def visitor(hwnd,unused):
        other=W.DWORD()
        U.GetWindowThreadProcessId(hwnd,C.byref(other))
        if other.value!=pid:return True
        name=C.create_unicode_buffer(128)
        U.GetClassNameW(hwnd,name,128)
        if name.value=='AIQuotaQiLiquid': handles.append(hwnd)
        return True
    assert U.EnumWindows(visitor,0)
    return handles[0] if handles else 0
U.GetDC.argtypes=[W.HWND]
U.GetDC.restype=PTR
U.ReleaseDC.argtypes=[W.HWND,PTR]
U.ReleaseDC.restype=C.c_int
U.InvalidateRect.argtypes=[W.HWND,PTR,W.BOOL]
U.InvalidateRect.restype=W.BOOL
U.UpdateWindow.argtypes=[W.HWND]
U.UpdateWindow.restype=W.BOOL
U.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
U.SendMessageW.restype=W.LPARAM
U.GetGuiResources.argtypes=[PTR,W.DWORD]
U.GetGuiResources.restype=W.DWORD
G.GetPixel.argtypes=[PTR,C.c_int,C.c_int]
G.GetPixel.restype=W.DWORD

def colors(hwnd):
    dc=U.GetDC(hwnd)
    assert dc
    samples={
            'agy_air':(300,165,0xDDEFD4),
      'agy_liquid':(350,240,0x69A027),
      'agy_lower':(300,360,0x69A027),
      'outside':(300,52,0xFFFFFF),
      'codex':(80,355,0xDBAB65),
      'gemini':(600,120,0x9BC985),
      'workbuddy':(650,320,0x7EC7B5)
    }
    try:
        observed={}
        for name,(x,y,expected) in samples.items():
            pixel=G.GetPixel(dc,x,y)
            assert pixel==expected, f'{name} ({x},{y}) = {pixel:#x}, expected {expected:#x}'
            observed[name]=f'{pixel:#08x}'
        return observed
    finally:
        U.ReleaseDC(hwnd,dc)

def run():
    with subprocess.Popen([str(EXE)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW) as p:
        try:
            hwnd=0
            for _ in range(60):
                hwnd=find_window_for_pid(p.pid)
                if hwnd or p.poll() is not None:break
                time.sleep(.1)
            assert hwnd and p.poll() is None, 'Qi window failed to launch'
            print('target PID',p.pid,'HWND',hwnd,flush=True)
            first=colors(hwnd)
            print('PASS 7 pixel samples including liquid vs air:',first,flush=True)
            # GDI object counts include lazily initialized Windows/font caches.
            # Compare after substantial warmup instead of rejecting cold-start growth.
            before=U.GetGuiResources(PTR(p._handle),0)
            for i in range(512):
                assert U.InvalidateRect(hwnd,None,True)
                assert U.UpdateWindow(hwnd)
            warmed=U.GetGuiResources(PTR(p._handle),0)
            for i in range(512):
                assert U.InvalidateRect(hwnd,None,True)
                assert U.UpdateWindow(hwnd)
            after=U.GetGuiResources(PTR(p._handle),0)
            second=colors(hwnd)
            print('PASS 1024 GDI repaints; pixels stable:',second,flush=True)
            print(f'GDI handles before={before} after512={warmed} after1024={after}',flush=True)
            assert after<=warmed+2, 'GDI handles keep growing after warmup'
            U.SendMessageW(hwnd,0x0010,0,0)
            out,err=p.communicate(timeout=5)
            print('EXIT',p.returncode,repr(out),repr(err),flush=True)
            assert p.returncode==0
            assert b'QI_STEP3_CLOSED' in out
            print('PASS Step 3 native liquid clipping, repaint, resource cleanup and close',flush=True)
        finally:
            if p.poll() is None:
                p.kill()
                p.communicate(timeout=3)

if __name__=='__main__':
    run()
