import math
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from src.policy import recommendation
from src.ui_common import RES,show,chart,download,audit


def forecasts(ctx):
    ctx.require_manager()
    st.info('100 SKU được chọn từ Train • dự báo gộp toàn hệ thống • lượng bán quan sát làm đại diện nhu cầu. Dự báo lịch sử bắt đầu 25/04/2026.')
    frame=ctx.history('SELECT * FROM forecast')
    c1,c2,c3=st.columns(3)
    pid=c1.selectbox('SKU thực nghiệm',sorted(frame.product_id.unique()),key='forecast_product')
    methods=frame.model.unique().tolist()
    model=c2.selectbox('Phương pháp',methods,index=methods.index(audit()['best_validation_7d']),key='forecast_model')
    horizon=c3.selectbox('Khoảng dự báo (ngày)',[7,14,30],key='forecast_horizon')
    pred=frame[frame.product_id.eq(pid)&frame.model.eq(model)].sort_values('date').head(horizon)
    st.metric('Tổng lượng bán dự báo lịch sử',f'{pred.forecast.sum():.1f}',border=True)
    history=ctx.history('SELECT substr(date,1,10) date,SUM(gross_sales) actual FROM sales WHERE product_id=? GROUP BY substr(date,1,10) ORDER BY date',(pid,))
    history=history.set_index('date').reindex(pd.date_range('2025-06-01','2026-04-24').strftime('%Y-%m-%d'),fill_value=0).rename_axis('date').reset_index().tail(60)
    plot=pd.concat([history,pred[['date','forecast']]],ignore_index=True)
    chart(px.line(plot,x='date',y=['actual','forecast'],labels={'date':'Ngày','value':'Lượng bán','variable':'Chuỗi'}),'Lượng bán quan sát và dự báo lịch sử theo SKU toàn hệ thống')
    download(pred,'du_bao_lich_su')
    st.subheader('So sánh mô hình và cách dự báo')
    version=st.selectbox('Bộ kết quả',['Kết quả gốc','Nâng cấp sau khi đã xem Test'],key='forecast_version')
    new=version!='Kết quả gốc'
    path=RES/'graduation_v1/metrics.csv'
    if new and not path.exists(): st.info('Chưa chạy src.experiments.');return
    met=pd.read_csv(path) if new else ctx.history('SELECT * FROM metrics')
    split=st.radio('Tập đánh giá',['validation','test'],horizontal=True,key='forecast_split')
    met=met[met.horizon.eq(horizon)&met.split.eq(split)].copy()
    show(met,'MAE, RMSE, WAPE và Bias theo phương pháp và horizon')
    if new:
        st.warning('Thực nghiệm thăm dò sau khi đã quan sát Test cũ. Chỉ dùng Validation chọn phương án; Test này không còn là holdout hoàn toàn mới.')
        met['method']=met.model+' / '+met.strategy
        chart(px.bar(met,x='method',y='WAPE',labels={'method':'Phương pháp','WAPE':'WAPE (%)'}),'So sánh WAPE các mô hình dự báo trực tiếp và đệ quy')
    else:
        bt=ctx.history("SELECT * FROM backtest WHERE product_id=? AND horizon=? AND split=? AND model=? ORDER BY origin",(pid,horizon,split,model))
        chart(px.line(bt,x='origin',y=['actual','forecast'],markers=True),'Tổng lượng bán thực tế và dự báo tại các mốc đánh giá lịch sử')
    st.caption('Bias = trung bình (dự báo − thực tế), dương là dự báo cao. Moving Average vẫn được chọn bằng WAPE Validation; không giả định ML luôn tốt hơn.')


