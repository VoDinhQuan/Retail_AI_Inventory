# Rà soát phiên bản cuối

## Phase 0 — Bảo toàn và audit ban đầu

- Nguồn: branch graduation/retail-inventory-upgrade, commit eae5fd5807bd3f6caa61e221ac5e2e8f21b78bea, working tree sạch.
- Đích: graduation/final-polish; repository đã chuyển sang C:/Users/admin/Documents/Retail_AI_Inventory.
- Đã đọc source, tests, scripts, README, PROJECT_STATUS, teacher_requirements và docs.
- Backup SQLite: backups/final_polish_20261208_185204; manifest SHA-256 111 file (ZIP, yêu cầu giảng viên, mô hình và kết quả).
- Baseline thực chạy: 34 pytest đạt, không skip, 16,71 giây.

| ID | Mức | Vấn đề ban đầu | Hướng xử lý |
|---|---|---|---|
| F01 | High | Cửa hàng hiển thị mọi SKU toàn hệ thống dù chưa từng ghi nhận | Universe SKU–store từ cặp thực và tồn demo, phân biệt không biết/chưa từng ghi nhận |
| F02 | High | Cảnh báo bỏ qua hàng tồn không bán gần đây, bỏ SKU ngoài dự báo mà không giải thích | Hiển thị đủ universe, trạng thái dữ liệu và chậm bán riêng |
| F03 | High | SKU ngừng kinh doanh vẫn có thể được đề xuất/duyệt phiếu đã tạo | Kiểm tra active khi duyệt; không đặt thêm SKU inactive |
| F04 | High | Bootstrap có thể ghép ZIP khác với kết quả cũ | Kiểm SHA-256 ZIP và artifact trước mọi thao tác tạo DB |
| F05 | High | Nhập/ra trong báo cáo gồm điều chuyển, dễ bị hiểu là nhập mới toàn hệ thống | Tách nhập/xuất ngoài và điều chuyển, giữ phương trình đối soát |
| F06 | Medium | Slider Lead Time giữ giá trị nhà cung cấp trước | Đồng bộ state khi nhà cung cấp/lead cấu hình đổi |
| F07 | Medium | Trang nâng cấp vẫn dùng forecast tổng ở đầu trang từ kết quả gốc | Nguồn/strategy nhất quán; backtest nâng cấp theo SKU, không phân rã direct thành ngày |
| F08 | Medium | Dashboard thiếu số SKU/kho theo scope, gross profit/margin và chỉ báo xử lý | KPI cùng nguồn định nghĩa với báo cáo |
| F09 | Medium | Chưa kiểm lại mọi metric/prediction từ mô hình và mọi hàng mô phỏng | Audit replay read-only, không fit/tối ưu thêm |
| F10 | Medium | Quản lý tài khoản kiểm quyền chủ yếu tại UI | Service kiểm quyền và tài khoản còn hoạt động |
| F11 | Medium | Nhánh/path verification script cũ, file bằng chứng bị ghi đè khi chạy lại | Chạy đúng branch và output mới, giữ bằng chứng cũ |
| F12 | Low | Source nhiều câu lệnh trên dòng, HTML lớn và tài liệu cũ | Format source đang chạy; giữ snapshot/artifact; phân loại lưu trữ |

Chưa ghi nhận lỗi Critical sau audit ban đầu. Không đồng nghĩa đã nghiệm thu; các phát hiện cần kiểm thử sau sửa. Không mở rộng mô hình, không thay dataset hoặc kết quả nghiên cứu cũ.

## Phase 1 — Dataset và chỉ số kinh doanh

Đọc trực tiếp ZIP và đối chiếu SQLite: 125.751 sales + 284.755 inventory = 410.506 dòng; 2.326 SKU, 40 cửa hàng, 30 supplier, 63.556 cặp. Lượng bán/trả/bán ròng/doanh thu/giá vốn và cột tồn khớp nguồn–DB. Kiểm khoảng tồn không chồng lấn hoặc đảo chiều; raw âm và khoảng trống được giữ. Return có qty, revenue và COGS âm nhất quán, không có return revenue dương hoặc non-return revenue âm. Không sửa dữ liệu nguồn.

Mỗi cửa hàng có universe riêng. Ví dụ STR-1006 có 2.068 SKU từng ghi nhận, không phải 2.326: 1.812 SKU có bán, 1.978 có tồn lịch sử, 576 có snapshot cuối kỳ (123 snapshot bằng 0); 1.492 chưa có snapshot ngày 24/04. Các số này là dữ liệu lịch sử, không tự áp vào cặp chưa từng có hoặc trạng thái demo sau nghiệp vụ.

