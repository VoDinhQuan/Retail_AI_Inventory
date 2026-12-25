import streamlit as st
from src.operations import save_catalog, delete_catalog, save_product, save_user
from src.ui_common import show, action


def admin(ctx):
    ctx.require_manager()
    section = st.segmented_control(
        "Quản trị",
        ["Sản phẩm", "Danh mục", "Nhà cung cấp", "Tài khoản"],
        default="Sản phẩm",
        key="admin_section",
        label_visibility="collapsed",
    )
    if section is None:
        st.caption("Chọn một mục quản trị để tiếp tục.")
        return
    with st.container(key="admin_layout"):
        left, right = st.columns([1, 1.9] if section == "Sản phẩm" else [1, 1.35])
        index = left.container(key="ui_card_directory", border=True)
        index.subheader(section, anchor=False)
        with right:
            if section == "Sản phẩm":
                product_editor(ctx, index)
            elif section in ("Danh mục", "Nhà cung cấp"):
                catalog_editor(ctx, index, section == "Nhà cung cấp")
            elif section == "Tài khoản":
                user_editor(ctx, index)


def product_editor(ctx, directory):
    products = ctx.query("SELECT * FROM products ORDER BY product_id")
    selected = directory.selectbox(
        "Sản phẩm cần sửa",
        ["Thêm mới"] + products.product_id.tolist(),
        key="admin_product",
    )
    directory.caption(
        f"{len(products):,} SKU · {products.active.eq(1).sum():,} đang kinh doanh"
    )
    existing = None if selected == "Thêm mới" else selected
    old = products.set_index("product_id").loc[existing].to_dict() if existing else {}
    if existing:
        units, waiting = ctx.con.execute(
            """SELECT
            (SELECT SUM(qty) FROM operational_stock WHERE product_id=?),
            (SELECT COUNT(*) FROM movements WHERE product_id=? AND status='pending')""",
            (existing, existing),
        ).fetchone()
        if units or waiting:
            st.warning(
                f"Còn {units or 0} đơn vị đã ghi nhận và {waiting} dòng chờ. Kiểm tra trước khi ngừng kinh doanh."
            )
    prefix = "product_" + (existing or "new") + "_"
    with st.container(key="ui_card_product_form"), st.form(
        "product_form", border=False
    ):
        st.subheader("Cập nhật sản phẩm" if existing else "Thêm sản phẩm", anchor=False)
        left, right = st.columns(2)
        pid = left.text_input(
            "Mã SKU", existing or "", disabled=bool(existing), key=prefix + "id"
        )
        division = right.text_input(
            "Ngành hàng", old.get("division") or "", key=prefix + "division"
        )
        desc = st.text_input(
            "Mô tả", old.get("description") or "", key=prefix + "description"
        )
        refs = {}
        reference_columns = st.columns(2)
        for index, (table, column, label) in enumerate(
            [
                ("categories", "category", "Danh mục"),
                ("brands", "brand", "Thương hiệu"),
                ("units", "unit", "Đơn vị tính"),
                ("suppliers", "supplier", "Nhà cung cấp"),
            ]
        ):
            options = ctx.query(
                f"SELECT name FROM {table} WHERE active=1 ORDER BY name"
            ).name.tolist()
            previous = old.get(column)
            if previous and previous not in options:
                options.append(previous)
            refs[column] = reference_columns[index % 2].selectbox(
                label,
                options,
                index=options.index(previous) if previous in options else 0,
                key=prefix + column,
            )
        active = st.checkbox(
            "Đang kinh doanh", value=bool(old.get("active", 1)), key=prefix + "active"
        )
        confirmed = (
            existing
            and old.get("active")
            and st.checkbox(
                "Xác nhận nếu ngừng kinh doanh sản phẩm này", key=prefix + "confirm"
            )
        )
        submitted = st.form_submit_button(
            "Lưu sản phẩm", type="primary", key="product_submit"
        )
    if submitted:
        values = dict(
            product_id=pid,
            description=desc,
            division=division,
            active=int(active),
            **refs,
        )
        if existing and old.get("active") and not active and not confirmed:
            st.warning(
                "Vui lòng xác nhận ngừng kinh doanh. Lịch sử giao dịch sẽ được giữ lại."
            )
            return
        action(lambda: save_product(ctx.con, ctx.user, values, existing))
    directory.caption(
        "Ngừng kinh doanh vẫn giữ lịch sử giao dịch."
        if existing
        else "Sau khi tạo sản phẩm, hãy kiểm kê để ghi nhận tồn đầu."
    )
    with st.expander(
        "Danh sách sản phẩm", key="admin_list", on_change="rerun"
    ) as panel:
        if panel.open:
            from src.ui_common import paged_table

            paged_table(products, "Danh sách sản phẩm", "admin", scope=())


