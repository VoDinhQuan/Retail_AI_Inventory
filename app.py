"""Retail inventory demo. Run: streamlit run app.py"""
from pathlib import Path
import sqlite3,json,math
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
from src.operations import auth,actor,create,approve,hash_password
from src.policy import recommendation
from src.replenishment import setup, reject, sync
from src.supply_view import render
ROOT=Path(__file__).resolve().parent; DB=ROOT/'data/retail.db'; RES=ROOT/'results'
st.set_page_config(page_title='Retail AI Inventory',layout='wide')
if not DB.exists(): st.error('Chạy python -m src.pipeline trước.');st.stop()
con=sqlite3.connect(DB,timeout=15)
setup(con)
def query(sql,params=()): return pd.read_sql_query(sql,con,params=params)
def show(df): st.dataframe(df,use_container_width=True,hide_index=True)
def download(df,name): st.download_button('Tải CSV',df.to_csv(index=False).encode('utf-8-sig'),name+'.csv','text/csv')
def action(fn):
    try: fn();st.success('Đã lưu.');st.rerun()
    except Exception as e:st.error(str(e))
if 'user' not in st.session_state:
    st.title('Retail AI Inventory');st.caption('Hệ thống quản lý kho và dự báo nhu cầu | Đồ án tốt nghiệp')
    with st.form('login'):
        u=st.text_input('Tên đăng nhập');p=st.text_input('Mật khẩu',type='password');go=st.form_submit_button('Đăng nhập')
    if go:
        a=auth(con,u,p)
        if a:st.session_state.user=a['username'];st.rerun()
        else:st.error('Thông tin đăng nhập không hợp lệ')
    st.stop()
user=st.session_state.user
try:role,assigned=actor(con,user)
except ValueError:del st.session_state.user;st.rerun()
manager=role=='manager'; stores=query('SELECT store_id FROM stores ORDER BY store_id').store_id.tolist(); products=query('SELECT * FROM products ORDER BY product_id'); ids=products[products.active.eq(1)].product_id.tolist();audit=json.loads((RES/'audit.json').read_text())
st.sidebar.title('Retail AI Inventory');st.sidebar.caption(f'{user} · {"Quản lý" if manager else "Nhân viên"}');store=st.sidebar.selectbox('Phạm vi',['Toàn hệ thống']+stores) if manager else assigned
scope='' if store=='Toàn hệ thống' else ' WHERE store_id=?'; args=() if not scope else (store,)
if st.sidebar.button('Đăng xuất'):del st.session_state.user;st.rerun()
pages=['Tổng quan','Sản phẩm & tồn kho','Nhập – xuất – kiểm kê','Cảnh báo & nhập hàng','Bổ sung tự động','Báo cáo']
if manager:pages+=['Dự báo AI/ML','Thực nghiệm tồn kho','Quản trị']
page=st.sidebar.radio('Chức năng',pages)
st.title(page);st.caption('Dữ liệu lịch sử đến 24/04/2026. Kho vận hành là bản demo khởi tạo tại ngày này, không phải tồn kho trực tiếp của doanh nghiệp.')
if page=='Bổ sung tự động':
    render(con,user,manager,store,stores,action)
elif page=='Tổng quan':
    draft_count=con.execute("SELECT COUNT(*) FROM supply_orders"+scope+(" AND " if scope else " WHERE ")+"status='draft'",args).fetchone()[0]
    if draft_count: st.warning(f'{draft_count} đề nghị chờ đặt trong mục Bổ sung tự động.')
    a=query('SELECT SUM(revenue) revenue,SUM(gross_sales) sales,SUM(returns) returns,SUM(revenue-cogs) profit FROM sales'+scope,args).iloc[0];b=query('SELECT SUM(qty) qty,COUNT(DISTINCT product_id) sku,SUM(CASE WHEN qty=0 THEN 1 ELSE 0 END) zero_count FROM operational_stock'+scope,args).iloc[0];c=st.columns(4);c[0].metric('Doanh thu ròng',f'{a.revenue:,.0f}');c[1].metric('Lượng bán ra',f'{a.sales:,.0f}');c[2].metric('Tồn ghi nhận (demo)',f'{b.qty:,.0f}');c[3].metric('Cặp SKU – kho tồn 0',f'{b.zero_count:,.0f}');d=query("SELECT substr(date,1,7) month,SUM(revenue) revenue,SUM(gross_sales) units FROM sales"+scope+' GROUP BY month ORDER BY month',args);st.plotly_chart(px.line(d,x='month',y='revenue',markers=True),use_container_width=True);show(d);st.caption('Đơn vị tiền tệ nguồn chưa xác định; tồn 0 khác với thiếu thông tin.')
