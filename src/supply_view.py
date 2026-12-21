from datetime import date
import streamlit as st
import pandas as pd
from src.replenishment import configure, process


def render(db,user,manager,store,stores,action):
    scope = '' if store == 'Toàn hệ thống' else ' WHERE store_id=?'
    args = () if not scope else (store,)
    orders = pd.read_sql_query("SELECT * FROM supply_orders"+scope+" ORDER BY id DESC",db,params=args)
    rules = pd.read_sql_query("""SELECT store_id,product_id,qty,minimum,target,lead,enabled
        FROM reorder_rules JOIN operational_stock USING(store_id,product_id)"""+scope,db,params=args)
    drafts = orders[orders.status=='draft']
    transit = orders[orders.status=='ordered']
    late = transit[transit.eta.fillna('') < date.today().isoformat()]
    a,b,c = st.columns(3)
    a.metric('Chờ đặt',len(drafts))
    b.metric('Đang về',int((transit.qty-transit.received).sum()))
    c.metric('Đơn quá hạn',len(late))
    if len(late):
        st.warning('Quá hạn giao hàng: '+', '.join('#'+str(i) for i in late.id))
    st.caption('Khi tồn + hàng đang về + phiếu nhập và chuyển đến chờ duyệt ≤ ngưỡng, hệ thống tự lập đề nghị bổ sung đến mức mục tiêu. Chỉ xác nhận hàng đã nhận thực tế.')
    queue,settings,history = st.tabs(['Xử lý đơn','Quy tắc theo kho','Lịch sử'])
    def table(df):
        df = df.copy()
        df['remaining'] = (df.qty-df.received).where(df.status.isin(['draft','ordered']),0)
        df['status'] = df.status.map(dict(draft='Chờ đặt',ordered='Đang về',
            received='Đã nhận đủ',cancelled='Đã hủy phần còn lại',void='Hết nhu cầu'))
        st.dataframe(df.rename(columns=dict(id='Đơn',store_id='Kho',product_id='SKU',
            status='Trạng thái',qty='Số lượng',received='Đã nhận',remaining='Còn lại',
            supplier='Nhà cung cấp',eta='Dự kiến về',created_at='Tạo lúc (UTC)',
            ordered_by='Người đặt',closed_by='Người đóng')),hide_index=True)
    with settings:
        if manager:
            src = st.selectbox('Kho áp dụng',stores if not scope else [store])
            items = db.execute("""SELECT product_id, description, qty FROM operational_stock
                JOIN products USING(product_id) WHERE store_id=? AND active=1
                ORDER BY qty,product_id""",(src,)).fetchall()
            if items:
                pid,_,stock = st.selectbox('Sản phẩm đã kiểm kê',items,
                    format_func=lambda x:f'{x[0]} · {x[1]} · Tồn {x[2]}')
                old = db.execute("""SELECT minimum,target,lead,enabled FROM reorder_rules
                    WHERE store_id=? AND product_id=?""",(src,pid)).fetchone() or (0,10,7,1)
                with st.form(f'rule-{src}-{pid}'):
                    low = st.number_input('Ngưỡng đặt hàng',0,value=old[0])
                    high = st.number_input('Mức tồn mục tiêu',1,value=old[1])
                    days = st.number_input('Thời gian giao (ngày)',1,value=old[2])
                    enabled = st.checkbox('Tự tạo đề nghị',bool(old[3]))
                    if st.form_submit_button('Lưu và kiểm tra tồn'):
                        action(lambda:configure(db,user,src,pid,low,high,days,enabled))
            else:
                st.info('Kiểm kê sản phẩm tại kho trước khi tạo quy tắc.')
        st.dataframe(rules.rename(columns=dict(store_id='Kho',product_id='SKU',qty='Tồn',
            minimum='Ngưỡng',target='Mục tiêu',lead='Ngày giao',enabled='Bật')),hide_index=True)
    with history:
        table(orders)
    with queue:
        active = orders[orders.status.isin(['draft','ordered'])]
        if active.empty:
            st.info('Chưa có đơn mở. Quản lý có thể bật tự động ở tab Quy tắc theo kho.')
            return
        table(active)
        if not manager:
            st.caption('Quản lý xác nhận đặt hàng và nhận hàng.')
            return
        oid = st.selectbox('Chọn đơn',active.id.tolist())
        r = active[active.id==oid].iloc[0]
        left = int(r.qty-r.received)
        expected = (int(r.qty),int(r.received),r.status)
        st.write(f'**Đơn #{oid} · {r.store_id} · {r.product_id}**')
        with st.form(f'process-{oid}-{left}-{r.status}'):
            if r.status=='draft':
                name = db.execute("SELECT supplier FROM products WHERE product_id=?",
                                  (r.product_id,)).fetchone()[0]
                vendor = st.text_input('Nhà cung cấp',name or '')
                st.caption('Ghi nhận đơn đã đặt bên ngoài. Ứng dụng không gửi đơn cho nhà cung cấp.')
                if st.form_submit_button(f'Xác nhận đã đặt {left} sản phẩm'):
                    action(lambda:process(db,user,oid,'order',supplier=vendor,expected=expected))
            else:
                st.caption('Hệ thống tự ghi phiếu nhập khi nhận. Không lập thêm phiếu nhập thủ công cho đơn này.')
                amount = st.number_input('Số lượng thực nhận',1,left,1)
                if st.form_submit_button('Xác nhận nhận hàng và cộng tồn'):
                    action(lambda:process(db,user,oid,'receive',amount,expected=expected))
                if st.form_submit_button('Hủy phần chưa nhận'):
                    action(lambda:process(db,user,oid,'cancel',expected=expected))