def catalog_editor(ctx, directory, suppliers=False):
    tables = {
        "Nhóm sản phẩm": "categories",
        "Thương hiệu": "brands",
        "Đơn vị tính": "units",
    }
    table = (
        "suppliers"
        if suppliers
        else tables[
            directory.selectbox("Loại danh mục", list(tables), key="catalog_type")
        ]
    )
    frame = ctx.query(f"SELECT * FROM {table} ORDER BY name")
    with directory:
        show(frame)
    selected = st.selectbox(
        "Mục cần sửa",
        ["Thêm mới"] + frame.name.tolist(),
        key="catalog_selected_" + table,
    )
    old = None if selected == "Thêm mới" else selected
    row = frame.set_index("name").loc[old].to_dict() if old else {}
    if old:
        from src.operations import CATALOGS

        count = ctx.con.execute(
            f"SELECT COUNT(*) FROM products WHERE {CATALOGS[table]}=?", (old,)
        ).fetchone()[0]
        if count:
            st.caption(
                f"Đang liên kết với {count} sản phẩm. Kiểm tra trước khi ngừng hoạt động."
            )
    prefix = "catalog_" + table + "_" + (old or "new") + "_"
    with st.container(key="ui_card_catalog_" + table), st.form(
        "catalog_form_" + table, border=False
    ):
        label = "nhà cung cấp" if suppliers else "mục"
        st.subheader(("Cập nhật " if old else "Thêm ") + label, anchor=False)
        name = st.text_input("Tên", old or "", key=prefix + "name")
        active = st.checkbox(
            "Hoạt động", value=bool(row.get("active", 1)), key=prefix + "active"
        )
        lead = (
            st.number_input(
                "Lead Time giả định (ngày)",
                min_value=1,
                max_value=365,
                value=int(row.get("lead_days", 7)),
                step=1,
                key=prefix + "lead",
            )
            if suppliers
            else 7
        )
        submitted = st.form_submit_button(
            "Lưu danh mục", type="primary", key="catalog_submit_" + table
        )
    if submitted:
        action(
            lambda: save_catalog(ctx.con, ctx.user, table, name, old, active, int(lead))
        )
    if old and st.button("Xóa mục chưa được sử dụng", key="catalog_delete_" + table):
        action(lambda: delete_catalog(ctx.con, ctx.user, table, old))
    st.caption(
        "Mục đã dùng chỉ được ngừng hoạt động. Đổi tên cập nhật tham chiếu sản phẩm. Lead Time là giả định phục vụ demo, không đo từ dataset."
    )


def user_editor(ctx, directory):
    users = ctx.query(
        "SELECT username,role,store_id,active FROM users ORDER BY username"
    )
    with directory:
        show(users)
    target = st.selectbox(
        "Tài khoản cần sửa", ["Thêm mới"] + users.username.tolist(), key="user_selected"
    )
    old = (
        users.set_index("username").loc[target].to_dict()
        if target != "Thêm mới"
        else {}
    )
    if old and old.get("active"):
        waiting = ctx.con.execute(
            "SELECT count(*) FROM movements WHERE created_by=? AND status='pending'",
            (target,),
        ).fetchone()[0]
        if waiting:
            st.warning(
                f"Tài khoản có {waiting} dòng đang chờ duyệt. Kiểm tra trước khi khóa hoặc đổi quyền."
            )
    prefix = "user_" + target + "_"
    stores = ctx.query(
        "SELECT store_id FROM stores ORDER BY store_id"
    ).store_id.tolist()
    with st.container(key="ui_card_user_form"), st.form("user_form", border=False):
        st.subheader("Cập nhật tài khoản" if old else "Thêm tài khoản", anchor=False)
        left, right = st.columns(2)
        name = left.text_input(
            "Tên tài khoản",
            target if old else "",
            disabled=bool(old),
            key=prefix + "name",
        )
        password = right.text_input(
            "Mật khẩu (để trống khi giữ mật khẩu cũ)",
            type="password",
            key=prefix + "password",
        )
        role = left.selectbox(
            "Vai trò",
            ["staff", "manager"],
            index=1 if old.get("role") == "manager" else 0,
            format_func=lambda v: "Quản lý" if v == "manager" else "Nhân viên",
            key=prefix + "role",
        )
        store = right.selectbox(
            "Kho phân công",
            stores,
            index=stores.index(old["store_id"]) if old.get("store_id") in stores else 0,
            key=prefix + "store",
        )
        enabled = st.checkbox(
            "Tài khoản hoạt động",
            value=bool(old.get("active", 1)),
            key=prefix + "active",
        )
        submitted = st.form_submit_button(
            "Lưu tài khoản", type="primary", key="user_submit"
        )
    if submitted:
        action(
            lambda: save_user(
                ctx.con, ctx.user, name, password, role, store, enabled, bool(old)
            )
        )
