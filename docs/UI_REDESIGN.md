# Giao diện Enterprise Retail AI Inventory

Ngày 08/12/2026. Nhánh `ui/enterprise-final-redesign`, kế thừa phiên bản nghiệp vụ và nghiên cứu `e182125` trên `graduation/final-polish`. Đợt này chỉ thay cách trình bày Streamlit/Plotly; không huấn luyện mô hình hoặc thực hiện thêm nghiên cứu.

## Phạm vi và sao lưu

Source đang có, kể cả bản thử giao diện và script của người dùng, đã được sao lưu tại `backups/enterprise_ui_20261208_203547/source/`; diff ban đầu ở cùng thư mục. Ảnh “trước” được chạy từ mã nguồn Git `e182125`, không phải bản thử đang sửa dở.

Giữ nguyên database/schema, xác thực, vai trò và phạm vi kho, service nghiệp vụ, công thức tồn kho, dataset, mô hình, kết quả và toàn bộ assertion kiểm thử. Không thêm chức năng nghiệp vụ. Dashboard Nhân viên chỉ đưa năm phiếu hiện có tại kho được phân công lên vị trí dễ thấy; vẫn dùng trang nghiệp vụ cũ để thao tác.

Script người dùng `apply_retail_ui_redesign.py` được giữ nguyên tại workspace, không chạy lại hoặc đưa vào commit giao diện. Đây là patcher cho phiên bản trước; ứng dụng hiện tại chạy trực tiếp từ `app.py`.

## Hệ thống thiết kế

| Thành phần | Quy ước |
|---|---|
| Nhận diện / sidebar | Navy `#0F172A`, logo chữ R, thông tin role/kho, chọn trang và hover/focus rõ ràng |
| Hành động chính | Blue `#2563EB`; nút phụ và tải CSV dùng native Streamlit |
| Phân tích | Teal `#0D9488`, kết hợp palette Plotly thống nhất |
| Nền / card / viền | `#F1F5F9` / `#FFFFFF` / `#E2E8F0` |
| Chữ | Segoe UI; chính `#0F172A`, phụ `#64748B` |
| Trạng thái | Success `#059669`, Warning `#D97706`, Danger `#DC2626`; luôn đi kèm nhãn chữ |
| Header / section | Tiêu đề tiếng Việt, icon Material và phạm vi/mốc dữ liệu |
| KPI / chart | Card nhẹ, chữ số dễ đọc, biểu đồ cùng chiều cao và legend thống nhất |
| Filter / form | Nhóm trên card trắng; trường liên quan đặt cạnh nhau |
| Table | Native dataframe, hàng 34px, định dạng số theo cột, trạng thái có màu khi kích thước cho phép |
| Loading / empty / error | Spinner, info/warning/error và thông báo nghiệp vụ native; không tạo dữ liệu hoặc hành động giả |

Theme đặt tại `.streamlit/config.toml`. `src/ui_design.py` gom token và helper trình bày; CSS chỉ dùng class HTML do ứng dụng tạo và class công khai `st-key-*`. Không phụ thuộc CSS selector nội bộ của Streamlit. Font dùng tại máy, không tải CDN hoặc ảnh bên ngoài. Kiểm tra bằng Streamlit **1.68.0** / Python **3.12.10** cài sẵn.

## Những trang đã chỉnh

| Trang | Thay đổi trình bày |
|---|---|
| Đăng nhập | Hai khối navy/white cân đối, số liệu phạm vi nghiên cứu thật, không công khai mật khẩu |
| Tổng quan Quản lý | Kinh doanh → sức khỏe tồn → độ bao phủ → hai chart cạnh nhau; hiển thị giá vốn/lợi nhuận có sẵn |
| Tổng quan Nhân viên | Ưu tiên tồn và rủi ro tại kho được phân công, giao dịch gần đây; tóm tắt kinh doanh trong expander |
| Sản phẩm và tồn kho | Filter bar thống nhất, bảng giữ đủ dòng, nhãn tồn chưa biết tách khỏi tồn 0 |
| Nhập – xuất – kiểm kê | Form trắng, SKU/số lượng liền nhau, khu vực lịch sử và duyệt phiếu rõ ràng |
| Dự báo AI/ML | Card bộ lọc, actual/forecast và bảng chỉ tiêu; nhãn rõ 100 SKU gộp, bộ gốc/nâng cấp và mốc 25/04/2026 |
| Cảnh báo và đề xuất | Lead Time/review/buffer theo hàng, bộ lọc rủi ro/trạng thái; lý do thiếu dữ liệu giữ nguyên |
| Thực nghiệm tồn kho | Card chọn nguồn/kịch bản; bảng và chart chi phí/fill rate/tồn/độ nhạy dùng theme chung |
| Báo cáo thống kê | Section kinh doanh và kho dễ phân biệt, định dạng số gọn, giữ CSV nguyên dữ liệu |
| Quản trị | Form sản phẩm/tài khoản hai cột và card nhất quán; giữ bốn mục và thao tác gốc |

