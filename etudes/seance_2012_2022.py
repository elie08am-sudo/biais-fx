"""Étude du 28/12/2026 : trader la séance dans le sens du biais, est-ce rentable, et à partir de quelle fiabilité ?
Données : bougies 15 minutes, 11 paires, novembre 2012 à mars 2022 (github.com/ejtraderLabs/historical-data), VIX et pétrole (github.com/datasets).
Usage : python etudes/seance_2012_2022.py <dossier des données>. Heure des fichiers = Paris + 1 h. Séance = 9 h à 18 h à Paris.
Quand le stop et la cible sont touchés dans la même bougie, le stop est compté : cible d'abord, les seuils baissent de 0,1 à 1,2 point.
Hors swaps, glissements et écarts élargis. N'est pas lancé par le bot."""
import math, os, sys
import numpy as np, pandas as pd
P = os.path.join(sys.argv[1], "hd", "")
PAIRES=["EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","USDCHF","EURJPY","GBPJPY","AUDJPY","EURGBP","EURCHF"]
# coût aller-retour supposé, en pips (écart + commission)
COUT=dict(EURUSD=.8,GBPUSD=1.2,USDJPY=.9,AUDUSD=1.0,USDCAD=1.3,USDCHF=1.2,EURJPY=1.4,GBPJPY=2.2,AUDJPY=1.6,EURGBP=1.2,EURCHF=1.5)
def charge(p):
    d=pd.read_csv(P+f"{p}/{p}m15.csv"); col=d.columns[0]; d["t"]=pd.to_datetime(d[col]); d=d.drop_duplicates("t")
    d["j"]=d.t.dt.normalize(); d["b"]=(d.t.dt.hour*60+d.t.dt.minute)//15
    d=d[d.t.dt.weekday<5]
    e=1e5 if "JPY" not in p else 1e3
    M={k:d.pivot(index="j",columns="b",values=k).reindex(columns=range(96)) for k in("open","high","low","close")}
    ok=M["close"].iloc[:,32:80].notna().sum(axis=1)>=44
    J=M["close"].index[ok]; A={}
    c=M["close"].loc[J].ffill(axis=1).bfill(axis=1)
    A["c"]=c.values/e
    for k in("open","high","low"): A[k[0]]=M[k].loc[J].fillna(c).values/e
    rng=A["h"].max(1)-A["l"].min(1); atr=pd.Series(rng).rolling(20).mean().shift(1).values
    v=d.pivot(index="j",columns="b",values="tick_volume").reindex(columns=range(96)).loc[J]
    A.update(j=J,atr=atr,rng=rng,vol=v.values,pip=.0001 if "JPY" not in p else .01); return A


# ================ 1. Fiabilité nécessaire pour couvrir les coûts, par façon de trader
# Séance : 9 h -> 18 h à Paris = créneaux 40 à 75 (heure du fichier = Paris + 1)
D0,D1=40,76
def sim(A,s,entree,dirs,stop,cible,fin=D1,limite=None,jusque=60):
    """Résultat en R, brut puis net. dirs ±1 par jour ; stop en fraction d'ATR ; cible en R ou None. Stop touché d'abord si doute."""
    n=len(A["j"]); atr=A["atr"]; o=A["o"][:,entree]; px=o.copy(); deb=np.full(n,entree)
    if limite is not None:
        px=o-dirs*limite*atr; touche=np.where(dirs[:,None]>0,A["l"][:,entree:jusque]<=px[:,None],A["h"][:,entree:jusque]>=px[:,None])
        k=touche.argmax(1); deb=np.where(touche.any(1),entree+k,-1)
    S=stop*atr; res=np.full(n,np.nan); st=px-dirs*S; tg=px+dirs*(cible or 99)*S
    vivant=(deb>=0)&np.isfinite(atr)
    for b in range(entree,fin):
        act=vivant&np.isnan(res)&(deb<=b)
        hi,lo=A["h"][:,b],A["l"][:,b]
        ts=np.where(dirs>0,lo<=st,hi>=st); tt=np.where(dirs>0,hi>=tg,lo<=tg)
        if limite is not None: tt=tt&(deb<b)   # sur la bougie d'entrée, pas de cible
        res=np.where(act&ts,-1.0,np.where(act&tt&~ts,cible or 99,res))
    fc=dirs*(A["c"][:,fin-1]-px)/S
    res=np.where(vivant&np.isnan(res),fc,res)
    return res, res-COUT[s]*A["pip"]/S
