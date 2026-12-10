import numpy as np, csv, json
from scipy.optimize import linprog
from pathlib import Path
p=Path(__file__).parent
# Published treatment means, Table 3, Sukristiyonubowo et al. 2012, DOI 10.5400/jts.2012.17.2.115
# Percent elemental N,P,K in dried straw; convert to kg/t DM. Not individual observations.
c=np.array([[.88,.06,2.35],[.63,.07,2.99],[.87,.08,2.98],[.87,.07,3.16],[.90,.12,3.11],[.72,.09,2.83]])*10
pati=np.array([[-36,-7],[-59,-51],[-71,-41],[-64,-26],[-61,9]])
cap=1.754; B=np.array([10,2,20]); prior=np.array([8,1.2,16.5]); r=np.array([[0,0,0],[.301*5/6.4,0,.301*15.7751/5.1902],[.78,0,.21]])
# Recovery from prior studies; no P credit; all budgets and capacities are hypothetical.
def A(conc,d,rec=r):return conc[:,None]*(1-d*rec.T)
def solve(concs,d,rec=r):
    mat=np.vstack([A(cc,d,rec) for cc in np.atleast_2d(concs)])
    sol=linprog(-np.ones(3),A_ub=np.vstack([np.ones(3),mat]),b_ub=np.r_[cap,np.tile(B,len(np.atleast_2d(concs)))],bounds=[(0,cap),(0,cap/2),(0,cap/2)],method='highs')
    assert sol.success
    return sol.x
old=solve(prior,.8); oldrob=solve(prior,.5)
localrob=solve(c,.5)
rows=[]
for i,cc in enumerate(c):
    x=solve(cc,.8); losses=A(cc,.8)@old; locloss=A(cc,.5)@localrob
    rows.append(dict(treatment=f'T{i}',NPK_kg_per_t=cc.tolist(),old_loss=losses.tolist(),old_feasible=bool(np.all(losses<=B+1e-9)),local_linear=float(min(cap,* (B/cc))),local_mix=float(x.sum()),local_allocation=x.tolist(),local_robust_loss=locloss.tolist(),local_robust_feasible=bool(np.all(locloss<=B+1e-9))))
# empirical mean scenarios (resampling treatments, not population inference); hypothetical delivery uniform
rng=np.random.default_rng(2027); n=100000; cs=c[rng.integers(0,len(c),n)]; d=rng.uniform(.5,1,n)
def eval_policy(x):
    ret=d[:,None]*cs*(x@r); removed=cs*x.sum(); loss=removed-ret
    return dict(throughput=float(x.sum()),violation=float(np.mean(np.any(loss>B+1e-9,axis=1))),K_quantiles=np.quantile(loss[:,2],[.025,.5,.975]).tolist(),residual=float(np.max(np.abs(removed-ret-loss))))
policies={'old_nominal':old,'old_delivery_robust':oldrob,'local_six_case_robust':localrob,'local_box_robust':solve(c.max(axis=0),.5),'no_return_robust':solve(c,0)}
# fixed allocation out of envelope: failure to return, or 20% more concentrated straw
stress={k:{'zero_delivery_max_K':float(max((A(cc,0)@x)[2] for cc in c)),'plus20pct_any_violation':bool(any(np.any(A(cc*1.2,.5)@x>B+1e-9) for cc in c))} for k,x in policies.items()}
# AWD holdout comparison from Setyanto et al. 2018: relative reductions, not absolute emissions
climate={'prediction_reduction_pct':45,'observed_AWD_reduction_pct':35,'observed_AWDS_reduction_pct':38,'error_AWD_pp':10,'error_AWDS_pp':7,'prediction_to_observed_AWD_emissions_ratio':.55/.65}
# economic break-even: nutrient mass equivalent to pure product at assumed nutrient grades, no market price
# KCl 60% K2O; P fertilizer 36% P2O5, urea 46% N. Actual plant availability unmeasured.
grades=np.array([.46,.36*(2*30.973761998)/(2*30.973761998+5*15.999),.60*(2*39.0983)/(2*39.0983+15.999)])
# maximum material-equivalent credits per tonne input under local robust solution, d=.5 and observed composition
credits=np.array([cc*(.5*(localrob@r))/localrob.sum()/grades for cc in c])
out={'scenario_parameters':{'cap_t_per_ha':cap,'budget_NPK_kg_per_ha':B.tolist(),'recovery_matrix':r.tolist()},'rows':rows,'policy':{k:{'allocation':v.tolist(),**eval_policy(v)} for k,v in policies.items()},'stress':stress,'Pati_negative_count':int((pati<0).sum()),'climate':climate,'fertilizer_mass_equivalent_kg_per_t_input_min':credits.min(axis=0).tolist(),'fertilizer_mass_equivalent_kg_per_t_input_max':credits.max(axis=0).tolist(),'fertilizer_grades_elemental':grades.tolist()}
(p/'results.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
with (p/'bulungan_table3.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['treatment','N_kg_t_DM','P_kg_t_DM','K_kg_t_DM','source']);w.writerows([[f'T{i}',*cc,'https://doi.org/10.5400/jts.2012.17.2.115'] for i,cc in enumerate(c)])
with (p/'pati_balance.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['treatment','DSR_kg_K_ha','TPR_kg_K_ha','source']);w.writerows([[name,*v,'https://www.scielo.cl/article_plus.php?lng=es&pid=S0718-58392022000100033&tlng=en'] for name,v in zip(['control','NP','NPK','NP+compost','NPK+compost'],pati)])