Sửa F01/F08: `src/reporting.py` dùng union cặp đã ghi nhận và tồn demo; chỉ toàn hệ thống mới hiện SKU demo chưa gắn kho. Chỉ số kinh doanh dùng cùng dữ liệu/scope với báo cáo; không cộng tồn qua nhiều ngày. Tồn giá trị chỉ trên phần có giá vốn và báo riêng phần thiếu vốn. Hai kiểm thử đầu về universe và tổng kinh doanh đạt; mở rộng kiểm thử sau đó ở Phase 7.

Artifact mới: results/final_polish/data_audit.json, dictionary_examples.csv, store_coverage.csv, business_sign_audit.json. Data Dictionary giữ giải thích trường và bổ sung ví dụ/kiểu/cách xử lý. Hạn chế: nguồn gốc/tiền tệ/quyền phân phối chưa rõ; khoảng trống giữa interval không đại diện toàn bộ ngày thiếu của tích SKU×store.

## Phase 2 — Machine Learning

Không fit hoặc tối ưu thêm. Audit chọn lại 100 SKU bằng Train, tính lại **48 dòng metrics**, phát lại **31.200 dòng backtest** của cả hai bộ và **9.000 giá trị forecast ngày gốc** bằng model đã lưu. Tất cả khớp trong sai số số học 1e-8 hoặc chặt hơn. Validation selection đúng WAPE tối thiểu theo horizon. Mô hình đọc lên để predict, không dump lại file.

Kiểm thay phần sau Train thành 999999 không làm đổi feature/target Train ở H=1/7/14/30; source/evaluation slicing chỉ sử dụng lịch sử trước origin. Các nhãn direct kết thúc trong Train; recursive nối prediction, không actual tương lai. Không dùng Test để chọn SKU/siêu tham số/model. Test vốn đã được xem; giữ nhãn thăm dò, không tuyên bố holdout mới.

Sửa F07: trang nâng cấp dùng đúng backtest theo SKU/model/strategy/split/horizon, tổng và biểu đồ cùng nguồn. Direct giữ tổng horizon, không chia thành ngày. Biểu đồ lịch sử theo ngày tách khỏi tổng backtest để không trộn đơn vị. Kiểm thử AppTest trang dự báo và ba horizon đã chạy đạt.

### Vì sao ML chưa thắng MA

| Giai đoạn | Tỷ lệ SKU-ngày bán 0 | Lượng bán/ngày bình quân |
|---|---:|---:|
| Train | 61,89% | 0,694 |
| Validation | 75,63% | 0,376 |
| Test | 79,70% | 0,354 |

Số đo chỉ ra bán gián đoạn và phân phối giảm từ Train sang Validation/Test. Các ML có Bias dương, trong khi MA7 thích ứng với lịch sử ngắn gần origin. Recursive có thể duy trì sai số qua các bước; direct giảm hiện tượng đó ở một số horizon nhưng không giải quyết toàn bộ shift. Feature category mã số, thiếu dữ liệu khuyến mãi/giá thay đổi/tồn đầy đủ và chuỗi ngắn có thể giới hạn ML. Đây là giải thích có căn cứ mô tả, chưa phải chứng minh nhân quả. Không thử hàng loạt để thắng Test.

Artifact: results/final_polish/ml_audit.json; scripts/final_audit.py. Mô hình/metrics/predictions/config/snapshot cũ giữ nguyên.

## Phase 3 — Chính sách và mô phỏng

Audit **9.072 hàng mô phỏng**, **48 dòng summary** của hai bộ và tính lại **12 dòng sensitivity** gốc: bảo toàn opening−filled=ending, demand=filled+shortage, receipt tuần t=order tuần t−1, chi phí thành phần, fill rate, tồn bình quân và terminal incoming đều khớp. Không đổi ngưỡng chọn **27 SKU** hay số liệu/chi phí nghiên cứu.

Sửa F02/F03/F06: cảnh báo có đủ hàng chậm, tồn 0, chưa biết, thiếu dự báo, inactive và ngoài phạm vi bảo vệ; không gán các trường hợp thiếu dữ liệu thành rủi ro thấp. Slider gắn supplier và lead cấu hình. Lượng bù mục tiêu và đặt tại ROP được tách: chưa chạm ROP thì order=0, trường thiếu dữ liệu giữ NULL. UI giữ thời điểm tính từ mốc lịch sử, không sinh đơn mua thật.

