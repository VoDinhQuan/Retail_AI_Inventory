# Báo cáo nâng cấp theo phase — 08/12/2026

Branch: `graduation/retail-inventory-upgrade`. Đọc README, PROJECT_STATUS, yêu cầu giảng viên và toàn bộ Python source/tests trước chỉnh sửa. Baseline chạy 9/9 pytest. Sao lưu bằng SQLite Backup API và copy models/results vào `backups/20261208_174625`; migration có thêm backup riêng. Không push GitHub trong quá trình này.

## Phase 1 — Audit dữ liệu và Machine Learning

File thay đổi/thêm: `src/pipeline.py`, `src/experiments.py`, `tests/test_upgrade.py`, `docs/DATA_DICTIONARY.md`; artifacts ở `results/graduation_v1/`.

Pipeline kiểm tra bảo vệ database, mô hình và CSV trước khi làm việc. Thực nghiệm mới không ghi vào kết quả cũ hoặc database. Audit đủ 2.326 SKU/40 cửa hàng; giữ nguyên 100 SKU từ Train. Có 1.380 dòng tồn âm, 7.491 giao dịch trả hàng, 8.607 khoảng trống tồn (299.671 ngày-cặp giữa các khoảng), không có overlap hoặc interval đảo chiều. Reason of Return thiếu toàn bộ. Giữ tồn nguồn và cờ âm; không đổi tồn chưa biết thành 0. Từ điển nguồn và audit JSON đã lưu.

Lag 1/7/14/28, mean/std/tỷ lệ ngày có bán 7/14/28, khoảng cách lần bán, thứ/tháng và 9 category lấy từ raw Train. Không dùng metadata catalog demo có thể sửa. Huấn luyện chung các SKU; không thêm thuật toán ngoài MA/RF/LightGBM. RF 100 cây depth 9, LightGBM 120 cây/15 leaves, seed 42; không tìm kiếm siêu tham số. Chốt n_jobs=1 sau khi thấy cảnh báo thư viện khi chạy nhiều thread; các run thăm dò upgrade_v1/v2/v3 được giữ local, không thay baseline.

Daily fit: 18.200 mẫu. Direct 7/14/30 ngày lần lượt 17.600/16.900/15.300 mẫu, origin cuối 22/12, 15/12, 29/11/2025; mọi nhãn kết thúc 28/12/2025. Test kiểm tra thay giá trị tương lai không làm đổi đặc trưng/nhãn Train, kiểm tra feature intermittent và recursive baseline. Kiểm thử tái lập chọn 100 SKU chỉ bằng Train có trong bộ test cuối.

| Phương pháp | WAPE Validation 7 ngày | WAPE Test 7 ngày | RMSE Test 7 ngày |
|---|---:|---:|---:|
| Moving Average recursive | 81,86% | 73,87% | 4,03 |
| RF recursive nâng cấp | 112,37% | 94,06% | 3,55 |
| RF direct | 124,32% | 100,67% | 3,78 |
| LightGBM recursive nâng cấp | 117,95% | 102,60% | 4,26 |
| LightGBM direct | 123,61% | 104,86% | 5,17 |

MA được chọn theo WAPE Validation ở cả 7/14/30 ngày: 81,86/83,54/106,13%. Không tuyên bố ML thắng: RF có RMSE 7 ngày thấp hơn MA, nhưng WAPE cao hơn. Metrics đầy đủ MAE/RMSE/WAPE/Bias, predictions, 8 model artifacts, importance, cấu hình, phiên bản thư viện, source snapshot và hai biểu đồ HTML đã lưu.

Hạn chế: lượng bán là proxy nhu cầu; không quan sát mất doanh số. Test cũ đã được xem trước khi thiết kế nâng cấp, nên toàn bộ kết quả mới là **post-test exploratory**, không phải holdout mới. Chỉ Validation được dùng lựa chọn. Origin cách 7 ngày và horizon dài chồng lấn. Chưa có kiểm chứng ngoài thời gian/bộ dữ liệu hiện có; category mã số có thể mang thứ tự giả và không bảo đảm cải thiện.

## Phase 2 — Chính sách và mô phỏng tồn kho