elif page=='Sản phẩm & tồn kho':
    term=st.text_input('Tìm mã hoặc tên sản phẩm');p=products[products.product_id.str.contains(term,case=False,regex=False)|products.description.fillna('').str.contains(term,case=False,regex=False)]; stock=query('SELECT * FROM operational_stock'+scope,args);show(stock.merge(p,on='product_id')[['store_id','product_id','division','category','qty','active']]);download(stock,'ton_kho');
    if manager:
        with st.expander('Danh mục sản phẩm, kể cả SKU chưa có tồn ghi nhận'):show(p)
    if manager:
        st.subheader('Phân tích hàng hóa (toàn hệ thống, lịch sử)');a=query('SELECT * FROM analytics');st.plotly_chart(px.bar(a.groupby('abc',as_index=False).revenue.sum(),x='abc',y='revenue'),use_container_width=True);f=st.selectbox('Nhóm phân tích',['Tất cả','Tồn chậm','Biến động bất thường']);a=a if f=='Tất cả' else a[a.slow_moving.eq(1)] if f=='Tồn chậm' else a[a.unusual.eq(1)];a=a.merge(pd.read_csv(RES/'turnover.csv')[['product_id','turnover_28d_proxy','observed_pair_days']],on='product_id',how='left') if (RES/'turnover.csv').exists() else a;show(a);st.caption('Turnover proxy = giá vốn 28 ngày / tồn giá vốn bình quân ghi nhận (có thể thiếu ngày/kho). Tồn chậm = còn tồn ghi nhận và ≥30 ngày không bán. Không phải tuổi hàng. Tỷ lệ bán/tồn 28 ngày dùng tồn cuối kỳ, chỉ là chỉ báo luân chuyển gần đúng.')
elif page=='Nhập – xuất – kiểm kê':
    with st.form('move'):
        source=st.selectbox('Kho',stores if manager else [assigned]);kind=st.selectbox('Loại phiếu',['IN','OUT','COUNT']+(['TRANSFER'] if manager else []));pid=st.selectbox('SKU',ids);qty=st.number_input('Số lượng (COUNT = số kiểm kê thực tế)',min_value=0,step=1);dest=st.selectbox('Kho nhận (chỉ TRANSFER)',stores);note=st.text_input('Ghi chú');go=st.form_submit_button('Tạo phiếu chờ duyệt')
    if go:action(lambda:create(con,user,kind,pid,source,qty,dest if kind=='TRANSFER' else None,note))
    moves=query('SELECT * FROM movements'+(' WHERE store_id=? OR destination=?' if scope else '')+' ORDER BY id DESC',args*2);show(moves)
    if manager:
        pending=moves[moves.status.eq('pending')];st.subheader('Duyệt phiếu');
        if not pending.empty:
            mid=st.selectbox('Mã phiếu',pending.id.tolist())
            if st.button('Duyệt và cập nhật tồn'):action(lambda:approve(con,user,int(mid)))
            if st.button('Từ chối phiếu'):
                action(lambda:reject(con,user,int(mid)))
                st.rerun()
    download(moves,'phieu_kho')
elif page=='Dự báo AI/ML':
    st.info('Dự báo cấp SKU toàn hệ thống, không phải từng cửa hàng. 100 SKU được chọn từ Train. Mốc dự báo lịch sử: 25/04/2026.');f=query('SELECT * FROM forecast');pid=st.selectbox('SKU thực nghiệm',sorted(f.product_id.unique()));model=st.selectbox('Phương pháp',f.model.unique(),index=list(f.model.unique()).index(audit['best_validation_7d']));h=st.radio('Khoảng dự báo',[7,14,30],horizontal=True);pred=f[(f.product_id==pid)&(f.model==model)].sort_values('date').head(h);st.metric('Tổng lượng bán dự báo',f'{pred.forecast.sum():.1f}');history=query('SELECT substr(date,1,10) date,SUM(gross_sales) actual FROM sales WHERE product_id=? GROUP BY substr(date,1,10) ORDER BY date',(pid,));history=history.set_index('date').reindex(pd.date_range('2025-06-01','2026-04-24').strftime('%Y-%m-%d'),fill_value=0).rename_axis('date').reset_index().tail(60);plot=pd.concat([history,pred[['date','forecast']]],ignore_index=True);st.plotly_chart(px.line(plot,x='date',y=['actual','forecast']),use_container_width=True);st.subheader('So sánh trên tập kiểm thử');met=query('SELECT * FROM metrics WHERE horizon=? AND split=\'test\'',(h,));show(met);bt=query('SELECT * FROM backtest WHERE product_id=? AND horizon=? AND split=\'test\' AND model=? ORDER BY origin',(pid,h,model));st.plotly_chart(px.line(bt,x='origin',y=['actual','forecast'],markers=True),use_container_width=True);download(pred,'du_bao')
