# Đối chiếu yêu cầu giảng viên – MVP

Mức khá: tập trung 4 nhóm AI/ML và nghiệp vụ kho đơn giản. Đã chạy thực nghiệm; phần giao diện đã viết nhưng chưa chạy kiểm tra thực tế. Mã dưới đây mô tả phạm vi đã lập trình, không phải xác nhận nghiệm thu UI.

| Mã / yêu cầu | Phạm vi MVP | Lưu ý |
|---|---|---|
| AI1 / M11, M12 | Dự báo 7/14/30 ngày, theo SKU, biểu đồ, MAE RMSE WAPE Bias, 3 phương pháp | 100 SKU gộp, không forecast ML riêng từng cửa hàng |
| AI2 / M14 | Dự đoán ngày thiếu hàng, risk 3 mức, tồn thấp/dư qua ngưỡng | Quy tắc dựa dự báo; không có nhãn stockout để train classifier; chưa có push notification; dư hàng = vị thế tồn vượt mục tiêu (excess_units) |
| AI3 / M13 | Safety Stock, ROP, Order-up-to, lead/review, thời điểm đặt | Lead time giả định; không có đơn mua hàng đang đi đường thật |
| AI4 | ABC, slow-moving, biến động, turnover proxy | Thiếu ngày nhập lô, không tính tuổi hàng thật |
| M01 / S01 | Login + 2 role, password hash | Chỉ local demo |
| M02 / S02 | Dashboard doanh thu, lượng bán, tồn, tồn 0 theo phạm vi | Cảnh báo dự báo ở trang riêng |
| M03 / S03 | Thêm sửa, xóa mềm, tra cứu | SKU demo mới không có lịch sử ML |
| M04 | Sửa ngành hàng, category, brand, ĐVT trong sản phẩm | Chưa có CRUD danh mục riêng |
| M06 | Tạo tài khoản, đổi quyền, kho, hoạt động | Chưa có đổi mật khẩu UI |
| M07 / S06 / S07 | Theo dõi tồn, kiểm kê/cập nhật qua phiếu duyệt | Tồn không rõ phải kiểm kê trước |
| M08 / S04 | Phiếu nhập, duyệt, trạng thái | Phiếu đơn SKU, chưa có chứng từ nhiều dòng |
| M09 / S05 | Phiếu xuất, điều chuyển, duyệt | Bán lịch sử chỉ đọc |
| M15 / S08 | Báo cáo tháng, lịch sử nghiệp vụ, CSV | Báo cáo nhập xuất demo chưa phải đối soát nhập-xuất-tồn đầy đủ |
| S09 / S10 | Xem cảnh báo và đề xuất riêng kho | Moving Average tại kho, không phải pooled ML |

## Trước khi bảo vệ
1. Cài Python 3.12 + Streamlit, kiểm thử từng trang trên máy Windows.
2. Cô xác nhận phạm vi 100 SKU ML và dự báo gộp; thảo luận yêu cầu danh mục độc lập, cảnh báo dư hàng và báo cáo nhập-xuất-tồn đầy đủ.
3. Cải thiện ML trên Validation / thiết kế tập kiểm thử mới nếu thử nghiệm lại sau khi xem Test. Không chọn mô hình vì kết quả Test tốt.
4. Kiểm tra độ bao phủ tồn kho, bổ sung data dictionary và nguồn gốc dataset.
5. Chốt mô hình, chính sách, giả định và báo cáo đúng số liệu; không khẳng định ML tốt hơn khi không có bằng chứng.