File: `src/policy.py`, `src/inventory_experiments.py`, `tests/test_upgrade.py`; artifacts `results/inventory_v1/` (recursive gốc), `results/inventory_graduation_v1/` (dự báo nâng cấp).

Giữ Safety Stock, ROP và Order-up-to; bổ sung Min-Max có min/max cố định từ bốn tuần trước Test. Đặt hàng theo inventory position (on-hand + incoming); đơn đặt tuần t đến đầu t+lead. Đã kiểm tra thứ tự nhận → đặt → bán → chi phí, lượng nhận/đặt/thiếu, incoming ban đầu và pipeline cuối kỳ. Không dùng tồn kho thực tương lai.

27/100 SKU đủ điều kiện: có tồn đầu 01/03, vốn dương, coverage ít nhất 80% các cửa hàng bán dương trong 28 ngày trước Test. 67 SKU bị loại theo coverage, 3 chưa biết tồn và 3 vốn không hợp lệ (lý do loại ưu tiên, không cộng các nguyên nhân trùng nhau). Xuất danh sách đủ/không đủ cho toàn bộ 100 SKU.

Chạy tồn đầu giả định 50%/75%/100%, làm tròn xuống theo SKU. Ví dụ kết quả MA recursive trên 27 SKU và bảy tuần đầy đủ:

| Tồn đầu giả định | Chính sách | Total Cost | Fill Rate | Tồn cuối tuần bình quân/SKU |
|---|---|---:|---:|---:|
| 50% | Order-up-to | 1.078,00 | 99,33% | 20,70 |
| 50% | Min-Max | 2.014,14 | 94,74% | 17,81 |
| 75% | Order-up-to | 1.321,70 | 99,43% | 34,81 |
| 75% | Min-Max | 1.482,96 | 98,66% | 33,75 |
| 100% | Order-up-to | 1.824,87 | 99,62% | 52,73 |
| 100% | Min-Max | 2.002,44 | 98,85% | 52,29 |

Mỗi summary có Total/Holding/Shortage/Ordering Cost, Fill Rate, tồn bình quân và terminal incoming. Min-Max không dùng mô hình nên các dòng mô hình lặp cùng kết quả, không phải nhiều thí nghiệm độc lập. Chưa tối ưu chính sách bằng Test; min/max và chi phí giữ cố định.

Test đã chạy: bảo toàn dòng hàng, tổng chi phí thành phần, lead hai tuần, receipt đúng tuần, chặn tham số không hợp lệ, Min-Max và incoming. Các kiểm tra này cùng feature/nghiệp vụ đạt trong đợt 27 pytest ban đầu và bộ cuối.

Hạn chế: mô phỏng tuần, không có ngày thiếu chính xác; partial pooled stock, không giả định coverage 80% là đủ mọi tồn. Chỉ bốn tuần ước lượng safety stock. Chi phí không phải tiền tệ kinh doanh đã xác nhận, không mua hàng/định giá tồn pipeline. Tồn bình quân là trung bình tồn cuối tuần, không phải tích phân tồn liên tục. Kết quả chỉ có ý nghĩa dưới giả định.

## Phase 3 — Database và nghiệp vụ

File: `src/database.py`, `src/bootstrap.py`, `src/operations.py`, `tests/test_upgrade.py`, `run.bat`; database local có backup trước migration.

Chuẩn hóa categories/brands/units/suppliers, CRUD có kiểm tra quyền, cập nhật tên cascade, chặn xóa mục đang dùng; product xóa mềm. Lead Time nhà cung cấp 1–365 ngày, mặc định 7 và có nhãn giả định. FK/NOT NULL/CHECK trên dữ liệu vận hành. `BEGIN IMMEDIATE` bảo vệ duyệt phiếu, chặn xuất âm/duyệt lặp, rollback toàn bộ khi lỗi. Từ chối cũng kiểm tra quyền/trạng thái. Điều chuyển ghi ledger tại cả hai kho, UI tra cứu nguồn hoặc nhận.

Tách `data/demo.db` khỏi `data/retail.db`; attach lịch sử read-only. Sản phẩm demo không làm thay metadata Train. Bổ sung stock_opening/stock_ledger và báo cáo đối soát tồn đầu + nhập − xuất + kiểm kê = tồn cuối; tồn đầu chưa biết giữ NULL. Thêm khởi tạo từ ZIP/CSV không huấn luyện hoặc ghi đè.

