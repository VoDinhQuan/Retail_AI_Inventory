# Kế hoạch 21/12/2026
Git sạch. Có hai DB, ZIP và thí nghiệm direct/recursive. Giữ đối chứng graduation_v1.
- [x] P0 Sao lưu và kiểm tra SQLite
- [x] P1 EDA và đặc trưng thiếu, chạy riêng
- [x] P1 Kiểm tra mô phỏng và chính sách định kỳ
- [x] P2 Phiếu nhiều dòng, kiểm kê lỗi thời, lý do từ chối, báo cáo kỳ
- [x] P2 Giao diện, kiểm thử và tài liệu

## Phạm vi đã kiểm tra

Chi tiết tệp trong CHANGELOG, bằng chứng trong TEST_REPORT và REQUIREMENTS_CHECKLIST. Các bước trên đã chạy trong phạm vi dữ liệu hiện có. Kết quả hai lần huấn luyện ở MODEL_EVALUATION và giả định mô phỏng ở INVENTORY_POLICY.

## Còn mở

- [ ] Tách hóa đơn bán khỏi OUT nếu có quy trình bán và giá bán được xác nhận.
- [ ] Nhận dữ liệu theo lô, ngày nhận hàng và kỳ kiểm thử mới trước khi kiểm chứng tuổi hàng, lead time và nhu cầu ngoài mẫu.
- [ ] Kiểm tra trình duyệt, tải CSV thực tế và nhiều phiên đồng thời. Kiểm kê so số dư nên chưa phát hiện giao dịch bù trừ về cùng số lượng.
- [ ] Các mốc chia dữ liệu và quy mô lựa chọn trong pipeline gốc vẫn cố định để duy trì đối chứng.
