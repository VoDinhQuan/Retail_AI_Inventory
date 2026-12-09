# Retail AI Inventory · giao diện trình diễn

Bản nền là commit `0caf76e`. Quản lý có năm nhóm chức năng, Nhân viên có bốn. Các KPI đầu trang Sản phẩm tính theo phạm vi kho đang chọn. Bộ lọc và CSV áp dụng cho tập kết quả phía dưới. Có thể kéo rộng cột Mô tả để đọc đầy đủ tên hàng. Biểu đồ danh mục trên Tổng quan xếp theo doanh thu ròng lịch sử.

[Trang sản phẩm trước](before/manager_2_1366.png) · [Trang sản phẩm sau](after/manager_2_1366.png) · [Dự báo và biểu đồ toàn trang](manager_4.png) · [Tìm kiếm không có kết quả](empty.png)

Đã chạy 54 pytest và 40 kiểm tra Chromium, gồm giao dịch kho, phân quyền, quản trị, dự báo và xuất CSV. Lượt workflow cuối có danh sách lỗi trang và lỗi console rỗng. Đã kiểm tra điều hướng từ Tổng quan tới Sản phẩm bằng phím mũi tên và viền focus. 134 tệp trong manifest bảo toàn ngoài thư mục kiểm thử khớp SHA-256. Hai database được kiểm tra theo byte.

Mỗi bộ ảnh trước và sau có 30 ảnh, gồm đăng nhập và các trang của hai vai trò ở 1920×1080, 1440×900 và 1366×768. Bảng nhiều cột hỗ trợ cuộn ngang trong bảng. Ảnh viewport ghi phần đang nhìn thấy. Một số ảnh trang phân tích được chụp khi biểu đồ đang tải, xem ảnh toàn trang bổ sung để đọc biểu đồ.

[Bằng chứng trước](before/verification.json) · [Bằng chứng sau](after/verification.json) · [Kiểm tra nghiệp vụ](workflow.json)