File: reporting.py, policy.py, ui_analytics.py, test_final_polish.py/test_ui.py. Kiểm thử alert retention, ROP timing, lead vượt horizon, đơn vị tuần/ngày và các bất biến mô phỏng đạt. Hạn chế không đổi: proxy nhu cầu, 27 SKU/coverage chưa đầy đủ, bốn tuần ước lượng std, không purchase cost/terminal valuation, không ngày stockout thực tế.

## Phase 4 — Database và nghiệp vụ

Sửa F03/F04/F05/F10: kiểm SKU active lại khi duyệt trong transaction khóa; save_user kiểm manager/active tại service; bootstrap/experiments xác thực ZIP/CSV trước tạo output; báo cáo tách external_received/issued với transfer_received/issued, giữ tổng vào/ra để đối soát từng kho. Không thay đổi schema hoặc bản ghi DB hiện tại vì sửa này chỉ cần service/query.

Đã kiểm xuất đúng toàn bộ tồn, nhập, COUNT tăng/giảm, inactive sau pending, số âm/0/lẻ/NaN/Inf/string/bool, đổi quyền/khóa tài khoản, chặn kho khác, từ chối phiếu đã duyệt và rollback lỗi chèn tại ledger sau khi kho nhận đã cập nhật. Hai chân điều chuyển cùng commit hoặc cùng rollback. Báo cáo không cộng điều chuyển thành mua mới toàn hệ thống. Bộ 17 regression nghiệp vụ mới đạt; kết quả đầy đủ cuối ở Phase 7.

Hạn chế có chủ ý: báo cáo từ migration, chưa có lịch sử trước mốc để lọc khoảng ngày bất kỳ đáng tin cậy; không thêm date filter chỉ để hiển thị sai tồn đầu/cuối. Fact lịch sử audit tham chiếu, FK vật lý vận hành vẫn giữ như bản trước.

## Phase 5 — Giao diện

Giữ tám nhóm và thiết kế navy/nền sáng. Dashboard bổ sung SKU/kho đúng scope, trả/bán ròng, COGS/profit/margin, cặp tồn 0, nguy cơ/dư mục tiêu và cảnh báo thiếu dữ liệu; chart danh mục theo scope. Sản phẩm có tìm kiếm và lọc division/category/stock/active; mở rộng lịch sử/snapshot và phân tích ABC/chậm/bất thường/turnover. Phiếu có lọc trạng thái/loại. Cảnh báo có risk/status/reason. Dự báo có backtest nâng cấp. Mô phỏng có thành phần chi phí, đường tồn và sensitivity đã lưu.

Tất cả dựa trên dữ liệu thật đã có, không lấp chỗ trống bằng dữ liệu giả. Table/chart có nhãn/alt; dùng native theme/widget. AppTest qua các trang, bộ lọc rỗng, đổi supplier/config lead và thay role/disable đang đăng nhập đạt. Tổng bộ test ở checkpoint sau tích hợp: **51**, sau bổ sung UI/guard: **54** đạt. Chưa coi AppTest là xác nhận mọi hành vi browser; kiểm tra browser riêng ở Phase 7.

## Phase 6 — Source và file

Black định dạng source đang chạy, tests và scripts; không format source_snapshot.py trong results. Thêm docstring transaction và đơn vị chính sách. Loại import không dùng tại các module chỉnh sửa, gom business scope/alert vào một module reporting.py cùng tầng src. Không thêm framework, model hoặc tầng kiến trúc.

| Phân loại | File/thư mục | Quyết định |
|---|---|---|
| Bắt buộc giữ | source, tests, docs, hai DB, ZIP, models, results gốc/graduation/inventory, source snapshots, manifest | Giữ; DB/ZIP/backup không đưa Git |
| Có thể lưu trữ riêng | backups, results/upgrade_v1/v2/v3, inventory_v2, ảnh/log các lần thử | Giữ local/đã gitignore; không xóa kết quả kém |
| Có thể tái tạo | Biểu đồ HTML chứa Plotly khoảng 5 MB/file, cache, môi trường .venv | Giữ HTML để xem offline và tái lập; không đổi fingerprint artifact cũ |
| Có thể loại bỏ an toàn | __pycache__, .pytest_cache, .mypy_cache, log thử sau khi không chạy tiến trình | Chỉ phân loại, chưa xóa trong đợt này |