Trang ML và mô phỏng ghi phạm vi toàn hệ thống ngay cả khi sidebar đang chọn kho, đúng với kết quả gộp hiện có. Cảnh báo cấp cửa hàng vẫn ghi Moving Average 28 ngày; không trình bày dự báo lịch sử như dự báo hôm nay. Không chuyển dự báo tổng horizon thành chuỗi dự báo ngày.

## Tệp thay đổi

- `.streamlit/config.toml`, `app.py`: theme, login, shell và page header.
- `src/ui_design.py`: helper trình bày dùng chung.
- `src/ui_common.py`: bảng, định dạng số và chart card; dữ liệu/CSV giữ nguyên.
- `src/ui_inventory.py`, `src/ui_analytics.py`, `src/ui_admin.py`: bố cục các trang hiện có.
- `scripts/ui_review.py`: chạy bản trước/sau trên database demo tạm, chụp ảnh theo ba viewport.
- `README.md`, `PROJECT_STATUS.md`, tài liệu này và `docs/enterprise_ui/`: hướng dẫn và bằng chứng UI.

Không thay dependency; `requirements.txt` và lock giữ nguyên.

## Kiểm chứng đã chạy

| Kiểm tra | Kết quả |
|---|---|
| Pytest gốc | **54/54 đạt trong 46,63 giây**, không skip, giữ nguyên file test và assertion |
| Trình duyệt bản trước | **39/39 lượt trang**: 8 Quản lý + 5 Nhân viên × 3 viewport |
| Trình duyệt bản sau | **39/39 lượt trang**, không page/console error hoặc tràn ngang document |
| Độ phân giải | 1920×1080, 1440×900, 1366×768; thêm ảnh login ở mỗi viewport |
| Workflow hiện có | **27/27 đạt**, gồm hai role, bốn mục quản trị, nhập/duyệt, COUNT, xuất hết tồn, điều chuyển hai kho, scope/tìm kiếm, Direct, supplier, CSV và login mobile |
| Static checks | mypy 6 file giao diện, Black 7 file UI/QA và compileall app/src đạt |
| Bảo toàn | **138/138 file** trong manifest có SHA-256 không đổi; dataset, hai DB, models/results, backend và tests giữ nguyên |
| Widget keys | **57 biểu thức key gốc** qua so sánh AST được giữ; chỉ thêm key container trình bày |

Xem [bằng chứng](enterprise_ui/verification.json), [log pytest](enterprise_ui/pytest.txt), [đối chiếu key](enterprise_ui/contracts.json) và [SHA-256](enterprise_ui/preservation.json). Browser ghi phiếu trên bản sao `demo.db`, lịch sử được attach read-only. Các ảnh được mở xem trực tiếp, gồm trang Nhân viên, form, bảng và chart toàn trang.

Hai lỗi phát hiện trong quá trình kiểm tra đã sửa: bảng toàn hệ thống vượt giới hạn cell của Pandas Styler, nên chỉ tô màu với bảng nằm trong giới hạn và vẫn giữ đủ dữ liệu ở bảng lớn; file TOML có BOM khiến Streamlit rơi về theme mặc định, nên lưu UTF-8 không BOM và thêm kiểm tra màu thực tế trong browser.

## Ảnh trước và sau

[Chỉ mục 84 ảnh theo trang/role/độ phân giải](enterprise_ui/SCREENSHOTS.md). Bộ trước/sau mỗi bên có 39 ảnh trang và 3 ảnh login; ảnh đúng kích thước viewport. [Ảnh toàn trang sau thiết kế](enterprise_ui/full/manager_1.png) bổ sung từ workflow để xem phần nội dung dưới màn hình đầu tiên.

![Đăng nhập sau thiết kế](enterprise_ui/after/login_1366.png)

![Dashboard Quản lý sau thiết kế](enterprise_ui/after/manager_1_1440.png)

## Tái kiểm tra

Cần dataset/database local như README và Chromium đã cài qua Playwright. Không chạy lại patcher của bản thử UI.

```powershell
.venv\Scripts\python.exe -m streamlit run app.py
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts/ui_review.py --stage before
.venv\Scripts\python.exe scripts/ui_review.py --stage after
.venv\Scripts\python.exe scripts/browser_check.py --output test-artifacts/enterprise_ui/workflow_new.json
```

Mỗi lượt visual review tạo thư mục mới tại `test-artifacts/enterprise_ui/`; không ghi đè bằng chứng nghiên cứu. Baseline Git được giải nén ngoài repository để pytest không thu thập trùng test.

## Giới hạn

Đã kiểm tra Chromium desktop ở ba kích thước yêu cầu và login mobile; chưa kiểm tra mọi trang trên mọi trình duyệt/thiết bị hoặc chứng nhận WCAG. Bảng rộng vẫn cuộn ngang bên trong native dataframe; mô tả dài có thể cần mở rộng cột/xem ô, không bị cắt khỏi dữ liệu hay CSV. Bảng toàn hệ thống quá lớn không có màu cell nhưng luôn có nhãn trạng thái. Các trang phân tích dài cuộn dọc; menu và bộ lọc giữ cấu trúc Streamlit.

Nhánh UI được lưu local, không push/merge vào nhánh nghiệp vụ đã chốt. Các hạn chế dữ liệu và nghiên cứu trong FINAL_REVIEW vẫn áp dụng.
