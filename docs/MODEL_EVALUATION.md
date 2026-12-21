# Dự báo bán gộp

Train đến 28/12/2025, Validation đến 01/03/2026, Test đến 24/04/2026. Chọn 100 SKU từ Train có ít nhất 16 tuần ghi nhận, ưu tiên số tuần rồi sản lượng giảm dần, hòa thì mã tăng dần. Gộp kho giúp giảm thưa và loại trừ nhiều SKU ít hoạt động khỏi phạm vi kết luận. Không có holdout mới. Các cửa sổ 14 và 30 ngày chồng lấn vì bước dự báo 7 ngày.

MA dự báo trung bình 7 ngày gần nhất rồi nối dự báo vào lịch sử. RF lấy trung bình cây, LightGBM cộng dần cây sửa sai. Recursive lặp mô hình một ngày. Direct học tổng riêng mỗi kỳ, chỉ nhận nhãn kết thúc trong Train. Lag và cửa sổ dừng trước ngày đầu dự báo. Mã danh mục học từ Train là số thứ tự nên cây có thể học quan hệ thứ tự giả.

| WAPE Test 7 ngày (%) | Gốc | graduation_v1 | review21 | alternative21 |
|---|---:|---:|---:|---:|
| MA |73,87|73,87|73,87|73,87|
| RF đệ quy |86,90|94,06|91,79|90,64|
| LightGBM đệ quy |93,22|102,60|99,62|92,78|

review21 thêm lag 2/3/21, cực đại 7, xu hướng hai tuần, cuối tuần và tỷ lệ ngày 0 (trùng thông tin với tỷ lệ bán khi lượng không âm). So với graduation_v1 cả hai cây giảm WAPE 7 ngày. alternative21 giảm độ sâu RF 9 xuống 7, tăng lá tối thiểu 5 lên 12, LightGBM 9 lá và Poisson. Mỗi lần seed 42. Validation 7 ngày của cấu hình thay thế là 102,46% RF, 97,71% LightGBM và 81,86% MA. MA dẫn đầu cả ba kỳ Validation. Test MA lần lượt 73,87 / 68,49 / 74,08%. Không chọn theo Test.

Với e = dự báo trừ thực tế, MAE là trung bình |e|, RMSE là căn trung bình e², Bias là trung bình e, WAPE = 100 × tổng |e| / tổng bán (trống nếu tổng bằng 0). Mỗi quan sát là tổng SKU tại một mốc. Chuỗi thưa khiến dự báo dương nhỏ lặp lại tạo sai số lớn trên tổng bán thấp. Bias Test 7 ngày review21 của RF +1,56, LightGBM +1,64 và MA +0,42 cho thấy dự báo dư. PROD-100803 và PROD-100804 có MAE MA 23,13 và 12,53 với Bias +7,91 và +4,44. Sai số tuyệt đối cao nhưng WAPE chỉ 67,48 và 35,09% do sản lượng lớn.

Tra metrics.csv, timings.csv, feature_importance.csv, validation_selection.csv và backtest.csv trong mỗi thư mục mới. So sánh importance trong từng mô hình. Xem results/figures/review21/sku_errors.csv để biết số mốc và lỗi theo SKU.


## Quy tắc lựa chọn trên ứng dụng

Đọc forecast và metrics từ cùng bản lịch sử SQLite. Với mỗi SKU, kỳ H bắt đầu ngay sau ngày bán cuối của dataset. Mỗi phương pháp phải có đúng H ngày liên tiếp, không lặp, số dự báo hữu hạn và không âm. Chỉ dùng WAPE hữu hạn không âm, duy nhất cho phương pháp trên validation cùng kỳ. Ưu tiên WAPE nhỏ nhất. Khi bằng nhau hoặc thiếu toàn bộ điểm hợp lệ, thứ tự dự phòng là Moving Average, Random Forest, LightGBM trong số các chuỗi đủ ngày. Nếu dùng dự phòng thì giao diện giải thích. Không có chuỗi đủ ngày thì không tính tổng.

WAPE là chỉ số toàn nhóm, không phải sai số riêng SKU. Khác biệt lựa chọn giữa SKU chỉ xuất hiện nếu độ đầy đủ chuỗi khác nhau. Không lấy Test, kết quả Direct hoặc chỉ số từ bộ nâng cấp để chọn chuỗi ngày gốc. Thứ tự tổng dự báo chỉ dùng cho danh sách sau chọn mô hình.