Dung lượng audit: results khoảng 126,2 MB gồm cả các run local không track; backup khoảng 221 MB; test-artifacts tăng theo các lượt browser và clone. Không di chuyển/xóa tùy tiện để đạt con số dung lượng đẹp. F12 đóng trong phạm vi code rõ hơn và phân loại file, không cam kết xóa sạch mọi file sinh ra.

## Phase 7 — Kiểm thử tổng thể

**54 pytest đạt**, không skip trong môi trường dữ liệu đầy đủ; 90,31 giây. Bộ cũ được giữ nguyên các assertion, bổ sung regression cho lỗi đã sửa. mypy 5 file UI đạt; compileall app/src/tests/scripts đạt; Black check 22 file đạt; pip check không có phụ thuộc hỏng.

Chromium xác minh **27 kiểm tra**, gồm 13 lượt trang của hai actor, bốn mục Quản trị, nhập–duyệt, COUNT, xuất hết tồn, điều chuyển hai kho, scope/tìm kiếm, chọn RF/direct/14 ngày, đổi nhà cung cấp, tải CSV và login mobile/Tab. Không có page error hoặc console error. Chỉ bản sao demo tạm bị ghi; lịch sử attach read-only. Report CSV được trình duyệt tải thực sự, không chỉ kiểm tra nút tồn tại.

Audit phát hiện thêm F13 (Medium, công cụ QA): ảnh Tổng quan có thể chụp quá sớm khi chỉ chờ heading. Đã sửa browser script để đợi nội dung cuối trang, chờ trạng thái phiếu thật thay đổi và chụp toàn nội dung scroll container. Bằng chứng ảnh được nghiệm lại là **results/final_polish/browser_verified.json**, không dùng lượt browser_verification.json đầu để xác nhận ảnh cuối. Hai lượt này đều được giữ để truy vết. Những lỗi timeout chọn option/rerun trong các lần thử script đã được sửa ở script, không sửa nghiệp vụ để né kiểm tra.

Ảnh 8 trang Quản lý, 5 trang Nhân viên và hai ảnh backtest/report nằm ở docs/screenshots. Đã mở xem ảnh Tổng quan và Cảnh báo sau khi tải đủ: KPI, bảng và chart hiện đúng. Chưa chứng nhận mọi luồng trên mọi browser/mobile; màn hình nhỏ chỉ kiểm login.

Đối chiếu manifest Phase 0: **111 file quan trọng không đổi**; **mọi bảng trong cả hai DB không đổi** so với backup. Hai DB integrity_check=ok, foreign_key_check không có vi phạm. Tất cả phép thử ghi chỉ tác động DB disposable. Chi tiết preservation.json trong results/final_polish.

Clone sạch được kiểm trên branch final-polish và virtualenv mới, dùng ZIP riêng có fingerprint đúng. Kết quả cài, bootstrap, chặn ghi đè, pytest, type-check và runtime Streamlit được ghi trong clone_verification.json. Không dùng .venv hoặc database đã có của workspace để giả lập cài mới.

## Phase 8 — Tài liệu và hình ảnh

Cập nhật README, PROJECT_STATUS, ARCHITECTURE, DATA_DICTIONARY, PHASE_REPORT, USER_GUIDE, requirements/dev/lock và run.bat; giữ nguyên teacher_requirements.txt. Activity duyệt phiếu, luồng dữ liệu/ML/mô phỏng bổ sung trong ARCHITECTURE.md; ERD và Use Case giữ và đối chiếu với schema thật. README dùng branch mới, ZIP riêng, hash nguồn, hai database, lệnh audit read-only và giới hạn triển khai.

| Nhóm chức năng | Ảnh Quản lý | Ảnh Nhân viên |
|---|---|---|
| Tổng quan | [manager_1](screenshots/manager_1.png) | [staff_1](screenshots/staff_1.png) |
| Sản phẩm và tồn | [manager_2](screenshots/manager_2.png) | [staff_2](screenshots/staff_2.png) |
| Nhập–xuất–kiểm kê | [manager_3](screenshots/manager_3.png) | [staff_3](screenshots/staff_3.png) |
| Dự báo | [manager_4](screenshots/manager_4.png), [Direct backtest](screenshots/direct_backtest.png) | Không cấp quyền ML gộp |
| Cảnh báo | [manager_5](screenshots/manager_5.png) | [staff_4](screenshots/staff_4.png) |
| Thực nghiệm | [manager_6](screenshots/manager_6.png) | Không cấp quyền |
| Báo cáo | [manager_7](screenshots/manager_7.png), [sau nghiệp vụ thử](screenshots/receipt_report.png) | [staff_5](screenshots/staff_5.png) |
| Quản trị | [manager_8](screenshots/manager_8.png) | Không cấp quyền |

