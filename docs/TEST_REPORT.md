# Kiểm thử ngày 21/12/2026

Python 3.12.10 trong .venv. pip check không phát hiện phụ thuộc hỏng, compileall app.py src đạt. Streamlit chạy headless 127.0.0.1 cổng 8571, /_stcore/health trả ok, đã dừng. Không chạy lại Chromium.

Pytest đầu gặp WinError 5 trong thư mục tạm mặc định và lỗi BEGIN lồng khi khởi tạo DB bộ nhớ. Đã kết thúc giao dịch khởi tạo, chuyển basetemp về test-artifacts và tắt cache pytest. Sau sửa, 58 ca đạt trong 122,46 giây (test-artifacts/final21.log). AppTest bổ sung dùng session_state để chuyển tab do Tab.select không được hỗ trợ. Chạy riêng test_batch_and_report đạt trong 15,39 giây (batch21b.log). Tổng 59 ca khác nhau. Chưa chạy gộp 59 ca trong một lệnh.

Tái kiểm tra bằng python -m pytest -v -p no:cacheprovider --basetemp=test-artifacts/pytest-new với thư mục tạm mới dành riêng cho pytest. Cần cả hai DB để AppTest chạy. Kiểm thử ghi trên bản sao và SQLite bộ nhớ. Hai database gốc qua integrity_check, không vi phạm khóa ngoại. So sánh SHA-256 trên định nghĩa bảng và từng dòng cuối phiên trùng hai bản sao SQLite Backup API. Không kiểm thử tải đồng thời nhiều người dùng.


## Liên kết kho trên upgrade/smart-inventory

63 passed trong 113,54 giây bằng pytest -v -p no:cacheprovider --basetemp=test-artifacts/smart3. Dùng tên thư mục tạm mới khi chạy lại. Đã kiểm tra đề nghị một phần, chặn trùng, từ chối, xác nhận nhận hàng, quyền, nguồn điều chuyển, SKU thiếu dữ liệu, kiểm kê khi số dư đã thay đổi rồi trở lại giá trị cũ. AppTest hai phiên chạy riêng trên bản sao cho STR-1006 và PROD-100043, đọc SQLite 50 → 50 → 10 → 10 → 60. Sổ ghi OUT 40 và IN 50. Không có vi phạm khóa ngoại trên bản demo. Băm định nghĩa bảng và dữ liệu của hai DB gốc khớp backup smart_demo.db và smart_retail.db. Chưa kiểm thử trình duyệt thật hoặc tải đồng thời.


## Bản liên kết phiếu và bộ lọc

Lượt pytest cuối với -v -p no:cacheprovider và thư mục tạm riêng ghi nhận **66 passed in 132.24s (0:02:12)**. Lượt trước có hai lỗi do thay chữ ký page_header khi AppTest đã nạp module cũ. Đã chạy lại toàn bộ trong tiến trình mới. Compileall app.py src tests đạt.

- AppTest hai phiên trên bản sao thử nghiệm kiểm tra số dư 50, lập xuất vẫn 50, duyệt còn 10, mở bản nháp và gửi phiếu đều giữ 10, xác nhận duyệt nhập đạt 60.
- Chromium 1366 × 850 kiểm tra nhân viên mở phiếu từ Dashboard, sửa soạn phiếu điền sẵn 50, gửi duyệt, lọc một SKU và tải CSV 1 dòng 12 cột. Đã đối chiếu SKU, lượng chờ 50 và mã tự điền khi chuyển sang kiểm kê. Chưa kiểm tra mọi tổ hợp bộ lọc trên trình duyệt thật.
- Bản sao SQLite Backup API backups/linked_demo.db và backups/linked_retail.db khớp định nghĩa bảng và dữ liệu gốc khi đối chiếu bằng SHA-256. Không huấn luyện lại ML.
