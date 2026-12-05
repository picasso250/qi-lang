"""Qi Step 4 end-to-end: controlled snapshot -> repaint -> native refresh.

The GUI and all JSON decoding/painting are Qi. This is a Python test harness
that only observes Win32 messages and GDI pixels; never moves the mouse.
Uses QI_GUI_QUOTA_SNAPSHOT to avoid altering the real local quota snapshot.
"""
import ctypes as C
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from ctypes import wintypes as W

HERE=Path(__file__).resolve().parent
EXE=HERE/'step4_live.exe'
REAL=Path(os.environ['LOCALAPPDATA'])/'ai-quota'/'qi-gui-snapshot.json'
U=C.WinDLL('user32',use_last_error=True)
G=C.WinDLL('gdi32',use_last_error=True)
PTR=C.c_void_p
CALLBACK=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
U.EnumWindows.argtypes=[CALLBACK,W.LPARAM]
U.EnumWindows.restype=W.BOOL
U.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
U.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
U.GetDC.argtypes=[W.HWND]
U.GetDC.restype=PTR
U.ReleaseDC.argtypes=[W.HWND,PTR]
U.ReleaseDC.restype=C.c_int
U.InvalidateRect.argtypes=[W.HWND,PTR,W.BOOL]
U.InvalidateRect.restype=W.BOOL
U.UpdateWindow.argtypes=[W.HWND]
U.UpdateWindow.restype=W.BOOL
U.SendMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
U.SendMessageW.restype=C.c_ssize_t
U.SendMessageTimeoutW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)]
U.SendMessageTimeoutW.restype=C.c_size_t
G.GetPixel.argtypes=[PTR,C.c_int,C.c_int]
G.GetPixel.restype=W.DWORD

PALE=0xDDEFD4
GREEN=0x69A027

def find_window(pid):
    result=[]
    @CALLBACK
    def callback(hwnd,lparam):
        actual=W.DWORD()
        U.GetWindowThreadProcessId(hwnd,C.byref(actual))
        if actual.value==pid:
            class_name=C.create_unicode_buffer(128)
            U.GetClassNameW(hwnd,class_name,128)
            if class_name.value=='AIQuotaQiLive':
                result.append(hwnd)
        return True
    assert U.EnumWindows(callback,0)
    return result[0] if result else 0

def color(hwnd,x,y):
    dc=U.GetDC(hwnd)
    assert dc
    try:
        return G.GetPixel(dc,x,y)
    finally:
        U.ReleaseDC(hwnd,dc)

def repaint(hwnd):
    assert U.InvalidateRect(hwnd,None,True)
    assert U.UpdateWindow(hwnd)

def agy_min(snapshot):
    values=[]
    for group in snapshot.get('agy',{}).get('groups',[]):
        for window in group.get('windows',[]):
            if window.get('window')=='weekly' and window.get('remaining_percent') is not None:
                values.append(window['remaining_percent'])
    return int(min(values)) if values else -1

def expected_pixel(pct):
    # y325, where liquid begins at y=423-floor(341*pct/100)
    return GREEN if pct>=29 else PALE

def main():
    original=json.loads(REAL.read_text(encoding='utf-8'))
    print('REAL snapshot AGY weekly min=',agy_min(original),flush=True)
    with tempfile.TemporaryDirectory(prefix='qi-gui-step4-') as tmp:
        snap=Path(tmp)/'test-qi-quota.json'
        snap.write_text(json.dumps(original,ensure_ascii=False),encoding='utf-8')
        env=os.environ.copy()
        env['QI_GUI_QUOTA_SNAPSHOT']=str(snap)
        with subprocess.Popen([str(EXE)],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            try:
                hwnd=0
                for i in range(100):
                    hwnd=find_window(proc.pid)
                    if hwnd or proc.poll() is not None:break
                    time.sleep(.04)
                assert hwnd, f'no Qi GUI window (exit={proc.poll()})'
                print('Qi PID',proc.pid,'HWND',hwnd,flush=True)
                time.sleep(.2)
                repaint(hwnd)
                initial=color(hwnd,350,325)
                print('REAL initial AGY pixel',f'{initial:#08x}',flush=True)
                assert initial==expected_pixel(agy_min(original)),f'bad initial {initial:#x}'
                # Controlled fixture: demonstrate that paint reads percentages from Qi JSON,
                # not constants; do not touch user's actual data file.
                fixture=json.loads(json.dumps(original))
                for group in fixture.get('agy',{}).get('groups',[]):
                    for bucket in group.get('windows',[]):
                        if bucket.get('window')=='weekly':
                            bucket['remaining_percent']=80
                fixture['workbuddy']['remaining_credits']=64.0
                for win in fixture.get('codex',{}).get('windows',[]):
                    if win.get('window')=='weekly':win['remaining_percent']=17
                for win in fixture.get('gemini',{}).get('windows',[]):
                    if win.get('window')=='weekly':win['remaining_percent']=30
                snap.write_text(json.dumps(fixture,ensure_ascii=False),encoding='utf-8')
                repaint(hwnd)
                changed=color(hwnd,350,325)
                print('CONTROLLED 80% AGY pixel',f'{changed:#08x}',flush=True)
                assert changed==GREEN,'Qi did not apply controlled liquid level'
                assert initial!=changed,'fixture was not a change'
                # Test that repaint reading the same snapshot remains stable.
                t=time.perf_counter()
                for i in range(80):repaint(hwnd)
                print('80 Qi JSON+paint cycles in',round(time.perf_counter()-t,3),'s',flush=True)
                assert color(hwnd,350,325)==GREEN
                # Simulate a window click *message*, never actual mouse movement.
                start=time.perf_counter()
                returned=C.c_size_t()
                ok=U.SendMessageTimeoutW(hwnd,0x0202,0,0,2,25000,C.byref(returned))
                elapsed=round(time.perf_counter()-start,2)
                print('Qi WM_LBUTTONUP refresh result',ok,'duration',elapsed,'s',flush=True)
                assert ok,'click refresh timed out or failed'
                latest=json.loads(snap.read_text(encoding='utf-8'))
                print('Post-refresh snapshot AGY min',agy_min(latest),flush=True)
                assert latest.get('generated_at') and latest['generated_at']!=fixture['generated_at']
                repaint(hwnd)
                refreshed=color(hwnd,350,325)
                print('REFRESHED real AGY pixel',f'{refreshed:#08x}',flush=True)
                assert refreshed==expected_pixel(agy_min(latest))
                U.SendMessageW(hwnd,0x10,0,0)
                stdout,stderr=proc.communicate(timeout=6)
                print('EXIT',proc.returncode,stdout.decode(errors='replace').strip(),stderr.decode(errors='replace').strip(),flush=True)
                assert proc.returncode==0
                assert b'QI_STEP4_CLOSED' in stdout
                print('PASS Qi Step4 real CLI -> Qi JSON -> liquid -> refresh -> repaint -> exit',flush=True)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate(timeout=3)

if __name__=='__main__':
    main()