Tài liệu nghiên cứu dùng metrics gốc đã kiểm lại, không thay bảng kết quả bằng lượt có điểm tốt hơn. Ảnh nghiệp vụ thử có thể có tồn khác demo gốc vì được chụp trên DB thử có các phiếu kiểm thử, đã gắn rõ nguồn.

## Phase 9 — Đối chiếu giảng viên và nghiệm thu

### Bảng truy vết yêu cầu

| Mã | Nội dung / chức năng triển khai | File source | Kiểm chứng | Trạng thái | Hạn chế |
|---|---|---|---|---|---|
| AI1, M11 | Dự báo SKU 7/14/30 ngày, daily gốc, direct/recursive nâng cấp | pipeline.py, experiments.py, ui_analytics.py | ml_audit, test_new_forecast_and_inventory_results, browser Direct | Hoàn thành và đã kiểm thử | 100 SKU gộp, không toàn bộ 2.326 SKU/cửa hàng |
| M12 | MAE/RMSE/WAPE/Bias, chart actual/forecast, so model | ui_analytics.py, pipeline.metrics | 48 metric tính lại, 31.200 backtest replay | Hoàn thành và đã kiểm thử | Test đã được xem, không holdout mới |
| AI2 | Ngày stockout thực và nhu cầu tiềm ẩn | policy.py, reporting.py | Kiểm rule trên đường dự báo | Không thể thực hiện chính xác do giới hạn dataset | Không có lost-sales/stockout labels đầy đủ; chỉ dự kiến theo forecast |
| M14 | Cảnh báo nguy cơ, tồn thấp/dư, thiếu dữ liệu/inactive | reporting.py, ui_analytics.py | test_alerts_retain_slow_unknown_and_inactive, browser supplier | Hoàn thành và đã kiểm thử | Quy tắc, không classifier/push |
| AI3, M13 | Safety Stock/ROP/Order-up-to/Min-Max, ngày/lượng đặt | policy.py, inventory_experiments.py | test_recommendation_waits_for_rop, inventory_audit, test_minmax_and_initial_pipeline | Hoàn thành và đã kiểm thử | Lead/cost giả định; chỉ 27 SKU mô phỏng |
| AI4 | ABC, chậm bán, bất thường, turnover | pipeline.py, extra_analysis.py, ui_inventory.py | Audit nguồn, browser sản phẩm, chỉ số đã lưu | Hoàn thành một phần | Chậm bán không phải tuổi lô; turnover trên phần tồn ghi nhận |
| M01, S01 | Login/logout, hai role | operations.py, app.py | test_login, test_invalid_login, browser hai actor | Hoàn thành và đã kiểm thử | Local demo, không vận hành public |
| M02, S02 | Dashboard đúng scope và KPI thống nhất | reporting.py, ui_inventory.py | test_dashboard_totals_reconcile_monthly, scope browser | Hoàn thành và đã kiểm thử | Chia rõ lịch sử và demo; cảnh báo chỉ phần đủ dữ liệu |
| M03, S03 | CRUD/xóa mềm, tìm kiếm và tra cứu | operations.py, ui_admin.py, ui_inventory.py | test_product_role_and_references, catalog/editor UI, browser tìm SKU | Hoàn thành và đã kiểm thử | SKU mới không tự có lịch sử hoặc forecast |
| M04 | Nhóm/brand/ĐVT CRUD | operations.py, ui_admin.py | test_catalog_crud_and_cascade, test_catalog_crud_and_product_editor_selection | Hoàn thành và đã kiểm thử | Mục đang dùng chỉ ngừng hoạt động |
| M06 | Tạo/sửa quyền/kho/active/password | operations.save_user, ui_admin.py | test_account_service_rechecks_active_role, test_role_change_and_disabled_account_during_session | Hoàn thành và đã kiểm thử | Kiểm lại quyền khi tương tác/rerun, không thu hồi ảnh đã xem |
| M07 | Theo dõi tồn theo sản phẩm/kho | reporting.py, database.py | test_store_universe_does_not_invent_pairs, browser scope | Hoàn thành và đã kiểm thử | Cặp chưa biết giữ NULL; không sinh grid |
| S06, S07 | COUNT tồn thực tế, kể cả chưa biết | operations.py, ui_inventory.py | test_unknown_stock_count_remains_unknown_opening, test_count_up_down_and_exact_full_issue, browser COUNT | Hoàn thành và đã kiểm thử | Không có tồn đầu tin cậy trước COUNT ở kho chưa biết |
| M08, S04 | Phiếu nhập pending/approved/rejected | operations.py, ui_inventory.py | Browser staff nhập → manager duyệt, test_failed_approval_atomic_and_reject | Hoàn thành và đã kiểm thử | Phiếu đơn SKU, không PO thật |
| M09, S05 | Xuất, điều chuyển và duyệt nguyên tử | operations.py, ui_inventory.py | test_no_negative_and_transfer, injected ledger failure, browser xuất hết/transfer | Hoàn thành và đã kiểm thử | Kho nhận chưa biết phải kiểm kê |
| S08 | Lịch sử nguồn/nhận và sổ biến động | operations.stock_report, ui_inventory.py | test_transfer_both_warehouses_reconcile, browser transfer/report | Hoàn thành và đã kiểm thử | Từ mốc demo/migration |
| M15 | Doanh thu/tháng, trả/bán ròng, nhập–xuất–tồn, CSV | reporting.py, operations.stock_report, ui_inventory.py | test_transfer_not_counted_as_external_purchase, browser CSV | Hoàn thành một phần | Chưa có phiếu nhập/xuất gốc; báo cáo kho toàn kỳ từ migration |
| S09 | Xem cảnh báo trong kho phân công | reporting.py, ui_analytics.py | alert regression, browser staff trang cảnh báo | Hoàn thành và đã kiểm thử | Không có thông báo đẩy |
| S10 | Xem lượng/thời điểm đề xuất cửa hàng | policy.py, reporting.py, ui_analytics.py | ROP timing/unknown/inactive/lead regression, browser | Hoàn thành và đã kiểm thử | MA28 cửa hàng, không ML cửa hàng |

