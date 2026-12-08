# Bản trình diễn Retail AI Inventory

Nhánh `ui/simplified-final` kế thừa giao diện `7ce44e9` và phiên bản nghiệp vụ `e182125`. Bản sao source trước chỉnh sửa ở `backups/simplification_7ce44e9.zip`. Quản lý chuyển từ tám nhóm xuống năm, Nhân viên từ năm xuống bốn.

| Yêu cầu giảng viên | Màn hình trước | Vị trí trong bản trình diễn |
|---|---|---|
| M01, S01 — đăng nhập, quyền truy cập | Đăng nhập | Logo, mô tả, tên đăng nhập và mật khẩu |
| M02, S02 — chỉ số kinh doanh và kho | Dashboard | Tổng quan / Tổng quan cửa hàng, bốn KPI và hai biểu đồ |
| M15 — doanh thu, lượng bán | Báo cáo thống kê | Tổng quan → Báo cáo kinh doanh, mở chi tiết và tải CSV |
| M03, M07, S03 — quản lý sản phẩm và tra tồn | Sản phẩm và tồn kho, Quản trị | Danh sách sản phẩm để tra cứu, Quản trị để sửa danh mục hàng |
| AI4 — ABC, chậm bán, bất thường, luân chuyển | Sản phẩm và tồn kho | Phân tích tồn kho, lọc theo danh sách đã chọn |
| M08, M09, S04, S05 — nhập, xuất, điều chuyển | Nhập – xuất – kiểm kê | Giao dịch kho → Tạo phiếu, chỉ hiển thị kho nhận khi điều chuyển |
| S06, S07, S08 — kiểm kê, cập nhật và theo dõi | Nhập – xuất – kiểm kê | Tạo phiếu kiểm kê, Lịch sử và duyệt phiếu |
| M15, S08 — sổ kho và đối soát | Báo cáo thống kê | Giao dịch kho → Báo cáo nhập – xuất – tồn |
| AI1, M11, M12 — dự báo và so sánh mô hình | Dự báo AI/ML | Dự báo nhu cầu, Đánh giá và thực nghiệm |
| AI2, AI3, M13, M14, S09, S10 — nguy cơ thiếu, tồn dư, lúc đặt và lượng nhập | Cảnh báo và đề xuất nhập hàng | Tab cảnh báo cho Quản lý, mục riêng theo kho cho Nhân viên |
| So chính sách và phân tích độ nhạy | Thực nghiệm tồn kho | Đánh giá và thực nghiệm, mở Phân tích nâng cao để xem tiêu chí và độ nhạy |
| M03, M04, M06 — CRUD sản phẩm, danh mục, nhà cung cấp, tài khoản | Quản trị | Giữ bốn mục, quyền và thao tác xóa mềm theo nghiệp vụ |

Đăng nhập đã bỏ số liệu nghiên cứu và phần giới thiệu dài. Dashboard đưa số SKU và số cửa hàng vào dòng phạm vi, giữ riêng số SKU có kho chưa biết tồn và số SKU chưa đủ căn cứ đánh giá rủi ro. Danh mục bán chạy được xếp theo lượng bán quan sát. Dữ liệu bán lịch sử kết thúc ngày 24/04/2026. Dự báo gộp trên 100 SKU, dự báo tại cửa hàng dùng Moving Average 28 ngày. Mô phỏng so Min-Max và Order-up-to trên 27 SKU đủ điều kiện. Các giới hạn về nhu cầu quan sát, Test đã xem và mức tồn đầu giả định vẫn áp dụng.

Các thay đổi nằm ở `app.py`, `src/ui_inventory.py`, `src/ui_analytics.py`, `src/ui_design.py`, `tests/test_ui.py`, `scripts/browser_check.py`, README và tài liệu này. Kiểm thử nghiệp vụ dùng bản sao demo. Bảng chi tiết hỗ trợ cuộn ngang, phân tích lịch sử toàn hệ thống dành cho Quản lý.

## Kiểm chứng trên bản trình diễn

Pytest đạt 54/54. Chromium đạt 40/40 kiểm tra trên bản sao database demo, bao gồm 9 lượt trang và 17 lượt tab của hai vai trò. Đã thao tác tìm kiếm, lọc, tạo tài khoản và danh mục, đổi mô hình/horizon, xem backtest Direct, chọn nhà cung cấp, tải báo cáo CSV và đối chiếu trạng thái phiếu cùng biến động tồn sau khi duyệt. Đối chiếu SHA-256 của 134 file trong manifest bảo toàn ngoài thư mục tests, gồm ZIP, hai database, mô hình, mã nghiệp vụ và kết quả thực nghiệm, đều khớp bản trước. Phạm vi trình duyệt là Chromium desktop và đăng nhập ở chiều rộng điện thoại.

[Bằng chứng Chromium](simplified_ui/browser.json) · [Đăng nhập](simplified_ui/login.png) · [Danh mục ảnh hai vai trò](simplified_ui/)

![Tổng quan Quản lý](simplified_ui/manager_1.png)

Console Chromium ghi nhận ba yêu cầu tài nguyên của Download Button trả 404 trong lượt điều hướng. File CSV nhập–xuất–tồn tải ở cuối lượt có tiêu đề cột đối soát và dòng dữ liệu thực. Chưa xác định được tài nguyên của nút nào phát sinh từng lỗi.
