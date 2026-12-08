# Retail AI Inventory – đồ án tốt nghiệp mức khá

Tên đề tài: Ứng dụng học máy trong dự báo nhu cầu và tối ưu hóa chính sách hàng tồn kho ngành bán lẻ: nghiên cứu thực nghiệm trên bộ dữ liệu Retail Transactions and Stocks Data.

## 1. Chạy trên Windows / VSCode
- Giải nén ZIP vào một thư mục mới. Không ghi đè dự án VN2.
- Cài Python 3.12 (64-bit) nếu chưa có. Mở `run.bat` bằng chuột hoặc sử dụng CMD trong VSCode:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Database và kết quả thực nghiệm đã có sẵn. Hai tài khoản demo (chỉ dùng localhost, đổi mật khẩu trước khi chia sẻ công khai):
- manager / Manager123!
- staff / Staff123! (STR-1006)

## 2. Tái lập thực nghiệm
Database `data/retail.db` có cả dữ liệu lịch sử và trạng thái kho demo. **Sao lưu/đổi tên file này trước khi chạy lại pipeline**; không xóa dữ liệu vận hành thật. Pipeline từ chối ghi đè DB hiện có. Các CSV kết quả có thể được tái tạo.

```bat
python -m src.pipeline
python -m src.extra_analysis
python -m pytest -q
```

Môi trường tạo kết quả: xem `results/environment.txt`. Các phiên bản thư viện gần nhau có thể tạo sai khác nhỏ. `data/raw/dataset.zip` là file nguồn được cung cấp; chưa xác minh nguồn gốc, doanh nghiệp hay tiền tệ. Không công bố dữ liệu công khai nếu chưa xác định quyền chia sẻ.