elif page=='Cảnh báo & nhập hàng':
    st.caption('Rủi ro được tính bằng quy tắc dựa trên dự báo, không phải mô hình phân loại riêng. Lượng đặt mới đã trừ đơn đang về. Rủi ro thiếu hàng giả định đơn chưa đến.'); lead=st.slider('Lead Time giả định (ngày)',1,14,7);review=st.slider('Chu kỳ kiểm tra (ngày)',1,14,7);buffer=st.slider('Tồn an toàn (% nhu cầu bảo vệ)',0,100,25);stock=query('SELECT * FROM operational_stock'+scope,args);recent=query("SELECT product_id,SUM(gross_sales) units FROM sales WHERE date>='2026-03-28'"+(' AND store_id=?' if scope else '')+' GROUP BY product_id',args);last=recent.set_index('product_id').units;rows=[]
    incoming=dict(con.execute("SELECT product_id,SUM(qty-received) FROM supply_orders WHERE status='ordered'"+(" AND store_id=?" if scope else "")+" GROUP BY product_id",args))
    if not scope:
        f=query('SELECT * FROM forecast WHERE model=? ORDER BY date',(audit['best_validation_7d'],));snapshot=query("SELECT product_id,store_id FROM inventory WHERE start<='2026-04-24 23:59:59' AND end>='2026-04-24'");active=query("SELECT DISTINCT product_id,store_id FROM sales WHERE date>='2026-03-28' AND gross_sales>0");known=set(map(tuple,snapshot.to_numpy()));active['known']=[tuple(a) in known for a in active.to_numpy()];coverage=active.groupby('product_id').known.mean();stockmap=stock.groupby('product_id').qty.sum();
        for pid,g in f.groupby('product_id'):
            cov=coverage.get(pid,0);daily=g.forecast.to_numpy();q=stockmap.get(pid,np.nan)
            if pd.isna(q) or cov<.8:rows.append(dict(product_id=pid,stock=q,coverage=cov,risk='Thiếu dữ liệu',order=None));continue
            safety=math.ceil(daily[:lead+review].sum()*buffer/100);rows.append(dict(product_id=pid,stock=q,coverage=cov,safety=safety,incoming=incoming.get(pid,0),**recommendation(q,daily,lead,review,safety,incoming.get(pid,0))))
        st.info('Dùng dự báo toàn hệ thống, chỉ cho SKU đạt độ bao phủ ≥80% cửa hàng có bán gần đây. Không dùng như đề xuất riêng cho một cửa hàng.')
    else:
        for r in stock.itertuples(index=False):
            if r.product_id not in last.index:continue
            daily=np.repeat(last[r.product_id]/28,30);safety=math.ceil(daily[:lead+review].sum()*buffer/100);rows.append(dict(product_id=r.product_id,stock=r.qty,safety=safety,incoming=incoming.get(r.product_id,0),**recommendation(r.qty,daily,lead,review,safety,incoming.get(r.product_id,0))))
        st.info('Kho riêng: quy tắc Moving Average 28 ngày trên lượng bán tại kho; không phải dự báo ML cấp cửa hàng. SKU không có lịch sử bán gần đây chưa được đánh giá.')
    out=pd.DataFrame(rows);st.warning('Dự báo lịch sử cố định tại 25/04/2026. Nếu có phiếu vận hành mới, đây chỉ là tình huống mô phỏng, không phải khuyến nghị theo ngày thực tế.');show(out);download(out,'de_xuat')
elif page=='Thực nghiệm tồn kho':
    st.info('27 SKU đủ điều kiện; nhu cầu quan sát làm đại diện; kho gộp; Lead Time 1 tuần, phí giữ kho 20% giá vốn/năm, thiếu hàng 50% giá vốn, phí đặt 5/lần.');s=pd.read_csv(RES/'simulation_summary.csv');show(s);st.plotly_chart(px.bar(s,x='model',y='cost'),use_container_width=True);st.plotly_chart(px.bar(s,x='model',y='fill_rate'),use_container_width=True);sim=query('SELECT * FROM simulation');st.plotly_chart(px.line(sim.groupby(['model','week'],as_index=False).cost.sum(),x='week',y='cost',color='model'),use_container_width=True);download(sim,'mo_phong');st.subheader('Kiểm tra độ nhạy');show(pd.read_csv(RES/'sensitivity.csv')) if (RES/'sensitivity.csv').exists() else st.caption('Chạy python -m src.extra_analysis để bổ sung.')