styles={"Tenir la séance, stop 0,5 ATR":dict(stop=.5,cible=None),
"Intraday, stop 0,3 ATR, cible 2R":dict(stop=.3,cible=2),
"Repli puis entrée, stop 0,25, cible 2R":dict(stop=.25,cible=2,limite=.15),
"Serré, stop 0,15 ATR, cible 2R":dict(stop=.15,cible=2),
"Serré, stop 0,15 ATR, cible 1R":dict(stop=.15,cible=1)}
T={}
for s in PAIRES:
    A=charge(s); vrai=np.sign(A["c"][:,D1-1]-A["o"][:,D0]); vrai[vrai==0]=1
    pips=np.nanmean(A["atr"])/A["pip"]
    for n,k in styles.items():
        g=sim(A,s,D0,vrai,**k); f=sim(A,s,D0,-vrai,**k)
        T.setdefault(n,[]).append((s,g,f,A["j"],pips*k["stop"]))
print(f"{'style':42s} stop(pips) coût(R)  net selon la fiabilité du sens de la séance : 50   52   55   58   60   65  | seuil")
for n,l in T.items():
    G=np.concatenate([x[1][1] for x in l]); F=np.concatenate([x[2][1] for x in l]); Gb=np.concatenate([x[1][0] for x in l]); Fb=np.concatenate([x[2][0] for x in l])
    # moyenne par signal : un ordre non exécuté vaut 0
    m=lambda x:np.nansum(x)/np.isfinite(x).sum()
    pg,pf=np.isfinite(G).mean(),np.isfinite(F).mean()
    e=lambda p,a,b:(p*np.nansum(a)/len(a)+(1-p)*np.nansum(b)/len(b))/(p*pg+(1-p)*pf)
    c=e(.5,Gb,Fb)-e(.5,G,F); q=np.linspace(.4,.9,5001); seuil=q[np.argmax([e(x,G,F)>0 for x in q])]
    print(f"{n:42s} {np.mean([x[4] for x in l]):6.1f}   {c:.3f}   "+"  ".join(f"{e(p,G,F):+.3f}" for p in(.5,.52,.55,.58,.6,.65))+f"  | {seuil*100:.1f} %   (sens juste : {m(G):+.2f} R, réussite {np.nanmean(G>0)*100:.0f} %)")


# ================ 2. Ce qui prédit, ou non, le sens de la séance
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import mesures as M
S={s:charge(s) for s in PAIRES}
J=sorted(set.intersection(*[set(A["j"]) for A in S.values()])); J=pd.DatetimeIndex(J); print("jours communs",len(J),J[0].date(),J[-1].date())
I={s:A["j"].get_indexer(J) for s,A in S.items()}
g=lambda s,k,b:S[s][k][I[s],b]; atr={s:S[s]["atr"][I[s]] for s in PAIRES}
seance={s:(g(s,"c",75)-g(s,"o",40))/atr[s] for s in PAIRES}
apres={s:(g(s,"c",75)-g(s,"o",44))/atr[s] for s in PAIRES}
premiere={s:(g(s,"c",43)-g(s,"o",40))/atr[s] for s in PAIRES}
nuit={s:(g(s,"c",39)-g(s,"o",0))/atr[s] for s in PAIRES}
veille={s:np.r_[np.nan,((g(s,"c",95)-g(s,"o",0))/atr[s])[:-1]] for s in PAIRES}
sem={s:np.r_[[np.nan]*5,((g(s,"c",95)[4:]-g(s,"o",0)[:-4])/atr[s][4:])[:-1]] for s in PAIRES}
v=pd.read_csv(sys.argv[1]+"/finance-vix/data/vix-daily.csv",index_col=0,parse_dates=True); v.columns=[c.lower() for c in v.columns]; v=v["close"]; b=pd.read_csv(sys.argv[1]+"/oil-prices/data/brent-daily.csv",index_col=0,parse_dates=True).iloc[:,0]
def var(x,n):
    x=x[~x.index.duplicated()].sort_index(); r=[]
    for d in J:
        a=x[:d-pd.Timedelta(days=1)]; z=a[:a.index[-1]-pd.Timedelta(days=n)]; r.append(math.log(a.iloc[-1]/z.iloc[-1]) if a.iloc[-1]>0 and z.iloc[-1]>0 else 0)
    return np.array(r)