## 3. Quy trình và phương pháp
- 125751 bản ghi sales; 284755 inventory; 2326 SKU; 40 cửa hàng; 63556 cặp SKU–store quan sát được. Không tạo mọi tổ hợp. `Product No` là khóa SKU, không lấy mã từ description. Hàng trả lưu riêng; tồn âm giữ nguyên và thêm tồn điều chỉnh; khoảng 9999-12-31 giới hạn đến 24/04/2026. Tồn thiếu không gán bằng 0.
- EDA toàn hệ thống. Chọn 100 SKU Scholar Footwear bằng số tuần bán dương và lượng bán chỉ từ Train, tối thiểu 16 tuần. Dự báo gộp theo SKU toàn hệ thống. Không giao dịch = lượng bán ghi nhận bằng 0 với giả định sổ bán đầy đủ, KHÔNG phải nhu cầu thực bằng 0.
- Train 02/06/2025–28/12/2025; Validation 29/12/2025–01/03/2026; Test 02/03–24/04/2026. Đặc trưng lag 1/7/14/28, mean 7/14/28, thứ, tháng. 18200 mẫu huấn luyện. Moving Average 7 ngày; Random Forest; LightGBM. Hai ML dùng mô hình chung cho SKU, fit Train, dự báo daily recursive 7/14/30 ngày. Mỗi origin cách 7 ngày, chỉ dùng lịch sử trước origin và dự báo của chính nó trong horizon. Đánh giá tổng lượng bán từng horizon; horizon dài có ít origin hơn. Chọn mô hình mặc định bằng WAPE Validation 7 ngày: Moving Average. Không refit bằng Test.
- WAPE Test 7 ngày: MA 73.87%, RF 86.90%, LightGBM 93.22%. Sai số cao; không tuyên bố ML thắng. RF có RMSE 7 ngày thấp hơn baseline. Dự báo cuối kỳ 25/04–24/05/2026 là dự báo lịch sử, không phải hiện tại.
- Mô phỏng Order-up-to hàng tuần: tồn gộp, không chuyển hàng thực tế; chỉ 27 SKU có tồn đầu 01/03, giá vốn dương và >=80% cửa hàng có bán trong 28 ngày trước đó có snapshot. Tồn thiếu vẫn chưa biết. Safety stock cố định từ 4 tuần trước Test; Lead Time 1 tuần; holding 20% giá vốn/năm; shortage 50% giá vốn/đơn vị; order fee 5/lần. Nhu cầu = lượng bán quan sát, mất doanh số giả định, không có hàng đang vận chuyển ban đầu. So sánh 7 tuần đầy đủ; không dùng tồn kho thực tế tương lai. Holding tính tồn cuối kỳ, không tính chi phí mua hàng, tồn pipeline cuối kỳ chưa đánh giá; chi phí không phải chi phí thực tế. Kịch bản độ nhạy thay lead time, holding, shortage. Kết quả chỉ có ý nghĩa dưới giả định mô phỏng.
- Rủi ro thiếu hàng tính thời điểm tổng dự báo vượt tồn; mức cao trong lead time, trung bình trong lead+review, thấp nếu ngoài ngưỡng (không bảo đảm không thiếu). ROP, Order-up-to theo tổng dự báo và buffer tùy chỉnh. Kho riêng dùng MA 28 ngày tại cửa hàng (không phải ML cấp kho). Chỉ đề xuất trên dữ liệu tồn đã biết; pooled yêu cầu coverage >=80%. Thời điểm đặt hàng là số ngày đến ROP. Giả định không có incoming khi dùng giao diện; đây là công cụ minh họa không dùng cho vận hành thật.
- ABC theo doanh thu ròng dương, ngưỡng 80/95%; hàng chậm = còn tồn và >=30 ngày không bán (không phải tuổi hàng); biến động bất thường = thay đổi ít nhất 5 đơn vị và >=50% giữa 2 kỳ 28 ngày; turnover proxy = giá vốn bán 28 ngày / giá vốn tồn bình quân ghi nhận theo độ dài khoảng hiệu lực. Dữ liệu thiếu có thể làm sai lệch; không khẳng định tỷ lệ luân chuyển thật.
- Nghiệp vụ: snapshot 24/04 làm kho demo riêng. Nhân viên tạo phiếu nhập/xuất/kiểm kê kho phân công; quản lý duyệt/từ chối và điều chuyển; chỉ cập nhật tồn sau duyệt, không cho âm, không duyệt hai lần. Sản phẩm xóa mềm; thương hiệu và ĐVT không có trong dữ liệu gốc, được nhập thủ công. Danh mục lưu trường đơn giản, chưa có CRUD danh mục độc lập. Các phiếu demo không được trộn vào sales/inventory lịch sử hoặc thực nghiệm ML. Giao diện cảnh báo không tự huấn luyện lại khi thay đổi kho; chỉ là tình huống minh họa. Không hỗ trợ thông báo đẩy, đơn đặt hàng thực, ERP hay sản xuất.

## 4. Cấu trúc
- `app.py`: giao diện Streamlit, quản lý/nhân viên
- `src/pipeline.py`: làm sạch, huấn luyện, đánh giá, mô phỏng, SQLite
- `src/policy.py`: dự báo hết hàng, ROP, đặt hàng, mô phỏng
- `src/operations.py`: xác thực và giao dịch kho
- `src/extra_analysis.py`: turnover và phân tích độ nhạy
- `results/`: số liệu CSV + audit JSON
- `models/`: Random Forest và LightGBM đã fit
- `tests/`: 9 kiểm thử lõi
- `teacher_requirements.txt`: yêu cầu của giảng viên nguyên văn
- `PROJECT_STATUS.md`: đối chiếu chức năng và điểm còn thiếu

## 5. Kiểm thử và hạn chế
Đã chạy pipeline từ file ZIP thực tế, 9/9 pytest đạt, py_compile toàn bộ source đạt. Streamlit chưa cài được trong môi trường tạo file (không có gói trong nguồn pip hiện tại), nên **chưa chạy UI thực tế, chưa test trình duyệt / Windows**. Đây là MVP có kết quả thực nghiệm và code, chưa phải phiên bản chốt bảo vệ. Cần chạy trên VSCode, kiểm thử từng luồng và xác nhận yêu cầu với cô. Các mật khẩu demo chỉ cho chạy local; không deploy public. Không có đánh giá VN2 repo hiện tại trong lần này; lấy phạm vi VN2 trước làm định hướng, không tái sử dụng source VN2.
