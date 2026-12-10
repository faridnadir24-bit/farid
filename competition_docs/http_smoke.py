"""Smoke test real loopback HTTP; no browser route interception. Temporary database."""
import os, sys, time, socket, subprocess, tempfile
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parents[1]

def main():
    with tempfile.TemporaryDirectory(prefix='reval-http-') as d:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        env = dict(os.environ, REVAL_DB=str(Path(d)/'ledger.db'), REVAL_SECURE_COOKIE='0')
        proc = subprocess.Popen([sys.executable,'-m','uvicorn','reval_npk.api:app','--host','127.0.0.1','--port',str(port),'--workers','1','--log-level','warning'], cwd=ROOT, env=env)
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False, timeout=10) as a, httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False, timeout=10) as b:
                for i in range(80):
                    try:
                        if a.get('/api/health').status_code==200: break
                    except httpx.TransportError: pass
                    if proc.poll() is not None: raise RuntimeError('server exited')
                    time.sleep(.15)
                else: raise RuntimeError('server not ready')
                def check(label, condition):
                    assert condition, label
                    print('PASS',label,flush=True)
                check('health version',a.get('/api/health').json()['version']=='0.5.0')
                check('static HTML/CSS/JS',all(a.get(x).status_code==200 for x in ['/','/style.css','/app.js']))
                check('security header',a.get('/').headers['x-frame-options']=='DENY')
                check('pinned numpy/scipy',a.get('/api/meta').json()['pinned'])
                check('baseline LP 80%',abs(a.post('/api/optimize',json={'delivery':.8}).json()['lp']['total']-1.355097)<1e-6)
                t=a.post('/api/ledger/request',json={'route':'biochar','mass_t':.5}).json()['id']
                check('reservation',a.post(f'/api/ledger/{t}/approve').json()['status']=='Reserved')
                check('session isolation',b.get('/api/ledger/transactions').json()['transactions']==[])
                check('other session cannot dispatch',b.post(f'/api/ledger/{t}/dispatch').status_code==409)
                check('dispatch and processing',all(a.post(f'/api/ledger/{t}/{action}').status_code==200 for action in ['dispatch','processing','return-pending']))
                check('return receipt',a.post(f'/api/ledger/{t}/return',json={'return_id':'HTTP-1','product_mass_t':.15,'conc':[33,1,100],'receipt_reference':'DEMO-RECEIPT'}).status_code==200)
                check('credit once',a.post('/api/ledger/verify/HTTP-1').status_code==200 and a.post('/api/ledger/verify/HTTP-1').status_code==409)
                check('hash chain',a.get('/api/ledger/audit').json()['chain']['ok'])
                check('invalid origin rejected',a.post('/api/ledger/reset-demo',headers={'origin':'https://other.example'}).status_code==403)
                check('reset isolated',b.post('/api/ledger/reset-demo').status_code==200 and len(a.get('/api/ledger/transactions').json()['transactions'])==1)
        finally:
            proc.terminate()
            try: proc.wait(10)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
if __name__=='__main__': main()
