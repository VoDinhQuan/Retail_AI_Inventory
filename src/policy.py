import math
import numpy as np

def recommendation(stock, daily, lead=7, review=7, safety=0, incoming=0):
    daily=np.maximum(0,np.asarray(daily,dtype=float)); assert len(daily)>=lead+review
    rop=math.ceil(daily[:lead].sum()+safety); target=math.ceil(daily[:lead+review].sum()+safety)
    days=np.flatnonzero(np.cumsum(daily)>stock); day=int(days[0]+1) if len(days) else None
    risk='Cao' if day is not None and day<=lead else 'Trung bình' if day is not None and day<=lead+review else 'Thấp'
    when=np.flatnonzero(stock+incoming-np.r_[0,np.cumsum(daily)]<=rop)
    return dict(rop=rop,target=target,order=max(0,math.ceil(target-stock-incoming)),risk=risk,excess_units=max(0,math.floor(stock+incoming-target)),stockout_day=day,order_in_days=int(when[0]) if len(when) else None)

def simulate(actual, forecast, stock, unit_cost, safety, lead=1, holding_rate=.2, shortage_rate=.5, order_cost=5):
    assert lead>=1; pipeline={}; stock=float(stock); rows=[]
    for t,(d,p) in enumerate(zip(actual,forecast)):
        stock+=pipeline.pop(t,0); position=stock+sum(pipeline.values()); q=max(0,math.ceil(p*(lead+1)+safety-position));pipeline[t+lead]=pipeline.get(t+lead,0)+q
        filled=min(stock,d);stock-=filled;missing=d-filled;h=stock*unit_cost*holding_rate/52;sh=missing*unit_cost*shortage_rate;o=order_cost*(q>0)
        rows.append(dict(week=t+1,demand=d,filled=filled,shortage_units=missing,order=q,ending_stock=stock,incoming=sum(pipeline.values()),holding=h,shortage=sh,ordering=o,cost=h+sh+o))
    return rows