Test đã chạy: login/quyền, khóa ngoại, migration lặp không thay dữ liệu, catalog CRUD/cascade, SKU ngừng bán, unknown inventory cần COUNT, transfer nhận chưa biết rollback, rejection/approval lặp, đối soát hai kho và chặn ghi vào lịch sử. `integrity_check=ok`, foreign_key_check không có vi phạm ở hai DB. Đối chiếu backup xác nhận 15 file CSV/JSON/text/model cũ và 7 bảng fact/kết quả lịch sử giữ nguyên.

Hạn chế: FK vật lý tập trung ở demo.db, fact lịch sử cũ vẫn audit tham chiếu; phiếu đơn SKU; không đơn mua thật hoặc incoming vận hành thật. Báo cáo demo toàn kỳ từ migration, chưa lọc khoảng ngày tùy ý. Không có lịch sử phiếu nhập/xuất gốc để tái dựng sổ kho doanh nghiệp.

## Phase 4 — Giao diện

File: `app.py`, `src/ui_common.py`, `src/ui_inventory.py`, `src/ui_analytics.py`, `src/ui_admin.py`, `.streamlit/config.toml`, `tests/test_ui.py`, `scripts/browser_check.py`.

Giao diện nền sáng/sidebar xanh đậm, KPI, Plotly, bảng có nhãn tiếng Việt, tìm kiếm, phạm vi kho và tải CSV. Giữ tám nhóm Quản lý; Nhân viên chỉ năm trang phù hợp. Tách xử lý nghiệp vụ khỏi UI, giữ cấu trúc một tầng src. Cache truy vấn lịch sử và không chia sẻ connection SQLite mutable giữa session.

Gắn mốc lịch sử 25/04/2026 trên dự báo/cảnh báo, phân biệt ML gộp 100 SKU và MA28 cửa hàng. Có so direct/recursive, cảnh báo post-test, kịch bản tồn đầu và eligibility. Lead Time vượt phạm vi dự báo không tạo đề xuất thiếu căn cứ. Sửa form để đổi sản phẩm/danh mục/tài khoản nạp đúng giá trị, không giữ nhầm state từ mục trước.

Đã chạy AppTest qua login và 13 lượt trang của hai role; Chromium đi đủ 8 trang Quản lý/5 trang Nhân viên, bốn mục Quản trị, luồng staff lập phiếu → manager duyệt → tồn và ledger đúng, mobile login và Tab giữa ô tài khoản/mật khẩu. Ảnh ở đường dẫn trong `results/browser_verification.json`. Đã xem ảnh dashboard thực tế. Mọi phép ghi browser chạy trên bản sao demo tạm. Type-check 5 file giao diện đạt.

Kiểm tra accessibility theo skill Streamlit: chart/table có alt, widget có nhãn, tiêu đề trình duyệt mô tả, trạng thái có chữ, dùng native widgets và theme thay CSS nội bộ. Không tuyên bố chứng nhận WCAG; bảng Streamlit còn giới hạn keyboard/screen reader của thư viện. Mobile mới kiểm tra màn hình đăng nhập, chưa chứng nhận mọi trang trên mọi thiết bị/trình duyệt.

## Phase 5 — Kiểm thử tổng thể và chốt

File thay đổi/thêm: README.md, PROJECT_STATUS.md, requirements.txt, requirements-dev.txt, requirements-lock.txt, .gitignore, .gitattributes, run.bat, scripts/verify_clone.py, tests/test_ui.py, tests/test_upgrade.py và các JSON xác minh cuối trong results/.

Workspace cuối: **34 pytest đạt**, không skip; mypy năm file UI đạt, compileall app/src/tests/scripts đạt, pip check đạt. Browser có 20 kiểm tra đạt và không page error. Lần clone sạch tạo virtualenv mới và cài đúng lock, bootstrap từ ZIP cung cấp riêng, từ chối ghi đè khi chạy lại, chạy pytest/type-check và mở Streamlit runtime thành công. Clone được cập nhật tới commit có các test bổ sung để kiểm lại cùng bộ 34 test; commit cụ thể nằm trong clone_verification.json.

