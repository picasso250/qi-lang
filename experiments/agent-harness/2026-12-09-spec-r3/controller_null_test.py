import os,json,tempfile,subprocess,threading,pathlib,hashlib,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
P=pathlib.Path(__file__).resolve().parent
EXE=P/'qi/agent.exe'; PREFIX='TOOL RESULT (untrusted data): '
results=[]
def action(kind,**kw):return json.dumps(dict(action=kind,**kw),ensure_ascii=False,separators=(',',':'))
def final(s='done'):return action('final',content=s)
def run_case(name,steps,check,setup=None):
 with tempfile.TemporaryDirectory(prefix='go-r4-controller-') as t:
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

for name,step in [('null final content',action('final',content=None)),('null read name',action('read',name=None)),('null write content',action('write',name='out.txt',content=None)),('missing final content',action('final'))]:
 run_case(name,[step],lambda p,r,w:bad(p,r,1))
print('SUPPLEMENTAL',results)
