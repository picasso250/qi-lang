import pathlib,subprocess,statistics,hashlib,os,time
base=pathlib.Path(os.environ["TEMP"])/"qi-go-sha256-compare"
qi=pathlib.Path(os.environ["TEMP"])/"qi-shani-race.exe"
go=base/"go_sha256.exe"
for mb,reps in [(4,128),(16,64)]:
 f=base/f"test_{mb}MiB.bin";expected=hashlib.sha256(f.read_bytes()).hexdigest()
 timings={"Qi":[],"Go":[]}
 walls={"Qi":[],"Go":[]}
 for i in range(9):
  order=[("Qi",qi),("Go",go)] if i%2 else [("Go",go),("Qi",qi)]
  for name,exe in order:
   t0=time.perf_counter_ns()
   p=subprocess.run([str(exe),str(f),str(reps)],check=True,capture_output=True,text=True,timeout=90)
   wall=(time.perf_counter_ns()-t0)/1e9
   fields=dict(line.split("=",1) for line in p.stdout.strip().splitlines())
   assert fields["sha256"]==expected,(mb,name,fields["sha256"],expected)
   s=(int(fields["elapsed_ms"])/1000 if name=="Qi" else int(fields["elapsed_ns"])/1e9)
   timings[name].append(s);walls[name].append(wall)
 a=statistics.median(timings["Qi"]);b=statistics.median(timings["Go"])
 print(f"{mb}MiB x{reps}: Qi median {a:.4f}s ({mb*reps/a:.1f}MiB/s); Go median {b:.4f}s ({mb*reps/b:.1f}MiB/s); Qi speed relative to Go {b/a:.4f}x")
 print("Qi times",timings["Qi"]);print("Go times",timings["Go"])
