# Tự động hóa tại kho và lựa chọn dự báo

Dashboard mặc định 30 ngày kết thúc ở ngày bán cuối. Trang dự báo chỉ yêu cầu SKU và kỳ. Xếp hạng theo dự báo sau khi kiểm tra chuỗi ngày và chọn WAPE Validation. Mô hình và dữ liệu thử nghiệm giữ nguyên. Không tự tạo hoặc duyệt phiếu. Bản này đạt 77 kiểm thử. Xem [quy trình](docs/USER_GUIDE.md#tự-động-hóa-và-cách-trình-diễn), [quy tắc ML](docs/MODEL_EVALUATION.md), [chính sách kho](docs/INVENTORY_POLICY.md) và [kiểm thử](docs/TEST_REPORT.md).

# Cập nhật liên kết và trải nghiệm

Cảnh báo mở phiếu điền sẵn trong Giao dịch kho, cần bấm Tạo phiếu chờ duyệt để ghi. Ngưỡng và lịch sử theo cặp SKU–kho. Tải CSV sản phẩm cùng các cột đang xem. Kỳ lịch sử trên Tổng quan tách khỏi sổ kho UTC. Đọc [hướng dẫn thao tác](docs/USER_GUIDE.md) và [kiểm thử](docs/TEST_REPORT.md). Các phần bên dưới ghi nhận các mốc trước đó.

# Liên kết tồn kho và đề xuất nhập

Đã tích hợp vào Dashboard và Cảnh báo trên nhánh upgrade/smart-inventory. [Hướng dẫn demo](docs/USER_GUIDE.md#quy-trình-bổ-sung-hàng-theo-kho). 63 ca pytest đạt và luồng hai phiên AppTest đạt riêng. Hai bảng bổ sung tạo khi ghi lần đầu là stock_limits (ngưỡng riêng cho SKU và kho) và count_marks (mốc sổ lúc lập kiểm kê). Phiếu kiểm kê cũ không có mốc sổ chỉ đối chiếu số dư nếu có ảnh chụp. Không thay mô hình, tệp thực nghiệm, giao diện chủ đề hoặc sidebar.

# Cập nhật 21/12/2026

Đã chạy review21, alternative21, inventory21, sensitivity21 và EDA. Moving Average vẫn được Validation chọn. 58 ca pytest đạt và một AppTest bổ sung đạt riêng. Không thay cơ sở dữ liệu gốc. Đọc [kế hoạch và việc còn mở](docs/IMPLEMENTATION_PLAN.md), [đối chiếu](docs/REQUIREMENTS_CHECKLIST.md), [thay đổi](docs/CHANGELOG.md) và [kiểm thử](docs/TEST_REPORT.md). Phần dưới là báo cáo cũ, quy tắc ROP và số ca kiểm thử đã được cập nhật ở trên.

---

﻿# Trạng thái đồ án Retail AI Inventory

Cập nhật 08/12/2026 — branch `graduation/final-polish`. Đã rà soát Phase 0–9 trong phạm vi cố định. Xem [FINAL_REVIEW](docs/FINAL_REVIEW.md) để có audit, lỗi đã sửa, đối chiếu từng mã giảng viên, điểm tự đánh giá, ảnh và điều kiện chuyển sang báo cáo. Đây không phải xác nhận nghiệm thu học thuật hoặc hệ thống đã triển khai doanh nghiệp.

## Kết quả xác minh

**Bổ sung UI/UX ngày 08/12/2026:** nhánh local `ui/enterprise-final-redesign` kế thừa `e182125`, chỉ nâng cấp trình bày. 54 pytest gốc đạt; browser trước/sau mỗi bản 39 lượt trang ở ba độ phân giải; workflow hai Actor 27/27 đạt. Giữ nguyên SHA-256 của 138 file được bảo vệ và 57 biểu thức widget key gốc. Xem [UI_REDESIGN](docs/UI_REDESIGN.md) để có phạm vi, ảnh trước–sau và bằng chứng. Các kết quả nghiệp vụ/nghiên cứu và giới hạn bên dưới vẫn thuộc phiên bản chốt; không push/merge tự động.

- **54 pytest đạt**, không skip trong workspace và clone sạch có đầy đủ dữ liệu local.
- AppTest kiểm tra đăng nhập, quyền và 8 trang Quản lý/5 trang Nhân viên; thêm kiểm tra danh mục, state form, bộ dự báo nâng cấp và ba kịch bản mô phỏng.
- Chromium chạy **27 kiểm tra**, gồm 13 lượt trang, bốn mục Quản trị, nhập/duyệt, COUNT, xuất hết tồn, điều chuyển, đổi scope/tìm kiếm/Direct 14 ngày/supplier và tải CSV; không có page/console error. Phép ghi dùng bản sao demo tạm. Ảnh cuối đã chờ đủ nội dung tại docs/screenshots.
- mypy kiểm tra năm file giao diện đạt; compileall app/src/tests/scripts đạt; pip check không có phụ thuộc hỏng.
- Clone local sạch của branch nâng cấp: tạo virtualenv mới, cài requirements-lock, bootstrap từ ZIP riêng, từ chối ghi đè, pytest/type-check và mở runtime Streamlit thành công. Commit và kết quả cụ thể nằm trong clone_verification.json; không giả định clone GitHub có sẵn ZIP/database.
- SQLite hai database integrity_check=ok, foreign_key_check không có vi phạm. **111 file** trong manifest Phase 0 và **mọi bảng của hai DB** giữ nguyên so với backup. Không fit thêm mô hình, không thay kết quả cũ.

Bằng chứng hiện tại ở `results/final_polish/`: verification.json, browser_verified.json, clone_verification.json, preservation.json, data_audit.json, ml_audit.json, inventory_audit.json. Bằng chứng bản trước ở results/ vẫn được giữ để truy vết; không dùng con số 34/20 của bản trước làm kết quả hiện tại.

## Đối chiếu yêu cầu

| Yêu cầu | Triển khai / phạm vi đã kiểm tra |
|---|---|
| AI1 / M11 / M12 | Giữ 100 SKU Train, ba phương pháp, 7/14/30 ngày, chart actual/forecast, MAE/RMSE/WAPE/Bias; so direct/recursive và lưu mô hình/cấu hình/biểu đồ |
| Chống leakage | Feature trước origin, nhãn direct kết thúc trong Train; không refit bằng Test; test thay tương lai không làm đổi Train; tái lập lựa chọn SKU từ Train |
| Minh bạch Test | Đánh dấu mọi nâng cấp sau khi Test cũ đã được quan sát; chọn bằng Validation; không tuyên bố holdout mới |
| AI2 / M14 / S09 | Quy tắc rủi ro, thời điểm thiếu theo cumulative forecast; dữ liệu chưa đủ được ghi rõ. Không có classifier stockout thật hoặc push notification |
| AI3 / M13 / S10 | Safety Stock, ROP, Order-up-to, ngày đặt theo ROP, incoming trong công thức/mô phỏng; nhà cung cấp có Lead Time giả định. UI không có đơn mua thật |
| AI4 | ABC, chậm bán, bất thường và turnover proxy; không tuyên bố tuổi hàng hoặc vòng quay chính xác |
| Min-Max và sensitivity | Hai chính sách; tồn đầu giả định 50/75/100%; đủ sáu chỉ tiêu chi phí/fill/tồn; 27/100 SKU đủ điều kiện, lý do loại minh bạch |
| M01 / S01 | PBKDF2, hai role, kiểm tra role/kho tại nghiệp vụ và giao diện |
| M02 / S02 | Dashboard doanh thu/bán/profit/margin, SKU/kho đúng phạm vi, tồn demo và số cảnh báo; trang riêng có chi tiết |
| M03 / S03 | Thêm/sửa/tìm/xóa mềm sản phẩm; Nhân viên chỉ tra cứu |
| M04 | CRUD nhóm, brand, ĐVT; rename cascade, chặn xóa mục được dùng, có ngừng hoạt động |
| Nhà cung cấp | CRUD và Lead Time giả định 1–365 ngày; vượt phạm vi dự báo thì không tạo đề xuất thiếu căn cứ |
| M06 | Service kiểm quyền/active; tạo/sửa role/kho/mật khẩu; test đổi role/khóa đang đăng nhập; không tự khóa/hạ quyền |
| M07 / S06 / S07 | Kiểm kê COUNT số thực tế qua phiếu duyệt; tồn chưa biết giữ NULL đến khi đếm |
| M08 / S04 | Phiếu nhập pending/approved/rejected; pending chưa làm thay đổi tồn |
| M09 / S05 | Xuất/điều chuyển, kiểm active lại khi duyệt, không âm/lặp, rollback lỗi sau cập nhật; ledger cả hai kho |
| M15 / S08 | Doanh thu/bán/trả hàng, nhập–xuất–tồn từ mốc migration, đối soát và CSV; không có chứng từ kho gốc |
| Toàn vẹn / tách dữ liệu | FK/CHECK trong demo.db; lịch sử retail.db attach read-only; metadata Train lấy raw, không lấy catalog demo |
| Giao diện | Tám nhóm Quản lý, năm nhóm Nhân viên; module UI một tầng; tiếng Việt, Plotly, KPI, nhãn rõ lịch sử/gộp/cửa hàng |
| Tài liệu | README, requirements/lock, Data Dictionary, ERD, Use Case, hướng dẫn sử dụng/bảo vệ và báo cáo từng phase |

## Kết luận thực nghiệm

Moving Average vẫn được chọn bằng WAPE Validation cho cả ba horizon. WAPE Validation 7/14/30 ngày: 81,86/83,54/106,13%; Test mô tả: 73,87/68,49/74,08%. RF có RMSE 7 ngày thấp hơn MA nhưng WAPE cao hơn. Direct cải thiện một số horizon so với recursive của cùng ML nhưng không thắng MA theo tiêu chí chọn.

Trong 100 SKU, 27 SKU đủ mô phỏng, 67 không đạt coverage, 3 chưa biết tồn và 3 thiếu vốn dương (lý do ưu tiên). Báo cáo cả Order-up-to/Min-Max trên dự báo gốc và nâng cấp, không lựa chọn tham số theo chi phí Test. Chi phí chỉ dưới giả định, không phải chi phí doanh nghiệp thực tế.

## Giới hạn còn lại

- Nguồn gốc/giấy phép/tiền tệ dataset chưa xác minh; ZIP/database không được đưa vào Git. Cần cung cấp ZIP riêng khi cài clone mới.
- Dự báo lượng bán quan sát, không quan sát nhu cầu mất do hết hàng. ML gộp chỉ 100 SKU, cửa hàng dùng MA28. Dự báo lịch sử từ 25/04/2026, không phải dự báo theo ngày hiện tại.
- Test đã được xem; chưa có holdout thời gian mới. Sai số cao, không đảm bảo ML có lợi hơn baseline.
- Mô phỏng theo tuần, chỉ bốn tuần tính std; coverage ≥80% chưa phải tồn toàn bộ. Không mua hàng, backorder hoặc định giá pipeline cuối kỳ; tồn bình quân là tồn cuối tuần bình quân.
- Phiếu đơn SKU; báo cáo demo từ mốc migration, chưa lọc khoảng ngày tùy ý. FK vật lý tập trung ở demo, fact lịch sử cũ audit tham chiếu. Không ERP/đơn mua thật/thông báo đẩy/lô/hạn sử dụng.
- Kiểm tra browser trên Chromium desktop và login mobile; chưa kiểm thử mọi trang trên mọi trình duyệt/thiết bị, không chứng nhận WCAG.
- Thay đổi nằm trong branch và commit local; chưa push/deploy. Phạm vi và kết quả vẫn cần giảng viên xác nhận khi nghiệm thu.

Trong phạm vi này không còn lỗi Critical/High được phát hiện chưa xử lý. Các phần proxy/hạn chế dữ liệu được phân loại riêng trong FINAL_REVIEW, không tuyên bố có stockout thực hoặc lịch sử chứng từ nguồn mà dataset không cung cấp.
