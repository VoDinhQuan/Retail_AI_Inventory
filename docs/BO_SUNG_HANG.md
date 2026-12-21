# Bổ sung hàng theo kho

Dùng với database hiện có. Sao lưu data/retail.db khi ứng dụng đã tắt trước khi thử. Khởi động bằng python -m streamlit run app.py. Ứng dụng tạo thêm hai bảng reorder_rules và supply_orders khi mở. Không cần chạy lại pipeline.

1. Quản lý chọn **Bổ sung tự động → Quy tắc theo kho**. Chọn kho và SKU có tồn đã biết. Nếu chưa có số tồn, lập và duyệt phiếu kiểm kê trước.
2. Ví dụ còn 5, đặt ngưỡng 2, mục tiêu 10, thời gian giao 3 ngày. Bật tự tạo và lưu. Duyệt xuất 3. Tồn còn 2, đề nghị 8 xuất hiện trên trang Xử lý đơn.
3. Đặt hàng bên ngoài và xác nhận nhà cung cấp. Tồn vẫn là 2. Nhận 5 thì tồn thành 7, còn 3 đang về. Nhận tiếp 3 thì tồn thành 10. Mỗi lần nhận ghi phiếu IN đã duyệt. Không nhập tay lần nữa.
4. Nếu hủy phần chưa giao, hệ thống tính lại nhu cầu. Tắt quy tắc để dừng tạo đề nghị. Đơn đã đặt vẫn cần nhận hoặc hủy. Nhân viên xem đơn của kho mình. Chỉ quản lý xác nhận đặt, nhận và hủy.

Khi lưu quy tắc hoặc xử lý giao dịch trong ứng dụng, vị thế dùng để tạo đề nghị bằng tồn + phần chưa nhận của đơn đã đặt + phiếu nhập và điều chuyển đến chờ duyệt. Nếu vị thế ≤ ngưỡng thì đề nghị bằng mục tiêu trừ vị thế. Phiếu chờ duyệt chỉ tạm giữ chỗ để tránh đề nghị trùng. Cần xử lý các phiếu treo. Mỗi kho và SKU có tối đa một đề nghị mở, điều chỉnh khi giao dịch thay đổi.

Trang Cảnh báo dùng dự báo lịch sử riêng, trừ đơn đã đặt khi tính lượng nhập. Ngưỡng tự động do quản lý đặt, không phụ thuộc 100 SKU thực nghiệm. Không có dịch vụ chạy nền, không gửi đơn ra ngoài, không theo dõi sửa trực tiếp SQLite. Ngày giao tính theo ngày máy chạy ứng dụng. Tham khảo quy tắc bổ sung hàng của Odoo Inventory.
