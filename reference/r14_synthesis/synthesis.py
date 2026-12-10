"""R14 synthesis: reproduce prior LP results, then test dispatch gating.
All budgets, capacity, timing and actual delivery fractions are hypothetical.
Concentration envelope from six published Bulungan treatment means, not a population bound.
"""
from pathlib import Path
import json, numpy as np
from scipy.optimize import linprog
p=Path(__file__).parent
c=np.array([[8.8,.6,23.5],[6.3,.7,29.9],[8.7,.8,29.8],[8.7,.7,31.6],[9,1.2,31.1],[7.2,.9,28.3]])
C=c.max(axis=0); B=np.array([10.,2.,20.]); cap=1.754
r=np.array([[0,0,0],[.301*5/6.4,0,.301*15.7751/5.1902],[.78,0,.21]])
def solve(conc,d):
    A=np.vstack([cc[:,None]*(1-d*r.T) for cc in np.atleast_2d(conc)])
    res=linprog(-np.ones(3),A_ub=np.vstack([np.ones(3),A]),b_ub=np.r_[cap,np.tile(B,len(np.atleast_2d(conc)))],bounds=[(0,cap),(0,cap/2),(0,cap/2)],method='highs'); assert res.success
    return res.x
old=solve(np.array([8,1.2,16.5]),.8); fixed=solve(c,.5); linear=solve(c,0)
# One campaign, fixed budgets, no resets. Gross mass charged before dispatch,
# measured returns credited afterward, linked to original shipment. In this test
# actual concentration equals the box maximum and verified return is synthetic.
# Priority biochar then compost then direct, chosen for K retention, not globally optimal scheduling.
def gate(d, batch=.1):
    x=np.zeros(3); debt=np.zeros(3); gross=np.zeros(3); returned=np.zeros(3); peak=np.zeros(3); events=0
    limits=np.array([cap,cap/2,cap/2]); log=[]
    for k in range(10000):
        room=max(0,min((B-debt)/C)); q=min(batch,room,cap-x.sum())
        if q<1e-7: break
        j=next((j for j in [1,2,0] if limits[j]-x[j]>1e-7),None)
        if j is None: break
        q=min(q,limits[j]-x[j]); x[j]+=q; gross+=q*C; debt+=q*C; peak=np.maximum(peak,debt)
        assert np.all(debt<=B+1e-9)
        credit=q*C*r[j]*d; returned+=credit; debt-=credit; events+=1
        assert np.all(debt>=-1e-9)
        log.append([events,j,q,*debt])
    assert np.allclose(gross-returned,debt)
    return dict(total=float(x.sum()),allocation=x.tolist(),end_debt=debt.tolist(),peak=peak.tolist(),events=events,residual=float(np.max(np.abs(gross-returned-debt))))
out={'prior_nominal':old.tolist(),'prior_K_losses':(c[:,2]*(old.sum()-.8*(old@r)[2])).tolist(),'local_fixed_robust':fixed.tolist(),'linear':linear.tolist(),'fixed_no_delivery_K':float(C[2]*fixed.sum()),'gated':{str(d):gate(d) for d in [0,.5,.8,1]},'fixed_at_delivery':{str(d):(C*(fixed.sum()-d*(fixed@r))).tolist() for d in [0,.5,.8,1]},'full_recovery_requirements':np.maximum(0,1-B/(cap*C)).tolist()}
(p/'results.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
