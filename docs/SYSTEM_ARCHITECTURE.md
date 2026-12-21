# Kiến trúc và quy trình

Xem thêm [sơ đồ chức năng và hoạt động](ARCHITECTURE.md). Sơ đồ dưới đây bổ sung quy trình phiếu nhiều dòng.

~~~mermaid
flowchart LR
  UI[Streamlit] --> B[operations và reporting]
  B --> D[(demo.db)]
  B -->|chỉ đọc| R[(retail.db)]
  R --> E[experiments]
  E --> CSV[backtest và metrics]
  CSV --> I[inventory_experiments]
  CSV --> UI
~~~

~~~mermaid
flowchart TD
  T[Train chọn SKU] --> H[Lịch sử trước mốc]
  H --> F[Lag và cửa sổ]
  F --> Y[Nhãn đủ kỳ trong Train]
  Y --> M[Fit RF và LightGBM]
  M --> V[So với MA trên Validation]
  V --> X[Mô tả Test cũ]
~~~

~~~mermaid
sequenceDiagram
  actor NV as Nhân viên
  participant UI as Streamlit
  participant DB as SQLite
  actor QL as Quản lý
  NV->>UI: Nhập danh sách SKU tại kho được giao
  UI->>DB: Kiểm quyền và ghi nhóm chờ duyệt
  QL->>UI: Chọn mã phiếu
  UI->>DB: BEGIN IMMEDIATE và kiểm tra từng dòng
  alt Có dòng không hợp lệ
    DB-->>UI: Rollback toàn phiếu
  else Đủ điều kiện
    DB-->>UI: Commit tồn, sổ và trạng thái
  end
~~~

~~~mermaid
flowchart LR
  A[Nhập hoặc xuất] --> P[Chờ duyệt]
  P --> R[Từ chối kèm lý do]
  P --> C{Tất cả dòng hợp lệ?}
  C -->|Có| S[Cập nhật sổ và tồn]
  C -->|Không| P
~~~
