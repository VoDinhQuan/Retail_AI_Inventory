# Kiểm thử ngày 21/12/2026

Python 3.12.10 trong .venv. pip check không phát hiện phụ thuộc hỏng, compileall app.py src đạt. Streamlit chạy headless 127.0.0.1 cổng 8571, /_stcore/health trả ok, đã dừng. Không chạy lại Chromium.

Pytest đầu gặp WinError 5 trong thư mục tạm mặc định và lỗi BEGIN lồng khi khởi tạo DB bộ nhớ. Đã kết thúc giao dịch khởi tạo, chuyển basetemp về test-artifacts và tắt cache pytest. Sau sửa, 58 ca đạt trong 122,46 giây (test-artifacts/final21.log). AppTest bổ sung dùng session_state để chuyển tab do Tab.select không được hỗ trợ. Chạy riêng test_batch_and_report đạt trong 15,39 giây (batch21b.log). Tổng 59 ca khác nhau. Chưa chạy gộp 59 ca trong một lệnh.

Tái kiểm tra bằng python -m pytest -v -p no:cacheprovider --basetemp=test-artifacts/pytest-new với thư mục tạm mới dành riêng cho pytest. Cần cả hai DB để AppTest chạy. Kiểm thử ghi trên bản sao và SQLite bộ nhớ. Hai database gốc qua integrity_check, không vi phạm khóa ngoại. So sánh SHA-256 trên định nghĩa bảng và từng dòng cuối phiên trùng hai bản sao SQLite Backup API. Không kiểm thử tải đồng thời nhiều người dùng.
