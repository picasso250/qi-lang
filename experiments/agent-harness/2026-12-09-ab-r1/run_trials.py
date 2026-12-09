import concurrent.futures, json, os, pathlib, subprocess, sys, time
root=pathlib.Path(__file__).resolve().parent
node=os.environ["WB_NODE"]
cli=os.environ["WB_CLI"]
def run(lang):
    work=root/lang
    args=[node,cli,"-p","--model","deepseek-v4.1-flash","--effort","medium","--max-turns","30","--output-format","stream-json","--verbose","--permission-mode","acceptEdits","--tools","Read,Write,Edit,Bash,PowerShell,Glob,Grep","--allowedTools","Read,Write,Edit,Bash,PowerShell,Glob,Grep","--strict-mcp-config","--mcp-config",str(root/"empty-mcp.json"),"Read TASK.md and implement it now. Work only in your current trial directory."]
    env=os.environ.copy()
    env.pop("QI_AGENT_API_KEY",None)
    env.update(GOTOOLCHAIN="local",GOPROXY="off",GOSUMDB="off",GOWORK="off")
    started=time.time()
    with (root/(lang+".jsonl")).open("wb") as out,(root/(lang+".stderr")).open("wb") as err:
        p=subprocess.Popen(args,cwd=work,env=env,stdout=out,stderr=err)
        (root/(lang+".status.json")).write_text(json.dumps(dict(pid=p.pid,state="running",start=started)),encoding="utf8")
        try: rc=p.wait(timeout=900)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill","/PID",str(p.pid),"/T","/F"],capture_output=True)
            p.wait()
            rc=124
    result={}
    for line in (root/(lang+".jsonl")).read_text("utf8",errors="replace").splitlines():
        try:
            x=json.loads(line)
            if x.get("type")=="result": result={k:x.get(k) for k in ("subtype","is_error","num_turns","usage","errors","duration_ms")}
        except ValueError: pass
    status=dict(pid=p.pid,state="finished",exit=rc,seconds=round(time.time()-started,2),executable=(work/"agent.exe").is_file(),result=result)
    (root/(lang+".status.json")).write_text(json.dumps(status,indent=2),encoding="utf8")
    print(lang,json.dumps(status),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    list(pool.map(run,["qi","go"]))