elif page=='Báo cáo':
    report=query("SELECT substr(date,1,7) month,SUM(revenue) revenue,SUM(gross_sales) gross_sales,SUM(returns) returns,SUM(net_sales) net_sales FROM sales"+scope+' GROUP BY month ORDER BY month',args);show(report);download(report,'bao_cao_ban_hang');st.subheader('Nhập – xuất – kiểm kê demo');m=query('SELECT * FROM movements'+(' WHERE store_id=? OR destination=?' if scope else ''),args*2);show(m);download(m,'bao_cao_kho');st.caption('Không có lịch sử phiếu nhập/xuất gốc trong dataset; báo cáo nghiệp vụ chỉ tính phiếu demo.')
elif page=='Quản trị' and manager:
    tab,users=st.tabs(['Sản phẩm / danh mục','Nhân viên']);
    with tab:
        mode=st.radio('Thao tác',['Thêm','Sửa / ngừng kinh doanh'],horizontal=True);existing=st.selectbox('SKU hiện có',products.product_id.tolist()) if mode!='Thêm' else None;old=products.set_index('product_id').loc[existing] if existing else {}; 
        with st.form('product'):
            pid=st.text_input('Mã SKU',existing or '',disabled=bool(existing));desc=st.text_input('Mô tả',old.get('description',''));division=st.text_input('Ngành hàng',old.get('division',''));cat=st.text_input('Danh mục',old.get('category',''));brand=st.text_input('Thương hiệu',old.get('brand','Unknown'));unit=st.text_input('ĐVT',old.get('unit','unit'));supplier=st.text_input('Nhà cung cấp',old.get('supplier',''));active=st.checkbox('Đang kinh doanh',value=bool(old.get('active',1)));go=st.form_submit_button('Lưu')
        if go:
            def save():
                if not pid.strip() or not desc.strip():raise ValueError('Thiếu mã hoặc mô tả')
                with con:
                    if existing:con.execute('UPDATE products SET description=?,division=?,category=?,brand=?,unit=?,supplier=?,active=? WHERE product_id=?',(desc,division,cat,brand,unit,supplier,int(active),existing))
                    else:con.execute('INSERT INTO products(product_id,description,division,category,brand,unit,supplier,active) VALUES(?,?,?,?,?,?,?,?)',(pid.strip(),desc,division,cat,brand,unit,supplier,int(active)))
                    if existing:
                        for (warehouse,) in con.execute('SELECT store_id FROM reorder_rules WHERE product_id=?',(existing,)).fetchall():
                            sync(con,warehouse,existing)
            action(save)
        st.caption('Xóa mềm để giữ lịch sử. Danh mục/brand/đơn vị là trường dữ liệu đơn giản, không có danh mục chuẩn hóa riêng.')
    with users:
        show(query('SELECT username,role,store_id,active FROM users'))
        with st.form('user_new'):
            name=st.text_input('Tài khoản');pw=st.text_input('Mật khẩu mới',type='password');r=st.selectbox('Vai trò',['staff','manager']);s=st.selectbox('Kho được phân công',stores);go=st.form_submit_button('Tạo tài khoản')
        if go:
            def save_user():
                if not name.strip() or len(pw)<8:raise ValueError('Tên tài khoản và mật khẩu ≥8 ký tự')
                with con:con.execute('INSERT INTO users(username,password_hash,role,store_id) VALUES(?,?,?,?)',(name.strip(),hash_password(pw),r,s if r=='staff' else None))
            action(save_user)
        choices=query('SELECT username FROM users WHERE username<>?',(user,)).username.tolist()
        if choices:
            target=st.selectbox('Tài khoản cần cập nhật',choices);r2=st.selectbox('Vai trò mới',['staff','manager']);s2=st.selectbox('Kho mới',stores);enabled=st.checkbox('Hoạt động',True)
            if st.button('Cập nhật quyền'):
                with con:con.execute('UPDATE users SET role=?,store_id=?,active=? WHERE username=?',(r2,s2 if r2=='staff' else None,int(enabled),target))
                st.rerun()
con.close()
