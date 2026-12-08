# Hướng dẫn trình diễn và bảo vệ

## Khởi động

Cài đặt theo README. Dùng localhost; hai tài khoản mẫu manager / Manager123! và staff / Staff123!. Trước buổi trình diễn, sao lưu cả `data/retail.db` và `data/demo.db`. Không dùng database dự phòng để ghi đè khi ứng dụng đang chạy.

## Kịch bản Quản lý

1. Đăng nhập manager, chọn Toàn hệ thống tại sidebar. Tổng quan trình bày doanh thu lịch sử và tồn demo đã biết. Không gọi các KPI này là dữ liệu trực tiếp của doanh nghiệp.
2. Sản phẩm và tồn kho: tìm SKU, xem ô tồn trống khác với tồn 0. Phân tích ABC, chậm bán, bất thường và turnover là các chỉ báo lịch sử.
3. Quản trị → Danh mục: thêm nhóm, brand hoặc ĐVT. Sửa tên; mục đã tham chiếu chỉ ngừng hoạt động, không xóa cứng. Quản trị → Sản phẩm: thêm SKU demo, cập nhật thông tin hoặc bỏ “Đang kinh doanh” để xóa mềm.
4. Quản trị → Nhà cung cấp: chỉnh Lead Time và nhấn Lưu. Trình bày rõ đây là giả định. Quản trị → Tài khoản: tạo Nhân viên, gán kho; sửa quyền, trạng thái hoặc mật khẩu. Không thể tự khóa/hạ quyền tài khoản đang dùng.
5. Nhập – xuất – kiểm kê: với kho chưa biết tồn, lập phiếu Kiểm kê trước; COUNT là số đếm thực tế, không phải chênh lệch. Duyệt để xác lập tồn. Sau đó lập Nhập/Xuất, kiểm tra pending chưa đổi tồn; duyệt mới đổi tồn.
6. Điều chuyển: chọn hai kho khác nhau đã có tồn SKU, tạo và duyệt. Kiểm tra lịch sử ở cả hai kho và Báo cáo thống kê → Sổ biến động. Tổng tồn hai kho không đổi.
7. Thử xuất vượt tồn: duyệt báo “Không đủ hàng”, phiếu vẫn pending, tồn không đổi. Duyệt thành công không thể thực hiện lần hai. Có thể từ chối phiếu pending.
8. Dự báo AI/ML: chọn SKU, phương pháp và 7/14/30 ngày. Mốc dự báo là 25/04/2026. Chọn bộ kết quả nâng cấp để so direct/recursive, MAE/RMSE/WAPE/Bias; chọn Validation trước khi trình bày Test.
9. Cảnh báo: chọn nhà cung cấp, lead/review và buffer. Toàn hệ thống chỉ áp dụng 100 SKU đã chọn, cần đủ coverage. Lead Time vượt phạm vi 30 ngày sẽ không tạo đề xuất thiếu căn cứ. Đề xuất không tự tạo đơn mua hoặc phiếu nhập.
10. Thực nghiệm tồn kho: đổi 50%/75%/100%, xem hai chính sách, chi phí, fill rate và danh sách SKU bị loại. Báo cáo thống kê tải CSV doanh thu và nhập–xuất–tồn; chênh lệch đối soát phải bằng 0 ở cặp có tồn đầu đã biết.

## Kịch bản Nhân viên

Đăng xuất manager rồi đăng nhập staff. Chỉ thấy năm trang được cấp quyền và kho STR-1006. Có thể tra cứu, lập phiếu nhập/xuất/kiểm kê; không có quyền duyệt, điều chuyển, sửa danh mục/tài khoản hoặc thực nghiệm gộp. Cảnh báo cửa hàng dùng Moving Average 28 ngày tại cửa hàng. Lập phiếu rồi đăng nhập lại manager để duyệt. Staff xem lịch sử điều chuyển nhận hàng trong kho được giao.

## Câu hỏi bảo vệ nên chuẩn bị

- Mục tiêu là lượng bán ra quan sát, không phải nhu cầu tiềm ẩn. Không có nhãn mất doanh số hoặc stockout để huấn luyện classifier.
- 100 SKU giữ nguyên từ lựa chọn Train; tổng dataset vẫn 2.326 SKU và 40 cửa hàng. Không tuyên bố mô hình đã dự báo được mọi SKU hoặc riêng từng cửa hàng.
- Direct H ngày cắt các mẫu có ngày kết thúc nhãn vượt Train; recursive không nhìn actual trong horizon. Lịch sử đã xảy ra trước origin Validation/Test được phép dùng làm đầu vào, mô hình không refit bằng Test.
- Test cũ đã được xem trước nâng cấp. Thử nghiệm mới là thăm dò, không phải một holdout chưa từng sử dụng. Chọn cách dự báo bằng WAPE Validation và không ép ML thắng baseline.
- Safety stock = ceil(1,645 × std tổng lượng bán tuần trước Test × sqrt(L+R)); chỉ có bốn tuần để ước lượng nên độ tin cậy còn hạn chế.
- Order-up-to tuần dùng target = dự báo 7 ngày × (L+1) + safety; giả định mức bán tuần tiếp theo tương tự. Inventory position = on-hand + incoming. Min-Max dùng min/max cố định từ bốn tuần trước Test.
- Mô phỏng: nhận hàng đầu tuần, đặt trước bán, bán mất doanh số khi thiếu, tính holding trên tồn cuối tuần. Lead 1 tuần nghĩa là đơn đặt tuần t đến đầu tuần t+1. Không suy ra ngày thiếu chính xác từ tổng tuần.
- Chi phí giữ kho = tồn cuối tuần × giá vốn × 20%/52; shortage = lượng thiếu × giá vốn × 50%; ordering = 5 khi lượng đặt > 0. Không bao gồm mua hàng hoặc định giá pipeline cuối kỳ.
- Tồn đầu 50/75/100% là giả định (làm tròn xuống đơn vị nguyên), không phải số đo mới. 27/100 SKU đủ điều kiện không đại diện toàn ngành.

Giới hạn hiện tại: phiếu đơn SKU, báo cáo demo toàn kỳ từ migration, không đơn mua thật, không ERP/thông báo đẩy, không quản lý lô/hạn sử dụng. Tiền tệ và quyền phân phối dataset chưa xác minh. Giao diện dùng widget native, có mô tả biểu đồ/bảng và nhãn; không tuyên bố chứng nhận WCAG.
