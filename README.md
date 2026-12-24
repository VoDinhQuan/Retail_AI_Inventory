# Retail AI Inventory

Bản giao diện ngày 24/12/2026 trên nhánh `ui/focused-inventory` giữ nguyên [kết quả dự báo](docs/MODEL_EVALUATION.md) và [chính sách tồn kho](docs/INVENTORY_POLICY.md). Xem [hướng dẫn](docs/USER_GUIDE.md) và [kiểm thử](docs/TEST_REPORT.md).

**ỨNG DỤNG HỌC MÁY TRONG DỰ BÁO NHU CẦU VÀ TỐI ƯU HÓA CHÍNH SÁCH HÀNG TỒN KHO NGÀNH BÁN LẺ: NGHIÊN CỨU THỰC NGHIỆM TRÊN BỘ DỮ LIỆU RETAIL TRANSACTIONS AND STOCKS DATA.**

Đồ án sử dụng Python 3.12, SQLite, Streamlit và Plotly. Giữ Moving Average, Random Forest, LightGBM. Dữ liệu đầy đủ 2.326 SKU / 40 cửa hàng; thực nghiệm 100 SKU được chọn từ Train.

## Cập nhật trên máy đã chạy được ứng dụng

Dừng Streamlit bằng Ctrl+C. Trong thư mục dự án, chạy các lệnh sau với nhánh đã chốt. Bản giao diện này dùng lại hai cơ sở dữ liệu hiện có.

```powershell
git switch ui/focused-inventory
git pull --ff-only origin ui/focused-inventory
.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
```

## Cài đặt từ clone mới

```powershell
git clone --branch ui/focused-inventory https://github.com/VoDinhQuan/Retail_AI_Inventory.git
cd Retail_AI_Inventory
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements-lock.txt` ghi chính xác môi trường Windows/Python 3.12 đã kiểm thử, gồm công cụ phát triển; có thể dùng thay requirements.txt để tái lập.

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

Có thể dùng `run.bat` trên Windows. Hai tài khoản mẫu `manager` và `staff` được khởi tạo theo [cấu hình demo](src/demo_accounts.py). Mật khẩu đã đổi được giữ trong cơ sở dữ liệu vận hành dưới dạng băm.

## Tái lập thực nghiệm

```powershell
.venv\Scripts\python.exe -m src.experiments --output results/my_forecast_run
.venv\Scripts\python.exe -m src.inventory_experiments --output results/my_inventory_run --predictions results/my_forecast_run/backtest.csv
```

Chọn thư mục đầu ra mới. Giao diện dùng các kết quả đã lưu trong `results/`. Thẻ Đánh giá và thực nghiệm so sánh bộ gốc với `review21/` và `inventory21/`. Các bộ kết quả trước đây vẫn dùng để đối chiếu. Chạy thực nghiệm trong thư mục riêng không tự thay đổi phần dự báo trên web.

`python -m src.pipeline` là pipeline MVP để tham khảo/tái lập trong bản sao dự án riêng không có sẵn kết quả. Nó từ chối ngay khi database hoặc CSV/mô hình cũ đã tồn tại. Dùng **src.bootstrap** để cài đặt và **src.experiments** để chạy thực nghiệm mới an toàn.

## Phương pháp và kết quả

Train 02/06–28/12/2025; Validation 29/12/2025–01/03/2026; Test 02/03–24/04/2026. Giữ 100 SKU Scholar Footwear được chọn từ Train. Mục tiêu là lượng bán ra quan sát gộp SKU toàn hệ thống, không phải nhu cầu thực chưa bị giới hạn bởi tồn kho. Không giao dịch = lượng bán ghi nhận 0 theo giả định sổ đầy đủ; thiếu snapshot tồn vẫn là chưa biết.

Bổ sung rolling std, tỷ lệ ngày có bán, ngày từ lần bán gần nhất và category Train. So recursive ngày với direct tổng 7/14/30 ngày. Direct chỉ dùng nhãn kết thúc trong Train. Không dùng actual tương lai trong recursive và không refit bằng Test. Origin cách 7 ngày; horizon dài có cửa sổ chồng lấn, không coi sai số là độc lập.

**Các thử nghiệm nâng cấp được thiết kế sau khi Test gốc đã được xem.** Test mới chỉ là thăm dò, không phải holdout hoàn toàn mới; chỉ chọn phương án bằng WAPE Validation. Moving Average vẫn thấp nhất cả ba horizon: **81,86% / 83,54% / 106,13%** Validation; **73,87% / 68,49% / 74,08%** Test. ML không thắng baseline theo WAPE; không ép hoặc sửa số liệu. Xem metrics.csv để biết MAE/RMSE/WAPE/Bias đầy đủ.

Mô phỏng **27/100 SKU** đủ snapshot, vốn dương và coverage ≥80%. Loại 67 SKU do coverage, 3 do chưa biết tồn, 3 do vốn không hợp lệ (lý do ưu tiên). Order-up-to và Min-Max được so ở tồn đầu giả định 50%/75%/100%. Lead 1 tuần; nhận đầu tuần → đặt → bán → tính holding trên tồn cuối tuần. Không suy ra ngày thiếu chính xác từ tổng tuần. Chi phí giả định, không gồm mua hàng hoặc định giá pipeline cuối kỳ.

