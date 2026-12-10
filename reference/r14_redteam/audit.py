"""Red-team simulation: all timing, budgets, capacities and delivery assumptions are synthetic.
Concentration envelope and recovery proxies are reused from synthesis.py, not locally validated.
Horizon includes dispatch AND returns; no credit after horizon for in-horizon decisions.
"""
import numpy as np, json
from pathlib import Path
C=np.array([9.,1.2,31.6]); B=np.array([10.,2.,20.]); cap=1.754
r=np.array([[0,0,0],[.301*5/6.4,0,.301*15.7751/5.1902],[.78,0,.21]])
limits=np.array([cap,cap/2,cap/2])

def simulate(horizon, delay, delivery, actual_scale=1., conservative_scale=1., min_batch=0., duplicate=False, skip_small=False):
    x=np.zeros(3); debit=np.zeros(3); returned=np.zeros(3); actual=np.zeros(3); actual_return=np.zeros(3); peak=np.zeros(3); events=[]; queue=[]; used=set(); Cbound=C*conservative_scale; Ca=C*actual_scale
    def verify(day):
        nonlocal returned, actual_return
        for due,uid,credit in queue:
            if due<=day and uid not in used:
                # credit lower/equal to reserved exported mass; duplicate ids ignored
                returned+=credit; actual_return+=credit; used.add(uid)
                if duplicate: # replay same id is explicitly ignored
                    assert uid in used
    for day in range(horizon):
        verify(day)
        debt=debit-returned
        room=max(0.,float(np.min((B-debt)/Cbound)))
        q=min(.1,room,cap-x.sum())
        j=next((j for j in (1,2,0) if limits[j]-x[j]>1e-10 and (not skip_small or min(q,limits[j]-x[j])+1e-10>=min_batch)),None)
        if j is not None:
            q=min(q,limits[j]-x[j])
            if q>1e-10 and q+1e-10>=min_batch:
                x[j]+=q; debit+=q*Cbound; actual+=q*Ca
                queue.append((day+delay,len(events),q*np.minimum(Ca,Cbound)*r[j]*delivery))
                if duplicate: queue.append(queue[-1])
                events.append((day,j,q))
                peak=np.maximum(peak,actual-actual_return)
                assert np.all(debit-returned<=B+1e-8)
        verify(day)
    verify(horizon-1)
    return dict(total=float(x.sum()),peak_K=float(peak[2]),end_K=float((actual-actual_return)[2]),book_K=float((debit-returned)[2]),dispatches=len(events),outstanding_returns=len({uid for _,uid,_ in queue}-used),violates=bool(np.any(peak>B+1e-8)))

out={'delay_table':{str(h):{str(d):simulate(h,d,.8) for d in (0,1,7,30,60)} for h in (10,30,60)},'delivery_table':{str(v):simulate(30,7,v) for v in (0,.5,.8,1)},'misestimated':simulate(30,7,.8,actual_scale=1.2),'adjusted':simulate(30,7,.8,actual_scale=1.2,conservative_scale=1.2),'min_batch':{str(b):simulate(30,7,.8,min_batch=b) for b in (0,.02,.05,.1)},'duplicate_replay':simulate(30,7,.8,duplicate=True)}
out['min_batch_skip_small']={str(b):simulate(30,7,.8,min_batch=b,skip_small=True) for b in (.02,.05,.1)}
assert out['duplicate_replay']==out['delivery_table']['0.8']
assert all(not row['violates'] for sub in out['delay_table'].values() for row in sub.values())
# explicit replay and concurrent stale read counterexamples (K only)
base=18.; credit=1.; q=.06; debit=q*C[2]
out['counterexamples']={'duplicate_credit_true_debt':base-credit+0.12*C[2],'duplicate_credit_book_debt':base-2*credit+0.12*C[2], 'concurrent_true_debt':base+2*debit,'individual_debt':base+debit}
Path(__file__).with_name('results.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