Giữ backup trước thay đổi và backup migration. So sánh SHA-256 xác nhận 15 file kết quả/mô hình cũ không đổi; hash từng dòng của bảy bảng fact/kết quả cũ không đổi. SQLite hai DB integrity=ok, không có vi phạm FK. Các artifact mới ở thư mục run riêng; không sửa số liệu cũ để làm đẹp kết quả.

Các bằng chứng kiểm thử cuối và clone sạch được ghi ở `results/final_verification.json`, `results/clone_verification.json`, `results/preservation_verification.json`. Chi tiết trạng thái nghiệm thu ở PROJECT_STATUS.md. Không coi việc viết code hoặc chỉ mở HTTP health là thay thế cho pytest, AppTest và browser.

Không thay đổi teacher_requirements.txt. Nguồn gốc/giấy phép dataset, tiền tệ và sự đồng ý phạm vi từ giảng viên vẫn là các điểm cần xác nhận bên ngoài mã nguồn. Đồ án có thể trình diễn trong phạm vi nêu trên; không gắn nhãn hệ thống doanh nghiệp hoặc mô hình có nhu cầu thực được kiểm chứng.

## Đợt final-polish — Phase 0–9 (08/12/2026)

Phần phía trên là lịch sử đợt nâng cấp eae5fd5, không ghi đè các bằng chứng cũ. Đợt mới theo yêu cầu đã chốt được ghi đầy đủ ở [FINAL_REVIEW](FINAL_REVIEW.md), mỗi phase có kiểm tra, phát hiện, giải pháp, file/test, quyết định và giới hạn.

| Phase | Kết quả và file chính | Kiểm chứng / giới hạn |
|---|---|---|
| 0 — Bảo toàn | Branch final-polish, backup 2 DB và manifest 111 file | Baseline thực chạy 34/34; không mất thay đổi chưa commit |
| 1 — Dataset | reporting.py; raw–DB audit, dictionary_examples, store_coverage | Đúng 410.506 dòng/2.326 SKU/40 store/30 supplier/63.556 cặp; không sinh grid hoặc tồn 0 giả |
| 2 — ML | final_audit.py, ui_analytics.py; backtest nâng cấp theo SKU/strategy | 48 metric/31.200 backtest/9.000 forecast gốc replay khớp; không fit mới; Test vẫn thăm dò |
| 3 — Tồn kho | policy.py, reporting.py, UI cảnh báo/biểu đồ | 9.072 hàng mô phỏng/48 summary/12 sensitivity khớp; 27 SKU giữ nguyên; sửa ROP timing/unknown/inactive |
| 4 — Nghiệp vụ | operations.py, bootstrap.py, source_manifest, ui_admin.py | Active khi duyệt, role service, rollback giữa transfer, external vs internal, chặn ZIP khác |
| 5 — Giao diện | ui_inventory/ui_analytics/ui_common/app | KPI scope, filter, trạng thái dữ liệu, direct backtest; không sửa framework |
| 6 — Tinh gọn | Black 22 Python file, requirements/dev/lock, extra_analysis guard | Không format snapshot, không xóa artifact; phân loại file/cache/log/HTML |
| 7 — QA | test_final_polish.py, test_ui.py, browser/clone scripts | 54 pytest ở workspace và clone sạch; 27 browser checks; mypy/compile/Black/pip đạt |
| 8 — Tài liệu | README/STATUS/dictionary/architecture/guide/FINAL_REVIEW và 15 ảnh | ERD/Use Case/Activity/luồng ML và mô phỏng; kết quả thật, không chức năng giả |
| 9 — Chốt | FINAL_REVIEW, JSON xác minh và commit local | Không Critical/High mở; đủ viết báo cáo trong phạm vi đã chốt, cần giảng viên xác nhận các proxy/giới hạn |

Mọi bảng trong retail.db và demo.db, cùng 111 file được bảo vệ, không đổi. Bằng chứng mới ở results/final_polish; ảnh browser cuối dùng browser_verified.json sau khi sửa điều kiện chờ nội dung. Chưa push/merge/deploy. Các hạn chế không đổi: observed sales, coverage, Test đã xem, giá vốn/tiền tệ/giấy phép nguồn, phiếu đơn SKU và báo cáo demo từ migration.