Các tên file src trong bảng đều nằm tại `src/`, trừ app.py. Không có yêu cầu nằm trong phạm vi đã chốt bị gắn “chưa hoàn thành” mà không giải thích; phần không thể chính xác được đánh dấu theo dữ liệu. Không mở thêm mô hình, ERP, purchase-order hoặc thời gian báo cáo không có căn cứ.

### Trước và sau

| Mục | eae5fd5 | final-polish |
|---|---|---|
| Baseline pytest | 34 | 54 |
| Browser kiểm tra | 20 (bằng chứng cũ) | 27, chờ nội dung/phiếu thực và kiểm ảnh |
| Product scope cửa hàng | Mọi SKU catalog | Chỉ cặp từng ghi nhận + tồn demo đã xác lập |
| Cảnh báo chậm/unknown/inactive | Bỏ sót một số trường hợp | Tình trạng và lý do rõ; order NULL/0 đúng quy tắc |
| Lead widget | Có thể giữ supplier trước | Key theo supplier và lead cấu hình, đã regression |
| Duyệt SKU inactive sau pending | Chưa chặn | Kiểm active lại trong khóa giao dịch |
| Bootstrap | Chặn file DB tồn tại | Thêm xác thực ZIP và frozen CSV trước tạo output |
| Report điều chuyển | Gộp vào tổng nhận/xuất | Tách ngoài/nội bộ và đối soát hai chân |
| Trang dự báo nâng cấp | Đầu trang vẫn dùng forecast gốc | Backtest/tổng/model/strategy nhất quán, không giả daily direct |
| Nghiên cứu | 100 SKU/27 SKU, kết quả đã có | Giữ nguyên, audit replay; không huấn luyện thêm |

### Đánh giá trên thang 10

Đây là tự đánh giá kỹ thuật trong phạm vi demo, không dự đoán điểm giảng viên hoặc đánh giá khả năng trình bày thực tế của sinh viên.

