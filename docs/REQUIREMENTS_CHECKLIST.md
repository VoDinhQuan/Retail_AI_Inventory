# Đối chiếu teacher_requirements.txt

Mức kiểm tra theo chức năng, chưa nghiệm thu người dùng.

| Mã | Phạm vi triển khai | Bằng chứng hoặc giới hạn |
|---|---|---|
| M01 | Đăng nhập, kiểm quyền service, đổi mật khẩu | AppTest và auth |
| M02 | KPI, Pareto, nhập ưu tiên và dòng chờ | AppTest, đối soát doanh thu |
| M03 | CRUD mềm, tìm theo mã và mô tả | AppTest, dịch vụ |
| M04 | Nhóm, thương hiệu, đơn vị | AppTest danh mục và kiểm tra tham chiếu |
| M06 | Tài khoản, gán kho, chặn tự khóa quản lý | Kiểm tra quyền phiên |
| M07 | Tra tồn theo SKU và kho | Phân biệt NULL và 0 |
| M08 | Nhập nhiều dòng, duyệt, từ chối | AppTest nhập và test rollback |
| M09 | Xuất và điều chuyển | Một phần, OUT chưa lập hóa đơn bán riêng |
| M11 | Dự báo 7/14/30 ngày, chuỗi ngày | Dữ liệu lịch sử, chưa có cập nhật trực tiếp |
| M12 | So sánh và backtest | Hai lần huấn luyện, lọc split |
| M13 | ROP, đệm và lượng đặt | Mô phỏng, chưa có đơn mua thực |
| M14 | Cảnh báo dư và thiếu | Quy tắc theo dự báo |
| M15 | Doanh thu và nhập xuất tồn | Sổ thử nghiệm theo UTC, doanh thu lịch sử tách biệt |
| S01 | Đăng nhập | AppTest cả hai vai trò |
| S02 | Dashboard theo kho | Kiểm tra phạm vi |
| S03 | Tra cứu | AppTest lọc và kết quả rỗng |
| S04 | Lập nhập | Service dùng chung, AppTest nhóm với quản lý |
| S05 | Lập xuất | Test nhân viên, chặn sai kho |
| S06 | Cập nhật tồn | Sau duyệt, kiểm tra số dư |
| S07 | Kiểm kê | Test tăng giảm và thay đổi trong khi chờ |
| S08 | Lịch sử | SQL gồm kho nhận, chưa chạy trình duyệt riêng cho kho nhận |
| S09 | Cảnh báo trong ứng dụng | MA 28 ngày tại kho, không gửi thông báo ngoài |
| S10 | Đề xuất đặt hàng | Kỳ kiểm tra giả định, không gửi đơn |
