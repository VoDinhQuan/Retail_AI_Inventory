# Retail AI Inventory

Bản cập nhật 21/12/2026 có [kết quả ML](docs/MODEL_EVALUATION.md), [chính sách](docs/INVENTORY_POLICY.md), [hướng dẫn](docs/USER_GUIDE.md) và [kiểm thử](docs/TEST_REPORT.md). Các báo cáo tháng 12 trước ngày 21 là đối chứng.

**ỨNG DỤNG HỌC MÁY TRONG DỰ BÁO NHU CẦU VÀ TỐI ƯU HÓA CHÍNH SÁCH HÀNG TỒN KHO NGÀNH BÁN LẺ: NGHIÊN CỨU THỰC NGHIỆM TRÊN BỘ DỮ LIỆU RETAIL TRANSACTIONS AND STOCKS DATA.**

Đồ án sử dụng Python 3.12, SQLite, Streamlit và Plotly. Giữ Moving Average, Random Forest, LightGBM. Dữ liệu đầy đủ 2.326 SKU / 40 cửa hàng; thực nghiệm 100 SKU được chọn từ Train.

Bản trình diễn trên nhánh `ui/simplified-final` sử dụng menu theo vai trò. Xem [bản đối chiếu chức năng và ảnh giao diện](docs/UI_SIMPLIFICATION.md).

## Cài đặt từ clone mới

