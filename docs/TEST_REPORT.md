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


## Tự động hóa

Lần chạy toàn bộ bằng python -m pytest -v -p no:cacheprovider --basetemp=test-artifacts/auto03 đạt 77 ca trong 165,24 giây. Dùng một đường dẫn tạm mới khi chạy lại. Compileall và pip check đạt. Kết quả riêng trên bản sao thử nghiệm gồm

- Chromium 1440 × 900 kiểm tra kỳ 26/03–24/04/2026, so với 24/02–25/03/2026. Doanh thu giảm 37,4%, lượng bán giảm 34,7%. SKU đầu PROD-100804 có tổng dự báo 7 ngày 32,3. Đổi kỳ sang 14 ngày vẫn giữ PROD-140871 đã chọn, không ghi phiếu.
- AppTest điều chuyển 25 từ nguồn 85 đến kho có 10, ghi nhận 60 và 35 sau duyệt. Kiểm thử hồi quy chặn khi ngưỡng nguồn đổi trước duyệt.
- AppTest phiếu nhập điền 50 khi tồn 10, mục tiêu 60. Kiểm kê thực đếm 8 gợi ý chênh lệch −2. Không tăng số phiếu khi chỉ xem. Kiểm tra hàm tải với nút mô phỏng cho đúng tên nhap_xuat_ton_STR-1006_2026-03-26_2026-04-24.csv và byte CSV theo bảng.
- Băm định nghĩa bảng và từng dòng của hai DB trùng bản SQLite Backup API auto26-demo.db và auto26-retail.db. Không thử tải đồng thời hoặc mọi tổ hợp bộ lọc trên Chromium.

## Giao diện và vận hành ngày 24/12/2026

Đối chiếu với `e59a9da` trên nhánh `ui/focused-inventory`. Môi trường Python 3.12, Streamlit 1.68.0, SQLite và Chromium dùng dữ liệu kiểm thử riêng gồm 16 SKU, 3 kho và 6 cặp chưa biết tồn. Các ca liên quan đến dữ liệu thử nghiệm dùng bản sao hoặc SQLite trong bộ nhớ. Không cập nhật dữ liệu trên máy người dùng, không huấn luyện lại mô hình.

- Pytest đạt 94 ca với lệnh `python -m pytest -q -k "not frozen_skus_selected_only_from_train"`. Ca bị loại cần cơ sở dữ liệu lịch sử dựng từ ZIP gốc để xác minh 100 SKU đã chọn từ Train. Chạy `python -m pytest -q` khi có đủ dữ liệu gốc.
- `scripts/browser_check.py` đạt 42 mục kiểm tra gồm hai vai trò, các trang và thẻ, nghiệp vụ nhập, xuất, kiểm kê, điều chuyển, tìm kiếm, bộ lọc, thực nghiệm, tải CSV và điều hướng bàn phím khi đăng nhập trên màn hình hẹp. Chromium không ghi nhận lỗi trang hoặc lỗi console trong lượt này.
- Kiểm tra riêng trên Chromium ở 1440 × 920 và 390 × 844. Từ Tổng quan mở Lập phiếu tự động, tạo phiếu, mở danh sách chờ và duyệt một phiếu trên bản sao. AppTest kiểm tra chuyển trang và mở thẻ không ghi phiếu, chuyển kho bỏ nội dung nháp cũ, phân trang quay lại trang đầu sau khi lọc.
- Đối chiếu bảng sản phẩm, số dư, cảnh báo theo mã và kho với bản cũ ở phạm vi toàn hệ thống, quản lý một kho và nhân viên một kho. Các số liệu trong mẫu khớp nhau.
- Compileall đạt. Mypy kiểm tra `app.py` cùng 10 mô-đun giao diện với `--follow-imports=silent --ignore-missing-imports` và không báo lỗi.

### Khối lượng hiển thị mặc định

Mỗi trang được mở trước một lần, sau đó chạy lại ba lần bằng Streamlit AppTest. Bảng ghi trung bình thời gian thực thi của ba lần chạy lại, chỉ để tham khảo trên bộ mẫu. Thời gian này không bao gồm trình duyệt, mạng hoặc lượt mở đầu tiên. Chưa đo trên bộ dữ liệu gốc hoặc dưới tải đồng thời.

| Màn hình | Biểu đồ trước | Biểu đồ sau | Trước (ms) | Sau (ms) |
| --- | ---: | ---: | ---: | ---: |
| Tổng quan | 5 | 2 | 293 | 97 |
| Sản phẩm và tồn kho | 1 | 0 | 97 | 48 |
| Giao dịch kho | 0 | 0 | 22 | 22 |
| Dự báo và tối ưu tồn kho | 7 | 1 | 426 | 72 |
| Quản trị | 0 | 0 | 22 | 15 |

Biểu đồ chi tiết, bảng so sánh và báo cáo vẫn truy cập được khi mở đúng thẻ hoặc mục mở rộng. Bộ nhớ đệm chỉ dành cho truy vấn lịch sử. Dữ liệu vận hành được đọc lại khi màn hình chạy lại.

## Thiết kế lại giao diện ngày 25/12/2026

Bản kiểm thử dùng Python 3.12 và Streamlit 1.68.0, chạy trên dữ liệu mẫu tách riêng gồm 48 SKU và 3 kho. Tên sản phẩm và tên danh mục được đặt dài để kiểm tra bố cục. Không thay đổi hai database của người dùng hoặc huấn luyện lại mô hình.

- Pytest đạt 95 ca. Bổ sung kiểm tra tìm kiếm theo mô tả gốc và khôi phục mô tả đầy đủ khi chuyển chế độ bảng. Lệnh chạy là `python -m pytest -q -k "not frozen_skus_selected_only_from_train"`. Một ca xác minh tập SKU huấn luyện cần dữ liệu gốc.
- Chromium đạt 42 mục kiểm tra với hai vai trò, gồm tạo và duyệt phiếu, kiểm kê, xuất, điều chuyển, lọc sản phẩm, xem thực nghiệm và tải CSV. Khi chạy lặp lại, có một lượt chờ quá hạn lúc gửi phiếu nhập trên bản sao thử nghiệm. Đã chỉnh bài kiểm tra để chờ đúng SKU, số lượng dự kiến và trạng thái nút gửi. Lượt cuối đạt 42 mục, không ghi nhận lỗi trang hoặc console.
- Kiểm tra bố cục ở các chiều rộng 390, 960, 1.366 và 1.440 px. Màn hình hẹp dùng cuộn ngang bên trong bảng. Đã đối chiếu vị trí bộ chọn kỳ, nhãn danh mục, các chỉ số, bảng sản phẩm và nút xử lý phiếu.
- Compileall và kiểm tra kiểu ứng dụng cùng 10 mô-đun giao diện bằng mypy đạt. Chưa chạy trên bộ dữ liệu gốc của đồ án hoặc trực tiếp trên Cốc Cốc.
