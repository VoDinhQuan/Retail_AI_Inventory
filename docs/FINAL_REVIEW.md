# Rà soát phiên bản cuối

## Phase 0 — Bảo toàn và audit ban đầu

- Nguồn: branch graduation/retail-inventory-upgrade, commit eae5fd5807bd3f6caa61e221ac5e2e8f21b78bea, working tree sạch.
- Đích: graduation/final-polish; repository đã chuyển sang C:/Users/admin/Documents/Retail_AI_Inventory.
- Đã đọc source, tests, scripts, README, PROJECT_STATUS, teacher_requirements và docs.
- Backup SQLite: backups/final_polish_20261208_185204; manifest SHA-256 111 file (ZIP, yêu cầu giảng viên, mô hình và kết quả).
- Baseline thực chạy: 34 pytest đạt, không skip, 16,71 giây.

| ID | Mức | Vấn đề ban đầu | Hướng xử lý |
|---|---|---|---|
| F01 | High | Cửa hàng hiển thị mọi SKU toàn hệ thống dù chưa từng ghi nhận | Universe SKU–store từ cặp thực và tồn demo, phân biệt không biết/chưa từng ghi nhận |
| F02 | High | Cảnh báo bỏ qua hàng tồn không bán gần đây, bỏ SKU ngoài dự báo mà không giải thích | Hiển thị đủ universe, trạng thái dữ liệu và chậm bán riêng |
| F03 | High | SKU ngừng kinh doanh vẫn có thể được đề xuất/duyệt phiếu đã tạo | Kiểm tra active khi duyệt; không đặt thêm SKU inactive |
| F04 | High | Bootstrap có thể ghép ZIP khác với kết quả cũ | Kiểm SHA-256 ZIP và artifact trước mọi thao tác tạo DB |
| F05 | High | Nhập/ra trong báo cáo gồm điều chuyển, dễ bị hiểu là nhập mới toàn hệ thống | Tách nhập/xuất ngoài và điều chuyển, giữ phương trình đối soát |
| F06 | Medium | Slider Lead Time giữ giá trị nhà cung cấp trước | Đồng bộ state khi nhà cung cấp/lead cấu hình đổi |
| F07 | Medium | Trang nâng cấp vẫn dùng forecast tổng ở đầu trang từ kết quả gốc | Nguồn/strategy nhất quán; backtest nâng cấp theo SKU, không phân rã direct thành ngày |
| F08 | Medium | Dashboard thiếu số SKU/kho theo scope, gross profit/margin và chỉ báo xử lý | KPI cùng nguồn định nghĩa với báo cáo |
| F09 | Medium | Chưa kiểm lại mọi metric/prediction từ mô hình và mọi hàng mô phỏng | Audit replay read-only, không fit/tối ưu thêm |
| F10 | Medium | Quản lý tài khoản kiểm quyền chủ yếu tại UI | Service kiểm quyền và tài khoản còn hoạt động |
| F11 | Medium | Nhánh/path verification script cũ, file bằng chứng bị ghi đè khi chạy lại | Chạy đúng branch và output mới, giữ bằng chứng cũ |
| F12 | Low | Source nhiều câu lệnh trên dòng, HTML lớn và tài liệu cũ | Format source đang chạy; giữ snapshot/artifact; phân loại lưu trữ |

Chưa ghi nhận lỗi Critical sau audit ban đầu. Không đồng nghĩa đã nghiệm thu; các phát hiện cần kiểm thử sau sửa. Không mở rộng mô hình, không thay dataset hoặc kết quả nghiên cứu cũ.
