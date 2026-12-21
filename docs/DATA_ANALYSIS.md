# Phân tích dữ liệu

Đọc results/review21/data_quality.json và source_dictionary.csv để xem kiểu, số thiếu theo cột và kiểm tra ZIP. Hai CSV có 125.751 dòng bán và 284.755 khoảng tồn, không có dòng trùng hoàn toàn. Cột lý do trả trống toàn bộ. Có 7.491 dòng trả, 7.547 đơn vị. Mục tiêu là bán gộp, doanh thu sử dụng trường revenue. Không suy đoán đơn vị tiền.

1.380 dòng tồn âm cần xem cờ bất thường trước khi dùng lượng đã làm sạch. Không phát hiện khoảng chồng lấn hoặc đảo ngày. Có 22.701 khoảng mở và 8.607 khoảng trống tương ứng 299.671 ngày cộng trên các cặp SKU và kho. Thiếu bản ghi khác với số 0 đã ghi nhận.

Trong 328 ngày lịch, trung bình theo SKU có 88,54% ngày không bán dương, nhóm thực nghiệm 67,50%. Mẫu số gồm cả ngày ngoài vòng đời kinh doanh có thể có. Hết hàng cũng có thể che khuất nhu cầu. Không suy ra mùa vụ năm với chuỗi ngắn hơn một năm.

Mở results/figures/review21/01.html đến 10.html cùng plotly.min.js. Lần lượt là doanh thu tháng, bán ngày, bình quân thứ, top SKU, top kho, phân bố tồn theo dòng khoảng, bán theo dòng, độ thưa SKU, doanh thu danh mục, trung bình trượt 28 ngày. Tháng biên có thể thiếu ngày. Phân bố khoảng chưa trọng số thời lượng.
