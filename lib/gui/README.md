# lib/gui (Windows experiment)

A single-window, immediate-mode GDI GUI library for Qi. Import by relative path.
Uses the sibling lib/win32 for native declarations, constants and ABI records.
No compiler/runtime changes, no external runtime dependencies beyond Win32.
Requires Windows 10 1703+ (Per-Monitor V2 APIs), x64.

```qi
fun main(): void {
    let count = [0]
    let frame = fun(ui: gui.UI): void {
        if ui.button(gui.rect(20,20,130,36),"Increment") { count[0] += 1 }
        ui.text(20,70,str(count[0]),24,700,ui.theme.ink)
    }
    match gui.run("Qi GUI",320,200,0,gui.dark(),frame) {
        ok(_) => {}
        err(e) => panic(str(e))
    }
}
import "../../lib/gui"
```

- UI is a borrowed frame value. Do not store it, retain its DC, or call it after
  the frame returns. The frame runs synchronously on the owner thread, outside
  the native WndProc. Mutable application state can be captured via list/map.
- Initial frame and timer frames set tick=true. A queued mouse-up frame
  exposes clicked, mouse_x, mouse_y in logical coordinates. button returns a
  hit on that frame only. This is not a full pressed/focus/accessibility model.
- Coordinates are in a fixed logical canvas, scaled to the physical client
  rectangle. Layout supports Rect.row, column, inset and contains; widgets
  include panels, text, buttons, metrics, progress, bar charts and rankings.
  No automatic flow, text wrapping, keyboard navigation, IME or multiple windows.
- On each render, GDI draws into an owned compatible bitmap and DC; WM_PAINT
  blits that buffer without re-entering application callbacks. WM_ERASEBKGND
  is suppressed; resizing replaces the buffer and schedules a frame.
  During resize, a background fallback is possible until the next frame.
- DPI awareness is requested before creating the window; WM_DPICHANGED uses
  the suggested rectangle. Text uses UTF-16 Win32 APIs via std/ffi.wstr; invalid UTF-8 and embedded NUL are rejected. The library does not
  override an already-set process DPI context. DPI transition between monitors
  and visual flicker have not been human-verified.
- Run is blocking; slow I/O in a frame blocks the UI thread. Use normal console
  launch; console-subsystem and hidden/no-console startup need further testing.
  No Linux backend, D2D/DirectWrite, or production-level fault isolation yet.

## Test

From the repository root:

```powershell
.\build\qi.exe test lib/gui
.\build\qi.exe build -o build/gui-smoke.exe experiments/gui_smoke
python experiments/gui_smoke/smoke.py build/gui-smoke.exe
.\build\qi.exe build -o build/ssd-dashboard.exe experiments/ssd_dashboard
.\build\ssd-dashboard.exe
```

The smoke test needs an interactive Windows desktop; it targets only its own
spawned PID, uses queued window messages (no real cursor movement), verifies
DPI context, colors, timer, click, resize, GDI handle stability and clean exit.
It is not an unattended CI test.
