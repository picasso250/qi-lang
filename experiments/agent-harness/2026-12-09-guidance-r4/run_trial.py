import json, os, pathlib, subprocess, sys, time, shutil
root=pathlib.Path(__file__).resolve().parent
node=shutil.which("node")
cli=str(pathlib.Path(os.environ["APPDATA"])/"npm/node_modules/@tencent-ai/codebuddy-code/bin/codebuddy")
assert node and pathlib.Path(cli).is_file()
def run(lang):
    work=root/lang
    args=[node,cli,"-p","--model","deepseek-v4.1-flash","--effort","medium","--output-format","stream-json","--verbose","--dangerously-skip-permissions","--tools","Read,Write,Edit,Bash,PowerShell,Glob,Grep","--allowedTools","Read,Write,Edit,Bash,PowerShell,Glob,Grep","--strict-mcp-config","--mcp-config",str(root/"empty-mcp.json"),"Read TASK.md and implement it now. Work only in your current trial directory."]
    env=os.environ.copy()
    env.pop("QI_AGENT_API_KEY",None)
    env.update(GOTOOLCHAIN="local",GOPROXY="off",GOSUMDB="off",GOWORK="off")
    started=time.time()
    with (root/(lang+".jsonl")).open("wb") as out,(root/(lang+".stderr")).open("wb") as err:
        p=subprocess.Popen(args,cwd=work,env=env,stdout=out,stderr=err)
        (root/(lang+".status.json")).write_text(json.dumps(dict(pid=p.pid,state="running",start=started)),encoding="utf8")
        rc=p.wait()
    result={}
    for line in (root/(lang+".jsonl")).read_text("utf8",errors="replace").splitlines():
        try:
            x=json.loads(line)
            if x.get("type")=="result": result={k:x.get(k) for k in ("subtype","is_error","num_turns","usage","errors","duration_ms")}
        except ValueError: pass
    status=dict(pid=p.pid,state="finished",exit=rc,seconds=round(time.time()-started,2),executable=(work/"agent.exe").is_file(),result=result)
    (root/(lang+".status.json")).write_text(json.dumps(status,indent=2),encoding="utf8")
    print(lang,json.dumps(status),flush=True)
if __name__ == "__main__":
    if sys.argv[1:] != ["--start"]:
        sys.exit("Prepared only. Pass --start to launch one Go trial.")
    if (root/"go.status.json").exists() or (root/"go.jsonl").exists():
        sys.exit("Existing run; create a new trial directory instead.")
    run("go")