def alerts(ctx):
    st.caption('Quy tắc tồn kho trên dự báo lịch sử, giả định không có hàng đang đặt ban đầu hoặc nhu cầu tồn đọng.')
    suppliers=ctx.query('SELECT name,lead_days FROM suppliers WHERE active=1 ORDER BY name')
    supplier=st.selectbox('Nhà cung cấp (Lead Time giả định)',suppliers.name.tolist(),key='alert_supplier')
    suggested=int(suppliers.set_index('name').loc[supplier,'lead_days'])
    # Historical forecast offers only 30 days; do not silently extrapolate supplier lead times.
    st.caption(f'Lead Time quản lý cho nhà cung cấp này: {suggested} ngày (giả định).')
    if suggested>23:
        st.warning('Lead Time vượt phạm vi bảo vệ của dự báo 30 ngày. Cần dự báo dài hơn để đưa ra đề xuất.');return
    lead=st.slider('Lead Time kịch bản (ngày)',1,23,min(suggested,23),key='alert_lead')
    review=st.slider('Chu kỳ kiểm tra (ngày)',1,30-lead,min(7,30-lead),key='alert_review')
    buffer=st.slider('Tồn an toàn (% nhu cầu bảo vệ)',0,100,25,key='alert_buffer')
    pids=ctx.query('SELECT product_id FROM products WHERE supplier=?',(supplier,)).product_id
    stock=ctx.query('SELECT * FROM operational_stock'+ctx.scope,ctx.args)
    rows=[]
    if ctx.store is None:
        frame=ctx.history('SELECT * FROM forecast WHERE model=? ORDER BY date',(audit()['best_validation_7d'],))
        snap=ctx.history("SELECT product_id,store_id FROM inventory WHERE start<='2026-04-24 23:59:59' AND end>='2026-04-24'")
        active=ctx.history("SELECT DISTINCT product_id,store_id FROM sales WHERE date>='2026-03-28' AND gross_sales>0")
        known=set(map(tuple,snap.to_numpy()));active['known']=[tuple(a) in known for a in active.to_numpy()]
        coverage=active.groupby('product_id').known.mean();quantities=stock.groupby('product_id').qty.sum()
        for pid,g in frame[frame.product_id.isin(pids)].groupby('product_id'):
            cov=coverage.get(pid,0);q=quantities.get(pid,np.nan)
            if pd.isna(q) or cov<.8:
                rows.append(dict(product_id=pid,stock=q,coverage=cov,risk='Thiếu dữ liệu',order=None));continue
            daily=g.forecast.to_numpy();safety=math.ceil(daily[:lead+review].sum()*buffer/100)
            rows.append(dict(product_id=pid,stock=q,coverage=cov,safety=safety,**recommendation(q,daily,lead,review,safety)))
        st.info('Toàn hệ thống: mô hình mặc định chọn bằng Validation, chỉ 100 SKU; cần ≥80% độ bao phủ các cửa hàng có bán gần đây.')
    else:
        recent=ctx.history("SELECT product_id,SUM(gross_sales)/28 daily FROM sales WHERE date>='2026-03-28' AND store_id=? GROUP BY product_id",(ctx.store,)).set_index('product_id').daily
        for r in stock[stock.product_id.isin(pids)].itertuples(index=False):
            if r.product_id not in recent.index:continue
            daily=np.repeat(recent[r.product_id],30);safety=math.ceil(daily[:lead+review].sum()*buffer/100)
            rows.append(dict(product_id=r.product_id,stock=r.qty,safety=safety,**recommendation(r.qty,daily,lead,review,safety)))
        st.info('Cấp cửa hàng: Moving Average 28 ngày tại cửa hàng; không phải ML toàn hệ thống phân bổ xuống kho.')
    st.warning('Mốc dự báo 25/04/2026, không phải ngày hiện tại. Tồn demo có thể đã thay đổi; đây là tình huống minh họa.')
    frame=pd.DataFrame(rows)
    if frame.empty: st.info('Không có SKU đủ dữ liệu cho nhà cung cấp và phạm vi này.');return
    show(frame,'Cảnh báo rủi ro, điểm đặt hàng, mức tồn mục tiêu và số lượng đề xuất');download(frame,'de_xuat_nhap')


def experiments(ctx):
    ctx.require_manager()
    version=st.selectbox('Nguồn dự báo mô phỏng',['Dự báo recursive gốc','Dự báo nâng cấp direct / recursive'],key='experiment_version')
    folder=RES/('inventory_v1' if version=='Dự báo recursive gốc' else 'inventory_graduation_v1')
    config=folder/'config.json'
    if not config.exists(): st.info('Chạy src.inventory_experiments để tạo kết quả.');return
    import json
    settings=json.loads(config.read_text())
    st.info(f"{settings['eligible_skus']}/100 SKU đủ điều kiện; mô phỏng kho gộp, lượng bán quan sát, Lead Time 1 tuần. Các mức tồn đầu là giả định.")
    fraction=st.selectbox('Tồn đầu so với mức ghi nhận',[.5,.75,1.],format_func=lambda x:f'{x:.0%}',key='experiment_fraction')
    all_results=pd.read_csv(folder/'summary.csv')
    result=all_results[all_results.initial_fraction.eq(fraction)]
    show(result,'Chi phí, fill rate và tồn cuối tuần bình quân trong kịch bản giả định')
    chart(px.bar(result,x='model',y='total_cost',color='policy',facet_col='strategy',barmode='group',labels={'total_cost':'Tổng chi phí giả định','model':'Mô hình'}),'Tổng chi phí Order-up-to và Min-Max theo mô hình và cách dự báo')
    chart(px.bar(result,x='model',y='fill_rate',color='policy',facet_col='strategy',barmode='group',labels={'fill_rate':'Fill rate (%)','model':'Mô hình'}),'Tỷ lệ đáp ứng lượng bán theo chính sách và cách dự báo')
    download(all_results,'ket_qua_mo_phong')
    show(pd.read_csv(folder/'eligibility.csv'),'Phạm vi SKU đủ điều kiện và lý do loại')
    st.caption('Min-Max dùng trung bình 4 tuần trước Test, không phụ thuộc mô hình nên các dòng mô hình có cùng kết quả. Nhận hàng đầu tuần → đặt hàng → bán → tính giữ kho cuối tuần. Không suy ra ngày thiếu hàng chính xác từ mô phỏng tuần.')
    st.caption('Chi phí không bao gồm mua hàng hay định giá hàng đang đặt cuối kỳ. Tồn bình quân là trung bình tồn cuối tuần trên các SKU; chỉ có ý nghĩa dưới giả định mô phỏng.')
