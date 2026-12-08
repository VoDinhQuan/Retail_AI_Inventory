# ERD và Use Case

Ứng dụng Python/SQLite/Streamlit/Plotly đơn tiến trình. Tám nhóm giao diện ở `app.py`; hiển thị chia thành `ui_inventory.py`, `ui_analytics.py`, `ui_admin.py` và helper `ui_common.py`. Nghiệp vụ nằm ở operations/database/policy, không huấn luyện lại khi mở trang.

## ERD vận hành demo

```mermaid
erDiagram
    CATEGORIES ||--o{ PRODUCTS : category
    BRANDS ||--o{ PRODUCTS : brand
    UNITS ||--o{ PRODUCTS : unit
    SUPPLIERS ||--o{ PRODUCTS : supplier
    PRODUCTS ||--o{ OPERATIONAL_STOCK : product_id
    STORES ||--o{ OPERATIONAL_STOCK : store_id
    PRODUCTS ||--o{ STORE_PRODUCTS : product_id
    STORES ||--o{ STORE_PRODUCTS : store_id
    STORES o|--o{ USERS : assigned_store
    USERS ||--o{ MOVEMENTS : created_by
    USERS o|--o{ MOVEMENTS : approved_by
    PRODUCTS ||--o{ MOVEMENTS : product_id
    STORES ||--o{ MOVEMENTS : source
    STORES o|--o{ MOVEMENTS : destination
    MOVEMENTS ||--o{ STOCK_LEDGER : movement_id
    PRODUCTS ||--o{ STOCK_LEDGER : product_id
    STORES ||--o{ STOCK_LEDGER : store_id
    PRODUCTS ||--o{ STOCK_OPENING : product_id
    STORES ||--o{ STOCK_OPENING : store_id
    PRODUCTS {
        text product_id PK
        text description
        text category FK
        text brand FK
        text unit FK
        text supplier FK
        int active
    }
    OPERATIONAL_STOCK {
        text product_id PK,FK
        text store_id PK,FK
        int qty
    }
    USERS {
        text username PK
        text password_hash
        text role
        text store_id FK
        int active
    }
    SUPPLIERS {
        text name PK
        int lead_days
        int assumed
        int active
    }
    MOVEMENTS {
        int id PK
        text kind
        text status
        int qty
        text product_id FK
        text store_id FK
        text destination FK
        text created_by FK
        text approved_by FK
    }
    STOCK_LEDGER {
        int id PK
        int movement_id FK
        text product_id FK
        text store_id FK
        int before_qty
        int after_qty
        int delta
    }
```

Quan hệ logic lịch sử: products → sales/inventory/forecast/backtest/analytics; stores → sales/inventory. Các bảng này trong retail.db được đọc độc lập, không có FK xuyên hai database. Chỉnh mô tả/danh mục sản phẩm demo không sửa metadata Train trong ZIP.

## Use Case hai actor

```mermaid
flowchart LR
    M[Quản lý]
    S[Nhân viên]
    Login([Đăng nhập / đăng xuất])
    View([Dashboard / tra cứu tồn])
    Draft([Lập phiếu nhập / xuất / kiểm kê])
    Approve([Duyệt / từ chối phiếu])
    Transfer([Điều chuyển giữa hai kho])
    Catalog([CRUD sản phẩm / danh mục / brand / ĐVT])
    Supplier([Quản lý Lead Time giả định])
    Users([Quản lý tài khoản / phân quyền])
    Forecast([Dự báo ML gộp / so sánh mô hình])
    Alert([Cảnh báo / đề xuất nhập])
    Sim([Thực nghiệm Order-up-to / Min-Max])
    Report([Báo cáo doanh thu / nhập-xuất-tồn])
    M --> Login & View & Draft & Approve & Transfer & Catalog & Supplier & Users & Forecast & Alert & Sim & Report
    S --> Login & View & Draft & Alert & Report
    S -. chỉ kho được phân công .-> View
    S -. chỉ kho được phân công .-> Draft
    S -. Moving Average cấp cửa hàng .-> Alert
```

Phiếu có vòng đời pending → approved hoặc rejected. Quản lý duyệt trong một `BEGIN IMMEDIATE`: kiểm tra pending, tồn nguồn/nhận, cập nhật tồn, ledger và trạng thái trong một transaction. Lỗi sẽ rollback toàn bộ. Không cho xuất âm, điều chuyển cùng kho hoặc duyệt/từ chối lần hai. Điều chuyển xuất hiện trong lịch sử của cả kho nguồn và kho nhận.