dv7,dv1,db7=var(v,7),var(v,1),var(b,7)
def dev(kv,kb):
    z={d:np.clip(-kv,-2,2)*M.RISQUE.get(d,0)+.5*np.clip(kb,-2,2)*M.PETROLE.get(d,0) for d in M.DEVISES}; m=sum(z.values())/8; return {d:x-m for d,x in z.items()}
bot=dev(dv7/.15,db7/.06); vif=dev(dv1/.08,0*db7)
sp=lambda z:{s:z[s[:3]]-z[s[3:]] for s in PAIRES}
def juge(nom,sig,mvt,seuil=0):
    x=np.stack([sig[s] for s in PAIRES],1); y=np.stack([mvt[s] for s in PAIRES],1); ok=np.isfinite(x)&np.isfinite(y)&(np.abs(x)>seuil)&(y!=0)
    d=np.where(ok,np.sign(x)*np.sign(y)>0,0).sum(1); n=ok.sum(1); p=d.sum()/n.sum(); e=math.sqrt(((d-p*n)**2).sum())/n.sum()
    pips=np.where(ok,np.sign(x)*y*np.stack([atr[s]/S[s]["pip"] for s in PAIRES],1),0); gp=pips.sum()/n.sum(); c=(ok*np.array([COUT[s] for s in PAIRES])).sum()/n.sum()
    k=len(d)//2; h=[d[:k].sum()/n[:k].sum(),d[k:].sum()/n[k:].sum()]
    print(f"{nom:58s} n={n.sum():6d}  juste {100*p:.1f} % [{100*(p-1.96*e):.1f} ; {100*(p+1.96*e):.1f}]  moitiés {100*h[0]:.1f}/{100*h[1]:.1f}  gain moyen {gp:+.2f} pip, coût {c:.2f}")
juge("Risque + pétrole du bot (variation 1 semaine)",sp(bot),seance)
juge("  idem, écarts les plus forts seulement",sp(bot),seance,1.5)
juge("Risque du jour (VIX, variation 1 jour)",sp(vif),seance)
juge("  idem, écarts les plus forts seulement",sp(vif),seance,1.5)
juge("Sens de la veille",veille,seance); juge("  veille très directionnelle (> 0,7 ATR)",veille,seance,.7)
juge("Sens des 5 derniers jours",sem,seance)
juge("Sens de la nuit (minuit -> 9 h)",nuit,seance); juge("  nuit forte (> 0,3 ATR)",nuit,seance,.3)
juge("Première heure (9 h-10 h) -> 10 h-18 h",premiere,apres); juge("  première heure forte (> 0,3 ATR)",premiere,apres,.3)
# seul effet horaire documenté : la devise locale baisse pendant ses heures (EUR/USD, 9 h-15 h Paris)
for a,z,n in((40,60,"EUR/USD vendu 9 h-14 h"),(68,88,"EUR/USD acheté 16 h-21 h")):
    m=(g("EURUSD","c",z-1)-g("EURUSD","o",a))/.0001*(-1 if a==40 else 1); print(n,"moyenne",round(m.mean(),2),"pip ±",round(1.96*m.std()/len(m)**.5,2))


