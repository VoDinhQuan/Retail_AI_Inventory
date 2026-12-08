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

## Activity — duyệt phiếu

```mermaid
flowchart TD
    A[Quản lý chọn phiếu] --> B[BEGIN IMMEDIATE]
    B --> C{Tài khoản còn quyền manager?}
    C -- Không --> X[Rollback và báo lỗi]
    C -- Có --> D{Phiếu pending và SKU còn active?}
    D -- Không --> X
    D -- Có --> E{COUNT hay tồn nguồn đã biết?}
    E -- Không --> X
    E -- Có --> F{Tồn sau không âm và kho nhận hợp lệ?}
    F -- Không --> X
    F -- Có --> G[Cập nhật tồn nguồn và kho nhận nếu điều chuyển]
    G --> H[Ghi ledger từng kho và trạng thái approved]
    H --> I{Mọi câu lệnh thành công?}
    I -- Không --> X
    I -- Có --> J[Commit]
```

## Luồng dữ liệu và Machine Learning

```mermaid
flowchart LR
    ZIP[ZIP gốc có SHA-256] --> V[Kiểm fingerprint và chất lượng]
    V --> DB[retail.db lịch sử read-only]
    DB --> T[Train: chọn cố định 100 SKU]
    T --> F[Lag / rolling / sale ratio / calendar / category Train]
    F --> M[MA / RF / LightGBM]
    M --> VAL[Validation chọn bằng WAPE]
    VAL --> TEST[Test chỉ mô tả: đã được quan sát]
    TEST --> ART[Mô hình / backtest / metrics / config / snapshot]
    ART --> SIM[27 SKU: mô phỏng tuần hai chính sách]
    DB --> UI[Streamlit / Plotly]
    DEMO[demo.db nghiệp vụ] --> UI
    UI --> DEMO
```

Direct H ngày chỉ fit nhãn kết thúc trong Train. Recursive nối dự báo của chính mô hình vào lịch sử; không chèn actual trong horizon. Audit cuối phát lại toàn bộ 31.200 dòng backtest và 9.000 dự báo ngày gốc bằng các model đã lưu, không fit thêm. Source snapshots và kết quả cũ giữ nguyên dù source đang chạy được định dạng lại.

## Quy trình mô phỏng tuần

```mermaid
flowchart LR
    R[Nhận đơn đến hạn đầu tuần] --> P[Tính on-hand + pipeline]
    P --> O[Order-up-to hoặc Min-Max]
    O --> Q[Đặt đơn đến đầu tuần t+L]
    Q --> D[Phát sinh lượng bán quan sát]
    D --> S[Đáp ứng tối đa on-hand; phần thiếu là lost sales]
    S --> C[Holding trên tồn cuối tuần + shortage + ordering]
    C --> N[Tuần tiếp theo / báo cáo terminal incoming]
    N --> R
```

Inventory Position và Lead Time trong mô phỏng tính theo tuần; recommendation trên giao diện dùng đường dự báo theo ngày và Lead Time ngày. Điều chuyển trong nghiệp vụ không phải đơn mua hàng của mô phỏng.
