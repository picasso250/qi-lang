# SSD dashboard — historical experiment

Retired on 2026-12-10 when lib/gui was removed. The original UI is available
in Git at f15a242; the data adapter and historical results below are preserved.
This directory no longer builds a dashboard executable.

The real resource-audit dashboard is a consumer of the experimental library.
It reads complete local reports under
~/projects/resource-audit/reports/continuous and uses disk number 1 (this
machine's C: mapping); this is a local demo, not a portable disk selector.

The 205-line data adapter is unchanged from the standalone Qi dashboard.
It uses the compact report schema, bounded reverse marker search and row
parsing, not a general streaming JSON parser. It caches up to 16 examined
reports, displays up to 12 windows, and omits unsupported/malformed reports.
Old schema-1 reports are not plotted. Partial final windows are shown as
actual window totals, not normalized hourly rates.

The GUI application shrank from 338 to 62 lines; the shared library currently
has 457 lines. Total application including the existing adapter: 267 lines.
The resulting executable is 123,904 bytes. On the local Windows desktop,
120 DPI (125%) and Per-Monitor V2 were verified. The initial inspected
window working set was 38.7 MiB, private commit 16.91 MiB; this is not the
same as the earlier 18.7 MiB standalone sample. The new backbuffer and DPI
increase costs; causality of the whole memory difference is not established.

Two library unit tests and a real-window smoke test pass. 128 repeated paints
kept GDI handle counts stable at 45. The first hidden launch was unsuccessful;
normal launch passed. A prior smoke assertion also failed because the test
process was not DPI aware; setting its own context fixed the measurement.
No claim that visual flicker is completely gone or memory stays below 20 MiB.
