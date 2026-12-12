"""Reproduce store clustering from Rossmann train.csv and store.csv.
Run: python run_kmeans.py --train path/to/train.csv --store path/to/store.csv --output output
"""
import argparse
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score, adjusted_rand_score
from threadpoolctl import threadpool_limits

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train',default='train.csv')
    p.add_argument('--store',default='store.csv')
    p.add_argument('--output',default='.')
    a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    t=pd.read_csv(a.train,usecols=['Store','Date','Sales','Customers','Open','Promo'])
    s=pd.read_csv(a.store,usecols=['Store','StoreType','Assortment','CompetitionDistance'])
    assert not t.duplicated(['Store','Date']).any() and s.Store.is_unique
    assert set(t.Store)==set(s.Store)
    assert not ((t.Open.eq(0)) & ((t.Sales!=0)|(t.Customers!=0))).any()
    o=t.loc[t.Open.eq(1)].copy()
    g=o.groupby('Store').agg(TotalSales=('Sales','sum'),TotalCustomers=('Customers','sum'),OpenDays=('Open','size')).reset_index()
    promo=o.groupby(['Store','Promo']).Sales.agg(['count','mean']).unstack()
    assert (promo['count'].min(axis=1)>=30).all()
    g=g.merge(s,on='Store',validate='one_to_one')
    g['CustomersPerOpenDay']=g.TotalCustomers/g.OpenDays
    g['SalesPerCustomer']=g.TotalSales/g.TotalCustomers
    g['SalesPerOpenDay']=g.TotalSales/g.OpenDays
    g=g.join(promo['mean'].rename(columns={0:'NonPromoSalesPerDay',1:'PromoSalesPerDay'}),on='Store')
    g=g.join(promo['count'].rename(columns={0:'NonPromoDays',1:'PromoDays'}),on='Store')
    g['PromoSalesDifferencePct']=g.PromoSalesPerDay/g.NonPromoSalesPerDay-1
    g['CompetitionDistanceMissing']=g.CompetitionDistance.isna().astype(int)
    median=float(g.CompetitionDistance.median())
    g['CompetitionDistanceModel']=g.CompetitionDistance.fillna(median)
    # Four predictors; sales/day is held out of fit since it is traffic * spending.
    f=pd.DataFrame({'LogTraffic':np.log(g.CustomersPerOpenDay),
                    'LogSpending':np.log(g.SalesPerCustomer),
                    'LogPromoRatio':np.log1p(g.PromoSalesDifferencePct),
                    'LogCompetitionDistance':np.log(g.CompetitionDistanceModel)})
    assert np.isfinite(f.to_numpy()).all()
    scaler=StandardScaler()
    X=scaler.fit_transform(f)
    ev=[];models={}
    with threadpool_limits(limits=1):
        for k in range(2,11):
            model=KMeans(n_clusters=k,random_state=42,n_init=30).fit(X)
            models[k]=model
            other=[adjusted_rand_score(model.labels_,KMeans(n_clusters=k,random_state=seed,n_init=10).fit_predict(X)) for seed in range(10)]
            counts=np.bincount(model.labels_)
            ev.append({'K':k,'Inertia':model.inertia_,'SilhouetteScore':silhouette_score(X,model.labels_),
                       'MinClusterSize':int(counts.min()),'MaxClusterSize':int(counts.max()),'MeanSeedARI':float(np.mean(other))})
        e=pd.DataFrame(ev)
        k=int(e.loc[e.SilhouetteScore.idxmax(),'K'])
        labels=models[k].labels_
        # stable semantic IDs: increasing average log-traffic centroid
        order=np.argsort(models[k].cluster_centers_[:,0])
        mapping={int(old):new for new,old in enumerate(order,1)}
        g['ClusterID']=[mapping[int(v)] for v in labels]
        # Names/actions for the two observed clusters in this dataset, not hardcoded labels for arbitrary inputs.
        names={1:'C1 - Lower traffic / Higher spending',2:'C2 - Higher traffic / Lower spending'} if k==2 else {i:f'C{i}' for i in range(1,k+1)}
        g['ClusterName']=g.ClusterID.map(names)
        pca=PCA(n_components=2,svd_solver='full').fit(X)
        g[['PCA1','PCA2']]=pca.transform(X)
        # Sensitivity: drop only three stores lacking competitor distance and refit, compare labels on common stores.
        complete=g.CompetitionDistanceMissing.eq(0).to_numpy()
        altX=StandardScaler().fit_transform(f.loc[complete])
        alt=KMeans(n_clusters=k,random_state=42,n_init=30).fit_predict(altX)
        miss_ari=adjusted_rand_score(labels[complete],alt)
    g['AnalysisPeriodStart']=t.Date.min()
    g['AnalysisPeriodEnd']=t.Date.max()
    cols=['Store','ClusterID','ClusterName','StoreType','Assortment','OpenDays','TotalSales','TotalCustomers',
          'CustomersPerOpenDay','SalesPerCustomer','SalesPerOpenDay','PromoDays','NonPromoDays','PromoSalesPerDay',
          'NonPromoSalesPerDay','PromoSalesDifferencePct','CompetitionDistance','CompetitionDistanceMissing',
          'CompetitionDistanceModel','PCA1','PCA2','AnalysisPeriodStart','AnalysisPeriodEnd']
    g[cols].sort_values('Store').to_csv(out/'StoreCluster.csv',index=False,float_format='%.8f',encoding='utf-8-sig')
    e['SelectedK']=e.K.eq(k).astype(int)
    e.to_csv(out/'KMeansEvaluation.csv',index=False,float_format='%.8f',encoding='utf-8-sig')
    prof=g.groupby(['ClusterID','ClusterName'],as_index=False).agg(StoreCount=('Store','size'),
         MedianCustomersPerOpenDay=('CustomersPerOpenDay','median'),
         MedianSalesPerCustomer=('SalesPerCustomer','median'),
         MedianSalesPerOpenDay=('SalesPerOpenDay','median'),
         MedianPromoSalesDifferencePct=('PromoSalesDifferencePct','median'),
         MedianCompetitionDistance=('CompetitionDistance','median'),
         MissingCompetitionDistanceCount=('CompetitionDistanceMissing','sum'))
    prof['StoreShare']=prof.StoreCount/len(g)
    prof.to_csv(out/'ClusterProfile.csv',index=False,float_format='%.8f',encoding='utf-8-sig')
    meta={'InputRows':len(t),'OpenRows':len(o),'Stores':len(g),'DateStart':t.Date.min(),'DateEnd':t.Date.max(),
          'SelectedK':k,'SilhouetteScore':float(e.loc[e.K.eq(k),'SilhouetteScore'].iloc[0]),
          'MeanSeedARI':float(e.loc[e.K.eq(k),'MeanSeedARI'].iloc[0]),
          'PCAExplainedVariancePC1':float(pca.explained_variance_ratio_[0]),'PCAExplainedVariancePC2':float(pca.explained_variance_ratio_[1]),
          'PCAExplainedVarianceTotal':float(pca.explained_variance_ratio_.sum()),
          'MissingDistanceCount':int(g.CompetitionDistanceMissing.sum()),'DistanceImputationMedian':median,
          'CompleteCaseRefitARI':float(miss_ari),'RandomState':42,'NInit':30,
          'MinPromoAndNonPromoDays':int(promo['count'].min().min())}
    pd.DataFrame([meta]).to_csv(out/'KMeansSummary.csv',index=False,float_format='%.8f',encoding='utf-8-sig')
    (out/'KMeansSummary.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    print(prof.to_string(index=False));print(json.dumps(meta,indent=2))
    print(g.loc[g.Store.isin([6,543,562,794]),['Store','ClusterName','SalesPerOpenDay']].to_string(index=False))
if __name__=='__main__': main()