| Mảng | Điểm | Căn cứ và điểm trừ |
|---|---:|---|
| Dataset | 7,5 | Đủ quy mô/đối soát; chưa có nguồn gốc/giấy phép/tiền tệ và thiếu một số thời gian tồn |
| Tiền xử lý | 8,0 | Không giả tồn 0, tách returns, audit interval; clip tồn âm cho scenario vẫn là giả định |
| Machine Learning | 7,0 | Pipeline/leakage/metric/model replay rõ; WAPE cao, late-Test và generalization hạn chế |
| Tối ưu tồn kho | 7,5 | Hai policy, sensitivity, flow/cost đúng; 27 SKU, ước lượng std ngắn và chi phí giả định |
| Cơ sở dữ liệu | 8,0 | FK/CHECK/transaction/read-only split; fact lịch sử chưa FK vật lý đầy đủ |
| Nghiệp vụ | 8,0 | Role/state/rollback/đối soát đã thử; phiếu đơn SKU, chưa PO/lô |
| Website | 8,0 | Tám nhóm, filter, KPI/chart thực; một số bảng còn cần cuộn, chưa chứng nhận mobile/mọi browser |
| Kiểm thử | 8,0 | Unit/integration/AppTest/browser/clone và replay; chưa có tải lớn hoặc mọi tình huống thiết bị |
| Tài liệu | 8,0 | Truy vết, ERD/Use Case/Activity, số liệu và ảnh thật; còn cần biên tập thành luận văn theo mẫu trường |
| Tính ứng dụng | 7,5 | Minh họa quyết định tồn kho và vận hành; không đủ cơ sở dùng trực tiếp ở doanh nghiệp |
| Khả năng bảo vệ | 8,0 | Phạm vi cố định, giải thích baseline và hạn chế được; phụ thuộc sinh viên nắm code/phương pháp |

### Hạn chế và điều kiện chuyển sang báo cáo

Không còn lỗi Critical được phát hiện; các High F01–F05 và Medium F10 đã có sửa và test; F06–F09/F11/F13 đóng bằng guard/UI/audit hoặc automation. F12 giải quyết bằng format/phân loại, không xóa dữ liệu. Giữ các giới hạn khách quan: observed sales không phải latent demand, stockout chỉ ước tính, Test đã quan sát, coverage/phạm vi 27 SKU, tiền tệ/nguồn gốc chưa rõ, báo cáo kho từ migration, local demo và kiểm thử browser giới hạn.

**Đủ điều kiện chuyển sang viết báo cáo tốt nghiệp trong phạm vi đã chốt**, không cần ép ML thắng MA. Cần trình bày rõ các giới hạn và xin giảng viên xác nhận phạm vi/proxy khi nghiệm thu học thuật. Chưa đồng nghĩa phần mềm sẵn sàng triển khai doanh nghiệp hoặc luận văn đã hoàn thành.

### Chạy và cập nhật GitHub

Theo README: Python 3.12, cài requirements hoặc lock, cung cấp ZIP riêng, `python -m src.bootstrap` khi chưa có DB; sau đó `python -m streamlit run app.py --server.address=127.0.0.1`. Demo manager/Manager123! và staff/Staff123!, chỉ localhost. Không ghi đè DB để “reset” bài trình diễn.

Commit và branch cuối được cung cấp trong tin nhắn bàn giao và Git log. Agent chỉ commit local, không push hoặc merge main. Chủ repository tự thực hiện:

```powershell
git switch graduation/final-polish
git status
git push -u origin graduation/final-polish
```

### File thay đổi

- Source: app.py; src/bootstrap.py, database.py, experiments.py, extra_analysis.py, inventory_experiments.py, operations.py, pipeline.py, policy.py, reporting.py, ui_admin.py, ui_analytics.py, ui_common.py, ui_inventory.py. Trong đó pipeline/database/experiment/simulation chủ yếu format và guard; không đổi thuật toán đã chốt.
- Test/script: tests/test_core.py, test_upgrade.py, test_ui.py, test_final_polish.py; scripts/browser_check.py, verify_clone.py, final_audit.py.
- Cấu hình/khởi tạo: data/source_manifest.json, requirements.txt, requirements-dev.txt, requirements-lock.txt, run.bat, .gitattributes.
- Tài liệu: README.md, PROJECT_STATUS.md, docs/ARCHITECTURE.md, DATA_DICTIONARY.md, PHASE_REPORT.md, USER_GUIDE.md, FINAL_REVIEW.md, docs/screenshots/*.png.
- Bằng chứng mới: results/final_polish/*.json và hai CSV audit. Không thay file thuộc models/ hoặc kết quả cũ; không thêm dataset/database vào Git.