# ================ 3. Le même biais tenu cinq jours, et l'entrée fine
H=5  # jours tenus
def prep(s):
    A=charge(s); n=len(A["j"]); A["fo"],A["fh"],A["fl"],A["fc"]=(A[k].ravel() for k in "ohlc"); A["n"]=n; return A
def swing(A,s,dirs,stop,cible=None,limite=0,jusque=36):
    """entrée 9 h Paris au marché, ou ordre limité à limite×ATR valable la séance ; tenu 5 jours ; résultats en R et en ATR"""
    n=A["n"]-H; i0=np.arange(n)*96+40; atr=A["atr"][:n]; px=A["fo"][i0].copy(); ent=np.zeros(n,int); d=dirs[:n]; L=H*96-4
    off=np.arange(L); hi=A["fh"][i0[:,None]+off]; lo=A["fl"][i0[:,None]+off]; cl=A["fc"][i0+L-1]; rempli=np.isfinite(atr)
    if limite:
        px=px-d*limite*atr; t=np.where(d[:,None]>0,lo[:,:jusque]<=px[:,None],hi[:,:jusque]>=px[:,None]); ent=t.argmax(1); rempli&=t.any(1)
    S=stop*atr; st=(px-d*S)[:,None]; apres=off[None,:]>=ent[:,None]
    ts=(np.where(d[:,None]>0,lo<=st,hi>=st))&apres; ks=np.where(ts.any(1),ts.argmax(1),10**6); kt=np.full(n,10**6)
    if cible:
        tg=(px+d*cible*S)[:,None]; tt=np.where(d[:,None]>0,hi>=tg,lo<=tg)&(off[None,:]>ent[:,None]); kt=np.where(tt.any(1),tt.argmax(1),10**6)
    r=np.where((ks<=kt)&(ks<10**6),-1.0,np.where(kt<10**6,cible or 0,d*(cl-px)/S))-COUT[s]*A["pip"]/S
    return np.where(rempli,r,np.nan)
V={"Swing 5 j, au marché, stop 1 ATR":dict(stop=1),"Swing 5 j, au marché, stop 1,5 ATR":dict(stop=1.5),
"Swing 5 j, repli de 0,25 ATR, stop au même prix (0,75)":dict(stop=.75,limite=.25),"Swing 5 j, repli de 0,25 ATR, stop 1 ATR":dict(stop=1,limite=.25),
"Swing 5 j, entrée précise, stop 0,15 ATR":dict(stop=.15),"Swing 5 j, entrée précise, stop 0,3 ATR":dict(stop=.3)}
B={s:prep(s) for s in PAIRES}
print("net en R PAR SIGNAL (ordre non exécuté = 0) selon la fiabilité à 5 jours : 50, 52, 55, 60 | seuil | exécutés | réussite à 55 %")
for n,k in V.items():
    G,F=[],[]
    for s,A in B.items():
        m=A["n"]-H; i0=np.arange(m)*96+40; v=np.sign(A["fc"][i0+H*96-5]-A["fo"][i0]); v[v==0]=1; v=np.r_[v,np.ones(H)]
        G.append(swing(A,s,v,**k)); F.append(swing(A,s,-v,**k))
    G,F=np.concatenate(G),np.concatenate(F); a,b=np.nan_to_num(G).mean(),np.nan_to_num(F).mean(); e=lambda p:p*a+(1-p)*b; q=np.linspace(.4,.9,5001)
    w=(.55*np.nansum(G>0)+.45*np.nansum(F>0))/(.55*np.isfinite(G).sum()+.45*np.isfinite(F).sum())
    print(f"{n:56s}"+"  ".join(f"{e(p):+.3f}" for p in(.5,.52,.55,.6))+f" | {100*q[np.argmax(e(q)>0)]:.1f} % | juste {100*np.isfinite(G).mean():.0f} %, faux {100*np.isfinite(F).mean():.0f} % | {100*w:.0f} %")
