"""Scoring and metrics shared by offline training and online inference."""
from time import perf_counter
import numpy as np
import pandas as pd
from sklearn.metrics import (precision_score,recall_score,f1_score,average_precision_score,
                             roc_auc_score,confusion_matrix,precision_recall_curve,roc_curve,brier_score_loss)
from .features import ALL,BASE,SIGNALS,indicator_frame

def probability(model,x):
    return np.asarray(model.predict_proba(x))[:,1]

def logit(p):
    p=np.clip(np.asarray(p),1e-6,1-1e-6)
    return np.log(p/(1-p)).reshape(-1,1)

def calibrate(calibrator,p):
    return calibrator.predict_proba(logit(p))[:,1]

def anomaly_score(model,reference,x):
    raw=-model.score_samples(x[ALL])
    return np.searchsorted(reference,raw,side="right")/len(reference)

def signals(bundle,x):
    frame=indicator_frame(x,bundle["settings"])
    raw=probability(bundle["base_model"],x[BASE])
    frame["model_probability"]=calibrate(bundle["calibrator"],raw)
    frame["anomaly"]=anomaly_score(bundle["anomaly"],bundle["anomaly_reference"],x)
    return frame[SIGNALS]

def costs(y,p,amount,t,settings):
    pred=np.asarray(p)>=t
    y=np.asarray(y,dtype=bool)
    # Every alert consumes investigation resources, whether true or false.
    missed=float(np.asarray(amount)[y&~pred].sum()*settings.missed_fraction)
    investigation=float(pred.sum()*settings.investigation_cost)
    return missed+investigation

def threshold_curve(y,p,amount,settings,thresholds=None):
    if thresholds is None: thresholds=np.linspace(0,1,101)
    return [{"threshold":float(t),"cost":costs(y,p,amount,t,settings),
             "alerts":int((np.asarray(p)>=t).sum()),"missed_amount":float(np.asarray(amount)[(np.asarray(y)==1)&(np.asarray(p)<t)].sum()),"recall":float(recall_score(y,np.asarray(p)>=t,zero_division=0)),
             "precision":float(precision_score(y,np.asarray(p)>=t,zero_division=0))} for t in thresholds]

def choose_threshold(y,p,amount,settings):
    return min(threshold_curve(y,p,amount,settings),key=lambda r:(r["cost"],-r["threshold"]))["threshold"]

def _curve(a,b,n=160):
    idx=np.unique(np.linspace(0,len(a)-1,min(n,len(a)),dtype=int))
    return [[float(a[i]),float(b[i])] for i in idx]

def evaluate(y,p,amount,threshold,settings,probabilistic=True):
    pred=np.asarray(p)>=threshold
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    prec,rec,_=precision_recall_curve(y,p)
    fpr,tpr,_=roc_curve(y,p)
    return {
        "threshold":float(threshold),"precision":float(precision_score(y,pred,zero_division=0)),
        "recall":float(recall_score(y,pred,zero_division=0)),"f1":float(f1_score(y,pred,zero_division=0)),
        "pr_auc":float(average_precision_score(y,p)),"roc_auc":float(roc_auc_score(y,p)),
        "false_positive_rate":float(fp/max(1,fp+tn)),"false_negative_rate":float(fn/max(1,fn+tp)),
        "confusion_matrix":[[int(tn),int(fp)],[int(fn),int(tp)]],
        "cost":costs(y,p,amount,threshold,settings),"brier":float(brier_score_loss(y,p)) if probabilistic else None,
        "pr_curve":_curve(rec,prec),"roc_curve":_curve(fpr,tpr),
    }