```powershell
git clone --branch graduation/final-polish https://github.com/VoDinhQuan/Retail_AI_Inventory.git
cd Retail_AI_Inventory
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Branch chốt: `graduation/final-polish`, kế thừa `graduation/retail-inventory-upgrade` tại eae5fd5. Branch cần được chủ repository push lên remote trước khi clone bằng lệnh trên; agent không tự push. `requirements-lock.txt` ghi chính xác môi trường Windows/Python 3.12 đã kiểm thử, gồm công cụ phát triển; có thể dùng thay requirements.txt để tái lập.

**ZIP và database không nằm trong Git.** Cần bản ZIP nguồn được cung cấp cho đồ án, đặt nguyên trạng tại `data/raw/dataset.zip`. Chưa xác minh giấy phép, doanh nghiệp hoặc tiền tệ; không tự tải từ URL suy đoán hay công khai dữ liệu. Clone mã nguồn đơn thuần chưa đủ tái lập dataset nếu thiếu ZIP.

Nếu chưa có database:

```powershell
.venv\Scripts\python.exe -m src.bootstrap
```

Bootstrap đọc ZIP và CSV kết quả gốc đã lưu, tạo `data/retail.db` và `data/demo.db`; không huấn luyện hoặc ghi đè mô hình/kết quả cũ. Nếu đã có retail.db từ MVP nhưng chưa có demo.db:

Bootstrap kiểm hash ZIP và CSV bằng `data/source_manifest.json` trước khi tạo DB. ZIP khác hoặc kết quả bị sửa sẽ bị từ chối; không ghép nguồn khác với mô hình/kết quả đã chốt.

```powershell
.venv\Scripts\python.exe -m src.database --create-demo
```

Migration tự sao lưu SQLite trước nâng cấp. Các công cụ tạo database từ chối ghi đè file đã tồn tại. Đặt hai database cùng thư mục: phiếu mới chỉ ghi demo.db; ứng dụng attach retail.db read-only.

```powershell
.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
```

Hoặc mở `run.bat`. Tài khoản localhost: **manager / Manager123!**, **staff / Staff123!** (STR-1006). Đổi mật khẩu trong Quản trị trước khi chia sẻ; đây là demo, không phải hệ thống triển khai công khai.

## Tái lập thực nghiệm

```powershell
.venv\Scripts\python.exe -m src.experiments --output results/my_forecast_run
.venv\Scripts\python.exe -m src.inventory_experiments --output results/my_inventory_run --predictions results/my_forecast_run/backtest.csv
```

Output phải chưa tồn tại. `results/graduation_v1` là đợt dự báo đã chốt: cấu hình, predictions, chỉ số, mô hình, source snapshot, phiên bản thư viện, feature importance và biểu đồ HTML. `results/inventory_graduation_v1` so chính sách dùng dự báo nâng cấp; `results/inventory_v1` đối chứng dùng dự báo recursive gốc. Kết quả và mô hình MVP tại results/ và models/ được giữ nguyên.

`python -m src.pipeline` là pipeline MVP để tham khảo/tái lập trong bản sao dự án riêng không có sẵn kết quả. Nó từ chối ngay khi database hoặc CSV/mô hình cũ đã tồn tại. Dùng **src.bootstrap** để cài đặt và **src.experiments** để chạy thực nghiệm mới an toàn.

## Phương pháp và kết quả

Train 02/06–28/12/2025; Validation 29/12/2025–01/03/2026; Test 02/03–24/04/2026. Giữ 100 SKU Scholar Footwear được chọn từ Train. Mục tiêu là lượng bán ra quan sát gộp SKU toàn hệ thống, không phải nhu cầu thực chưa bị giới hạn bởi tồn kho. Không giao dịch = lượng bán ghi nhận 0 theo giả định sổ đầy đủ; thiếu snapshot tồn vẫn là chưa biết.

Bổ sung rolling std, tỷ lệ ngày có bán, ngày từ lần bán gần nhất và category Train. So recursive ngày với direct tổng 7/14/30 ngày. Direct chỉ dùng nhãn kết thúc trong Train. Không dùng actual tương lai trong recursive và không refit bằng Test. Origin cách 7 ngày; horizon dài có cửa sổ chồng lấn, không coi sai số là độc lập.

**Các thử nghiệm nâng cấp được thiết kế sau khi Test gốc đã được xem.** Test mới chỉ là thăm dò, không phải holdout hoàn toàn mới; chỉ chọn phương án bằng WAPE Validation. Moving Average vẫn thấp nhất cả ba horizon: **81,86% / 83,54% / 106,13%** Validation; **73,87% / 68,49% / 74,08%** Test. ML không thắng baseline theo WAPE; không ép hoặc sửa số liệu. Xem metrics.csv để biết MAE/RMSE/WAPE/Bias đầy đủ.

Mô phỏng **27/100 SKU** đủ snapshot, vốn dương và coverage ≥80%. Loại 67 SKU do coverage, 3 do chưa biết tồn, 3 do vốn không hợp lệ (lý do ưu tiên). Order-up-to và Min-Max được so ở tồn đầu giả định 50%/75%/100%. Lead 1 tuần; nhận đầu tuần → đặt → bán → tính holding trên tồn cuối tuần. Không suy ra ngày thiếu chính xác từ tổng tuần. Chi phí giả định, không gồm mua hàng hoặc định giá pipeline cuối kỳ.

Dự báo giao diện có mốc lịch sử **25/04/2026**, không phải ngày hiện tại. Cấp cửa hàng dùng **Moving Average 28 ngày tại cửa hàng**, không phải ML toàn hệ thống được phân bổ xuống kho.

## Chức năng

Quản lý có năm nhóm gồm Tổng quan, Sản phẩm và tồn kho, Giao dịch kho, Dự báo và tối ưu tồn kho, Quản trị. Nhân viên có bốn nhóm gồm Tổng quan cửa hàng, Sản phẩm và tồn kho, Giao dịch kho và Cảnh báo và đề xuất nhập hàng.

CRUD sản phẩm xóa mềm, CRUD nhóm/brand/ĐVT, Lead Time giả định nhà cung cấp, quản lý tài khoản, duyệt/từ chối phiếu, sổ kho hai chiều điều chuyển, đối soát nhập–xuất–tồn demo. Tồn chưa biết phải kiểm kê; không xuất âm hoặc duyệt hai lần.

## Kiểm thử

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe scripts/browser_check.py
.venv\Scripts\python.exe -m mypy app.py src/ui_common.py src/ui_inventory.py src/ui_analytics.py src/ui_admin.py --follow-imports=silent --ignore-missing-imports
```

