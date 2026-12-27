import json,os,re,secrets,socket,subprocess,sys,threading,urllib.request,urllib.error,webbrowser
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
R=Path(__file__).parent; V=R/'vault'; V.mkdir(exist_ok=True); S=R/'data.json'; L=threading.Lock()
K=R/'pin.txt'
if not K.exists(): K.write_text(secrets.token_hex(4))
PIN=K.read_text().strip()
APPS={'notepad':{'win32':'notepad','darwin':'TextEdit','linux':'gedit'},'calculator':{'win32':'calc','darwin':'Calculator','linux':'gnome-calculator'},'files':{'win32':'explorer','darwin':'Finder','linux':'nautilus'},'spotify':{'win32':'spotify:','darwin':'Spotify','linux':'spotify'},'vscode':{'win32':'code','darwin':'Visual Studio Code','linux':'code'}}
safe=lambda s:re.sub(r'[^\w \-]','',str(s))[:60].strip() or 'untitled'
def notes():
    return [{'topic':p.parent.name,'title':p.stem,'text':p.read_text('utf8')} for p in V.glob('*/*.md') if p.parent.name!='Chats']
def load(): return json.loads(S.read_text('utf8')) if S.exists() else {'chats':{},'projects':{},'flows':{}}
class H(BaseHTTPRequestHandler):
    def out(s,d,c=200,t='application/json'):
        b=d if isinstance(d,bytes) else json.dumps(d).encode()
        s.send_response(c); s.send_header('Content-Type',t); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
    def ok(s): return secrets.compare_digest(s.headers.get('X-Pin','').encode(),PIN.encode())
    def body(s): return s.rfile.read(int(s.headers.get('Content-Length',0)))
    def ollama(s,path,data=None):
        try:
            with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:11434/'+path,data,{'Content-Type':'application/json'}),timeout=600) as r: s.out(r.read())
        except Exception as e: s.out({'error':'Ollama: %s'%e},502)
    def do_GET(s):
        if s.path in ('/','/index.html'): return s.out((R/'index.html').read_bytes(),t='text/html; charset=utf-8')
        if not s.ok(): return s.out({'error':'Wrong PIN'},401)
        if s.path=='/api/notes': return s.out(notes())
        if s.path=='/ollama/tags': return s.ollama('api/tags')
        s.out({},404)
    def do_POST(s):
        if not s.ok(): return s.out({'error':'Wrong PIN'},401)
        raw=s.body()
        if s.path in ('/ollama/chat','/ollama/generate'): return s.ollama('api/'+s.path.split('/')[-1],raw)
        d=json.loads(raw)
        with L:
            if s.path=='/api/sync':
                m=load()
                for k in m:
                    for i,v in d.get(k,{}).items():
                        if v['at']>m[k].get(i,{}).get('at',0):
                            m[k][i]=v
                            if k=='chats' and v.get('priv'):
                                f=V/'Chats'/(safe(i)+'.md'); f.parent.mkdir(exist_ok=True)
                                if v.get('del'): f.unlink(missing_ok=True); v['msgs']=[]
                                else: f.write_text('# '+v['title']+''.join('\n\n## '+x['role']+'\n'+x['text'] for x in v['msgs']),'utf8')
                S.write_text(json.dumps(m),'utf8'); return s.out(m)
            if s.path=='/api/note':
                f=V/safe(d['topic'])/(safe(d['title'])+'.md')
                if d.get('delete'): f.unlink(missing_ok=True)
                else: f.parent.mkdir(exist_ok=True); f.write_text(d['text'],'utf8')
                return s.out(notes())
        if s.path=='/api/open':
            a=APPS.get(d['app'],{}).get(sys.platform)
            if not a: return s.out({'error':'App not in the approved list'},404)
            if sys.platform=='win32': os.startfile(a)
            else: subprocess.Popen(['open','-a',a] if sys.platform=='darwin' else [a])
            return s.out({})
        s.out({},404)
    def log_message(*a): pass
if __name__=='__main__':
    u=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try: u.connect(('10.255.255.255',1)); ip=u.getsockname()[0]
    except OSError: ip='127.0.0.1'
    print(f'Laptop: http://localhost:8000\nPhone (same Wi-Fi): http://{ip}:8000\nPIN: {PIN}')
    srv=ThreadingHTTPServer(('0.0.0.0',8000),H); webbrowser.open('http://localhost:8000'); srv.serve_forever()
