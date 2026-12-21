# SQLite vận hành

Chi tiết bảng nền ở [ARCHITECTURE](ARCHITECTURE.md). Kết nối ứng dụng bật foreign_keys. Dữ liệu lịch sử được gắn chỉ đọc. Trước khi nâng cấp bản khác hãy sao lưu bằng Connection.backup. Phiếu mới dùng bảng mở rộng tạo nếu thiếu trong giao dịch ghi đầu tiên. Không thay ID, không viết lại lịch sử. Chỉ mục ix_document phục vụ tra nhóm.

~~~mermaid
erDiagram
  users ||--o{ movements : creates
  products ||--o{ movements : identifies
  stores ||--o{ movements : sends
  movements ||--o| movement_groups : line_id
  movements ||--o{ movement_groups : document_id
  movements ||--o{ stock_ledger : posts
  products ||--o{ operational_stock : has
  stores ||--o{ operational_stock : holds
~~~

Mã phiếu là mã dòng đầu. Dòng cũ không có nhóm được xử lý đơn lẻ. COUNT cũ thiếu mốc phải từ chối và lập lại. expected là tồn lúc lập, reason là lý do từ chối. Sổ giữ hai dòng cho điều chuyển. Tồn đầu kỳ lấy sau giao dịch cuối trước kỳ hoặc stock_opening. Tồn cuối lấy trước giao dịch đầu sau kỳ hoặc tồn hiện tại. Nếu chưa biết tồn trước kiểm kê đầu tiên thì không thể đối soát kỳ bao trùm lần đếm đó.
