"""Local simulation launcher. Run with the project's Python."""
import json,os,shutil,socket,subprocess,sys,tempfile,time,webbrowser
from pathlib import Path
from urllib.request import build_opener,ProxyHandler
ROOT=Path(__file__).resolve().parent
FRONT=ROOT/'frontend'


def ready(obj):
    if not isinstance(obj,dict) or obj.get("simulation_only") is not True:
        return False
    beds=obj.get("beds")
    if not isinstance(beds,list) or not beds:
        return False
    codes=set()
    for bed in beds:
        if not isinstance(bed,dict) or bed.get("state") not in ("available","cleaning","maintenance","reserved","inactive"):
            return False
        code=bed.get("code")
        if not isinstance(code,str) or not code.strip() or code in codes:
            return False
        codes.add(code)
    return True


def launch():
    npm=shutil.which("npm.cmd" if os.name=="nt" else "npm")
    if not npm:raise RuntimeError("npm required")
    with tempfile.TemporaryDirectory(prefix="wardlight_ui_") as output:
        subprocess.run([npm,"run","build","--","--outDir",output],cwd=FRONT,check=True)
        node="""import {preview} from 'vite';
const server=await preview({configFile:false,build:{outDir:process.argv[1]},
 preview:{host:'127.0.0.1',port:Number(process.argv[2]),strictPort:true,
 proxy:{'/api':{target:process.argv[3],changeOrigin:true,rewrite:p=>p.slice(4)}}}});
server.printUrls();
"""
        opener=build_opener(ProxyHandler({}))
        children=[]
        def start(api=None):
            for attempt in range(3):
                with socket.socket() as s:
                    s.bind(("127.0.0.1",0))
                    port=str(s.getsockname()[1])
                url="http://127.0.0.1:"+port
                args=["node","--input-type=module","-e",node,output,port,api] if api else [
                    sys.executable,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port",port]
                p=subprocess.Popen(args,cwd=FRONT if api else ROOT)
                children.append(p)
                for _ in range(60):
                    if p.poll() is not None:break
                    try:
                        with opener.open(url+("/api" if api else "")+"/hospital/wards",timeout=3) as response:
                            obj=json.load(response)
                        if ready(obj) and p.poll() is None:
                            return url
                    except (OSError,ValueError,KeyError):pass
                    time.sleep(.5)
                if p.poll() is None:raise RuntimeError("Hospital endpoint not ready at "+url)
            raise RuntimeError("Server exited. Check startup output.")
        try:
            url=start(start())
            print("WARDLIGHT READY",url,"Keep this window open. Ctrl+C stops both servers.",flush=True)
            webbrowser.open(url)
            while sum(p.poll() is None for p in children)==2:time.sleep(1)
        except KeyboardInterrupt:pass
        finally:
            for p in reversed(children):
                if p.poll() is None:
                    p.terminate()
                    try:p.wait(timeout=6)
                    except subprocess.TimeoutExpired:p.kill();p.wait()


if __name__=="__main__":launch()
