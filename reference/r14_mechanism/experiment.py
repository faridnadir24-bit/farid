import numpy as np, json, csv
from pathlib import Path
from scipy.optimize import linprog
p=Path(__file__).parent
# Table 1-2, https://pmc.ncbi.nlm.nih.gov/articles/PMC12222514/ ; kg/t as reported, approximate common mass basis.
elements=['C','N','P','K']; raw=np.array([347,6.4,.3615,5.1902]); char=np.array([469,5,1.2816,15.7751]); y=.301
rec=y*char/raw
# ± SD sensitivity envelope (not confidence interval), assume independent extremes
rawsd=np.array([5,.1,.006,.0371]); charsd=np.array([2,.4,.0086,.1458]); ys=.008
low=(y-ys)*(char-charsd)/(raw+rawsd); high=(y+ys)*(char+charsd)/(raw-rawsd)
# P recovery >1 is an audit flag, not extra P. Unknown P is conservatively credited zero in certified case.
# Compost observed C/N/K loss 84/22/79% from https://doi.org/10.1080/00380768.2012.658581 ; P not available.
# Ash values below entirely assumed, not experimental. N zero assumed for complete combustion.
# All recovery values below are transferred scenarios, not calibrated Indonesia.
cap=1.754; budget=np.array([10.,2.,20.]); c=np.array([8.,1.2,16.5]); delivery=.8
required=np.maximum(0,1-budget/(cap*c))
# physical recovery credit for NPK. Unverified P set to zero, not clipped and called measured.
routes={'export':np.zeros(3),'biochar':np.array([rec[1],0,rec[3]]),'compost':np.array([.78,0,.21]),'ash_scenario':np.array([0,.7,.7])}
results={}
for name,r in routes.items():
    loss=c*(1-delivery*r)
    max_t=min(cap,*np.divide(budget,loss,out=np.full(3,np.inf),where=loss>0))
    results[name]={'recovery':r.tolist(),'loss_per_t':loss.tolist(),'max_t':max_t,'limiting': ['N','P','K'][np.argmin(budget/loss)] if max_t<cap-1e-9 else 'collection'}
# Mix optimization with common max 50% cap for each processing route.
def solve(names, returns, d):
    A=np.array([c*(1-d*returns[n]) for n in names]).T
    sol=linprog(-np.ones(len(names)),A_ub=np.vstack([np.ones(len(names)),A]),b_ub=np.r_[cap,budget],bounds=[(0,cap if n=='export' else cap/2) for n in names],method='highs')
    assert sol.success
    x=sol.x; inp=c*x.sum(); returned=np.array([d*returns[n]*xj*c for n,xj in zip(names,x)]).sum(axis=0); loss=A@x
    assert np.max(np.abs(inp-returned-loss))<1e-9 and np.all(loss<=budget+1e-8)
    return {'allocation':dict(zip(names,x.tolist())),'total':float(x.sum()),'loss':loss.tolist(),'returned':returned.tolist(),'residual':float(np.max(np.abs(inp-returned-loss)))}
nominal=solve(['export','biochar','compost'],routes,.8)
conservative=routes.copy(); conservative['biochar']=np.array([low[1],0,low[3]])
stress=solve(['export','biochar','compost'],conservative,.5)
# Out-of-design delivery failure for same allocation (no return).
fail=c*nominal['total']
# Methane (IPCC 2019 factors reproduced in Isometric; equal mass rate on reported basis; not feedstock-equivalent)
# No biochar/ash coefficient inferred; season 120 d scenario.
base=1.18*120; methane={}
for regime,w in [('flood',1),('AWD',.55)]:
    methane[regime]={n:base*w*(1+2*f)**.59 for n,f in [('none',0),('late_straw',1),('early_straw',.19),('compost',.17)]}
# Monte Carlo scenario: variation across transferred biochar process measurement envelope and hypothetical return logistics;
# independent uniform sensitivity, not statistical inference. P is not credited.
rng=np.random.default_rng(42); size=100000
nn=rng.uniform(low[1],high[1],size); kk=rng.uniform(low[3],min(1,high[3]),size); dd=rng.uniform(.5,1,size)
L=c[None,:]*(1-dd[:,None]*np.column_stack([nn,np.zeros(size),kk])); total=np.minimum(cap,np.min(budget/L,axis=1));
# fixed full collection with all biochar, no processing capacity restriction in single-route test
violation=(cap*L>budget).any(axis=1)
# source extraction saved
with open(p/'source_data.csv','w',newline='') as f:
    w=csv.writer(f);w.writerow(['element','raw_kg_per_t','biochar_kg_per_t','raw_sd','biochar_sd','mass_yield','source']);
    for i,e in enumerate(elements): w.writerow([e,raw[i],char[i],rawsd[i],charsd[i],y,'https://pmc.ncbi.nlm.nih.gov/articles/PMC12222514/'])
out={'recovery':dict(zip(elements,rec.tolist())),'lower':dict(zip(elements,low.tolist())),'upper':dict(zip(elements,high.tolist())),'required_return':required.tolist(),'routes':results,'mix_nominal':nominal,'mix_conservative':stress,'nominal_delivery_failure':fail.tolist(),'methane':methane,'MC_quantiles':np.quantile(total,[.025,.5,.975]).tolist(),'MC_full_collection_violation':float(violation.mean()),'MC_binding_counts':dict(zip(['N','P','K'],np.bincount(np.argmin(budget/L,axis=1),minlength=3).tolist()))}
(p/'results.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