Dự báo giao diện có mốc lịch sử **25/04/2026**, không phải ngày hiện tại. Cấp cửa hàng dùng **Moving Average 28 ngày tại cửa hàng**, không phải ML toàn hệ thống được phân bổ xuống kho.

## Chức năng

Quản lý có năm nhóm gồm Tổng quan, Sản phẩm và tồn kho, Giao dịch kho, Dự báo và tối ưu tồn kho, Quản trị. Nhân viên có bốn nhóm gồm Tổng quan cửa hàng, Sản phẩm và tồn kho, Giao dịch kho và Cảnh báo và đề xuất nhập hàng.

| Màn hình | Thao tác chính |
| --- | --- |
| Tổng quan | Chọn kỳ bán, xem 4 chỉ số, mở ngay hàng hết, sắp hết, dư hoặc phiếu chờ. Kỳ mặc định là 90 ngày cuối của dữ liệu. |
| Sản phẩm và tồn kho | Tìm mã hoặc tên, lọc trạng thái, xem lượng cần nhập và lịch sử. Bảng hiển thị 100 dòng mỗi trang. CSV gồm toàn bộ kết quả đã lọc. |
| Giao dịch kho | Tạo phiếu một hoặc nhiều dòng, lập phiếu tự động, duyệt hoặc từ chối và đối soát theo ngày UTC. |
| Dự báo và tối ưu tồn kho | Tự chọn phương pháp theo WAPE xác thực ở kỳ 7, 14 hoặc 30 ngày. Tách riêng cảnh báo theo kho và kết quả thực nghiệm. |
| Quản trị | Quản lý sản phẩm, danh mục, nhà cung cấp và tài khoản. Giữ lịch sử khi ngừng kinh doanh. |

**Để lập phiếu từ dự báo**, mở Tổng quan → Lập phiếu tự động hoặc Giao dịch kho → Lập phiếu tự động. Kiểm tra kho, nhấn **Chạy dự báo và tự lập phiếu**, rồi **Xem phiếu chờ duyệt**. Nhân viên chỉ đề nghị nhập tại kho phân công. Quản lý có thể điều chuyển hàng dư giữa các kho. Tồn chỉ thay đổi sau khi quản lý kiểm tra giao dịch thực tế và duyệt. Xuất bán và kiểm kê cần số liệu thực tế. Mở trang, lọc hay xem dự báo đều không sinh phiếu.

## Kiểm thử

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe scripts/browser_check.py --output test-artifacts/browser-check-01.json
.venv\Scripts\python.exe -m mypy app.py src/ui_common.py src/ui_design.py src/ui_navigation.py src/ui_inventory.py src/ui_products.py src/ui_movements.py src/ui_replenishment.py src/ui_analytics.py src/ui_research.py src/ui_admin.py --follow-imports=silent --ignore-missing-imports
```

UI test dùng bản sao demo tạm, lịch sử read-only. Browser check tự mở Streamlit/Chromium cổng 8766, kiểm tra hai role, chụp ảnh tại test-artifacts/ và tắt server sau kiểm tra. Bộ kiểm thử đầy đủ cần ZIP gốc, hai cơ sở dữ liệu và các kết quả thực nghiệm. Chọn tên mới cho tệp kết quả trình duyệt ở lần chạy tiếp theo.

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
| Tệp hoặc nhóm tệp | Trách nhiệm |
| --- | --- |
| `app.py`, `src/ui_navigation.py` | Đăng nhập, vai trò, phạm vi kho và chuyển màn hình |
| `src/ui_inventory.py`, `src/ui_products.py` | Tổng quan, báo cáo kinh doanh và danh sách sản phẩm |
| `src/ui_movements.py`, `src/ui_replenishment.py` | Giao dịch, duyệt phiếu và phần bổ sung hàng dùng chung |
| `src/ui_analytics.py`, `src/ui_research.py` | Dự báo, cảnh báo, đánh giá và thực nghiệm |
| `src/ui_admin.py`, `src/ui_common.py`, `src/ui_design.py`, `retail_enterprise_ui.css` | Quản trị, bảng, biểu đồ và định dạng dùng chung |
| `src/operations.py`, `src/auto_documents.py`, `src/automation.py`, `src/reporting.py` | Quy tắc nghiệp vụ, đề xuất, tạo phiếu và truy vấn báo cáo |
| `src/database.py`, `src/bootstrap.py` | Kết nối, khởi tạo và nâng cấp cơ sở dữ liệu |
| `src/pipeline.py`, `src/experiments.py`, `src/policy.py`, `src/inventory_experiments.py` | Dự báo và mô phỏng chính sách tồn kho |
| `tests/`, `scripts/`, `docs/` | Kiểm thử, công cụ trình diễn và tài liệu |

Đây là bản trình diễn học thuật. Sổ kho bắt đầu từ mốc khởi tạo dữ liệu vận hành. Chưa xác minh đơn vị tiền tệ hoặc quyền phân phối dữ liệu. Ứng dụng không gửi đơn mua hàng bên ngoài.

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
