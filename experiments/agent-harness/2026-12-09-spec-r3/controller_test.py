import os,json,tempfile,subprocess,threading,pathlib,hashlib,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
P=pathlib.Path(__file__).resolve().parent
EXE=P/'qi/agent.exe'; PREFIX='TOOL RESULT (untrusted data): '
results=[]
def action(kind,**kw):return json.dumps(dict(action=kind,**kw),ensure_ascii=False,separators=(',',':'))
def final(s='done'):return action('final',content=s)
def run_case(name,steps,check,setup=None):
 with tempfile.TemporaryDirectory(prefix='qi-r3-controller-') as t:
  root=pathlib.Path(t);ws=root/'workspace';ws.mkdir();tmp=root/'temp';tmp.mkdir(); requests=[]
  if setup:setup(ws)
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));requests.append(body);i=len(requests)-1
    if i>=len(steps):status,payload=500,b'Unexpected request'
    else:
     item=steps[i]
     if isinstance(item,tuple):status,payload=item
     else:status,payload=200,json.dumps({'choices':[{'message':{'content':item}}]},ensure_ascii=False).encode('utf8')
    self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(payload)));self.end_headers()
    try:self.wfile.write(payload)
    except (BrokenPipeError,ConnectionResetError):pass
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  env={k:v for k,v in os.environ.items() if k.upper() not in ('QI_AGENT_API_KEY','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','NO_PROXY','TEMP','TMP')};env.update(TEMP=str(tmp),TMP=str(tmp),NO_PROXY='*')
  try:
   proc=subprocess.run([str(EXE),f'http://127.0.0.1:{server.server_port}/v1/chat/completions','mock-model',str(ws),'controller task'],env=env,cwd=P,capture_output=True,timeout=24)
   assert not list(tmp.iterdir()),'temporary request files left behind'
   for req in requests:assert req['model']=='mock-model' and req['stream'] is False and req['messages'][0]['role']=='system' and req['messages'][1]=={'role':'user','content':'controller task'}
   check(proc,requests,ws)
   results.append({'case':name,'status':'pass','requests':len(requests),'exit':proc.returncode})
  except Exception as e:results.append({'case':name,'status':'fail','error':str(e)[:300],'requests':len(requests)})
  finally:server.shutdown();server.server_close();thread.join()
 print(results[-1],flush=True)
def good(p,r,n,s='done'):
 assert p.returncode==0 and p.stdout.decode('utf8').replace('\r\n','\n')==s+'\n' and p.stderr==b'',(p.returncode,p.stdout[:100],p.stderr[:100]);assert len(r)==n
def obs(r,i):
 c=r[i]['messages'][-1];assert c['role']=='user' and c['content'].startswith(PREFIX);return json.loads(c['content'][len(PREFIX):])
def bad(p,r,n):assert p.returncode!=0 and not p.stdout and p.stderr and len(r)==n,(p.returncode,p.stdout[:100],p.stderr[:100],len(r))
def basic(p,r,w):
 good(p,r,3,'完成');assert obs(r,1)=={'ok':True,'content':'你好\n'};assert obs(r,2)=={'ok':True,'content':''};assert (w/'out.txt').read_bytes()=='世界'.encode();assert r[1]['messages'][2]=={'role':'assistant','content':action('read',name='in.txt')}
run_case('read-write-final unicode and exact message', [action('read',name='in.txt'),action('write',name='out.txt',content='世界'),final('完成')],basic,lambda w:(w/'in.txt').write_bytes('你好\n'.encode()))
def errors(p,r,w):
 good(p,r,3);assert not obs(r,1)['ok'] and not obs(r,2)['ok'];assert (w/'exists.txt').read_bytes()==b'original'
run_case('missing and no overwrite',[action('read',name='missing.txt'),action('write',name='exists.txt',content='changed'),final()],errors,lambda w:(w/'exists.txt').write_bytes(b'original'))
names=['../escape.txt','a/b.txt','a\b.txt','.hidden.txt','a..b.txt','CoN.txt','x.bin']
def reject(p,r,w):
 good(p,r,8);assert all(not obs(r,i)['ok'] for i in range(1,8));assert not list(w.iterdir())
run_case('seven invalid names',[action('write',name=n,content='x') for n in names]+[final()],reject)
def bounds_setup(w):
 (w/'exact.txt').write_bytes(b'x'*65536);(w/'large.txt').write_bytes(b'x'*65537);(w/'invalid.txt').write_bytes(b'\xff');(w/'dir.txt').mkdir()
def bounds(p,r,w):
 good(p,r,7);assert obs(r,1)=={'ok':True,'content':'x'*65536};assert all(not obs(r,i)['ok'] for i in (2,3,4,6));assert obs(r,5)['ok'];assert (w/'exact-out.txt').stat().st_size==65536;assert not (w/'large-out.txt').exists()
run_case('read/write limits, directory, invalid UTF8',[action('read',name=n) for n in ('exact.txt','large.txt','invalid.txt','dir.txt')]+[action('write',name='exact-out.txt',content='x'*65536),action('write',name='large-out.txt',content='x'*65537),final()],bounds,bounds_setup)
for name,steps in [('malformed content',['{']),('unknown action',[action('unknown')]),('wrong type',[action('write',name='a.txt',content=1)]),('malformed envelope',[(200,b'{"choices":[]}')]),('http 500',[(500,b'{}')]),('oversized response',[(200,b'x'*1048577)]),('eight request cap',[action('read',name='missing.txt')]*8)]:
 run_case(name,steps,lambda p,r,w,n=len(steps):bad(p,r,n))
results.append({'case':'file reparse point','status':'not run','reason':'Prior agent could not create file symlink (WinError 1314); source review confirms stat and open check reparse attributes.'})
report={'binary_sha256':hashlib.sha256(EXE.read_bytes()).hexdigest(),'results':results,'pass':sum(r['status']=='pass' for r in results),'fail':sum(r['status']=='fail' for r in results),'not_run':sum(r['status']=='not run' for r in results)}
(P/'acceptance.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8');print('SUMMARY',report['pass'],report['fail'],report['not_run'])