UI test dùng bản sao demo tạm, lịch sử read-only. Browser check tự mở Streamlit/Chromium cổng 8766, kiểm tra hai role, chụp ảnh tại test-artifacts/ và tắt server sau kiểm tra. Khi thiếu dữ liệu local, UI tests được skip có lý do; muốn kiểm thử đầy đủ phải bootstrap trước.

Bằng chứng đã chạy: [báo cáo từng phase](docs/PHASE_REPORT.md), [PROJECT_STATUS](PROJECT_STATUS.md), results/browser_verification.json và results/final_verification.json.

Đợt rà soát cuối được ghi riêng tại [FINAL_REVIEW](docs/FINAL_REVIEW.md) và `results/final_polish/`; các bằng chứng gốc kể trên vẫn được giữ nguyên. Script browser/clone mới từ chối ghi đè bằng chứng đã có. Browser có thể dùng `--output results/final_polish/browser_run_2.json` cho một lượt kiểm tra mới.

Audit độc lập không fit mô hình:

```powershell
.venv\Scripts\python.exe scripts/final_audit.py --section data --output results/my_readonly_audit
.venv\Scripts\python.exe scripts/final_audit.py --section ml --output results/my_readonly_audit
.venv\Scripts\python.exe scripts/final_audit.py --section inventory --output results/my_readonly_audit
```

Mỗi section chỉ ghi file kiểm chứng mới. `src.extra_analysis` cũng cần `--output` trỏ thư mục chưa có nếu muốn tái tạo turnover/sensitivity; không ghi đè kết quả cũ.

## Tài liệu và cấu trúc

- [Data Dictionary và audit](docs/DATA_DICTIONARY.md).
- [ERD, Use Case và kiến trúc](docs/ARCHITECTURE.md).
- [Hướng dẫn sử dụng / bảo vệ](docs/USER_GUIDE.md).
- src/pipeline.py, experiments.py: dữ liệu và dự báo; policy.py, inventory_experiments.py: chính sách và mô phỏng.
- src/operations.py, database.py, bootstrap.py: nghiệp vụ, migration và khởi tạo an toàn.
- app.py và src/ui_*.py: giao diện; tests/: kiểm thử.
- src/reporting.py: phạm vi SKU–cửa hàng, chỉ số kinh doanh và trạng thái cảnh báo dùng chung.

Giới hạn: phiếu đơn SKU; báo cáo demo từ mốc migration, chưa chọn khoảng ngày tùy ý; FK vật lý tập trung ở DB vận hành, fact lịch sử cũ được audit tham chiếu; không ERP/đơn mua thật/thông báo đẩy. Chưa xác minh quyền phân phối dataset hoặc tiền tệ. Đây là demo học thuật đã kiểm thử, không phải xác nhận nghiệm thu của giảng viên hoặc phần mềm vận hành doanh nghiệp.

## Chạy lại các thí nghiệm trong VSCode

Chọn interpreter .venv/Scripts/python.exe. Trong PowerShell tại thư mục dự án chạy .\run.bat để mở ứng dụng. Khi đã có dữ liệu, kích hoạt môi trường rồi dùng thư mục kết quả mới cho mỗi lần chạy.

~~~powershell
.\.venv\Scripts\Activate.ps1
python -m src.experiments --output results/run_new
python -m src.experiments --alternative --output results/alt_new
python -m src.eda results/run_new
python -m src.inventory_experiments --predictions results/run_new/backtest.csv --output results/inv_new
python -m src.extra_analysis --output results/sensitivity_new
~~~

Thí nghiệm mới không tự thay bộ kết quả trên giao diện. Giữ ZIP, backup, tài khoản và database cục bộ.
