# Data Dictionary và chất lượng dữ liệu

Dataset được cung cấp tại `data/raw/dataset.zip`; chưa xác minh tác giả, doanh nghiệp, giấy phép hoặc tiền tệ. Giữ nguyên ZIP. Danh sách đầy đủ kiểu dữ liệu, số giá trị thiếu và số giá trị phân biệt của từng cột nằm trong `results/graduation_v1/source_dictionary.csv`.

## Dữ liệu nguồn

| Cột nguồn | Ý nghĩa / quy tắc |
|---|---|
| Product No | Khóa SKU `product_id`, không trích mã từ mô tả |
| Store | Cửa hàng `store_id`; không sinh tích Descartes SKU × cửa hàng |
| Supplier | Nhãn nhà cung cấp trong nguồn; Lead Time không có trong nguồn |
| Product Description | Mô tả sản phẩm |
| Product Division / Category / Subcategory / Segment | Ngành / nhóm / nhóm con / phân khúc; đặc trưng category mới lấy từ giao dịch Train, không lấy danh mục demo có thể sửa |
| Sales Channel | Kênh bán; giữ trong ZIP, không dùng làm đặc trưng |
| Transaction Date | Ngày giao dịch; tổng hợp bán theo SKU/ngày trên toàn hệ thống |
| Sales Type | Loại giao dịch; giữ trong bảng sales |
| Is Return | 1 = trả hàng; 0 = bán ra |
| Reason of Return | Lý do trả hàng; toàn bộ 125.751 dòng thiếu, không suy diễn lý do |
| Qty Sold | Lượng giao dịch; không cộng hàng trả vào mục tiêu bán ra |
| Sales Amount / Cogs | Doanh thu / giá vốn theo nguồn, không suy diễn tiền tệ |
| Number of Transactions | Số giao dịch của dòng dữ liệu; không phải số khách hàng |
| Start Date / End Date | Khoảng hiệu lực tồn kho, tính cả hai đầu; không nội suy qua khoảng trống |
| End Date = 9999-12-31 | Khoảng mở, giới hạn đến 24/04/2026 để phân tích; không có dữ liệu thực tế sau ngày này |
| Qty on hand | Tồn nguồn, có thể âm; giữ nguyên dưới `qty_raw` |
| Stock Unit Cost Price / Selling Price | Giá vốn / giá bán đơn vị; vốn không dương chuyển thành thiếu cho mô phỏng |
| Cost of Stocks / Stocks Selling Amount | Giá trị tồn giá vốn / giá bán theo nguồn; vẫn giữ trong ZIP |
| Stock Status / Store Type | Nhãn trạng thái tồn / loại cửa hàng; không phải nhãn stockout đã kiểm chứng |

## Trường dẫn xuất và giới hạn diễn giải

| Trường | Định nghĩa |
|---|---|
| gross_sales | Qty Sold nếu Is Return = 0, ngược lại bằng 0; không âm |
| returns | abs(Qty Sold) nếu Is Return = 1, ngược lại bằng 0 |
| net_sales | gross_sales − returns |
| qty_clean | max(qty_raw, 0) chỉ để dùng trong tình huống giả định; không phải sửa lại tồn nguồn |
| negative_flag | qty_raw < 0; cần giữ để minh bạch chất lượng |
| cost_clean | Giá vốn nếu > 0; ngược lại là NULL |
| open_interval | Khoảng End Date = 9999-12-31 trong nguồn |
| lag1/7/14/28 | Lượng bán tại ngày origin − k |
| mean/std/sale_ratio 7/14/28 | Mean, std dân số (ddof=0), tỷ lệ ngày có bán trong k ngày trước origin |
| days_since_sale | Khoảng cách từ origin đến ngày bán gần nhất; nếu chưa bán, giới hạn tại độ dài lịch sử quan sát |
| category | Mã từ vựng category của các SKU Train; không có target encoding. Một nhóm duy nhất không cung cấp thông tin phân biệt |
| direct target H | Tổng gross_sales từ origin đến origin + H − 1; chỉ huấn luyện khi ngày kết thúc nhãn ≤ Train end |
| recursive | Dự báo ngày tiếp theo, nối dự báo vào lịch sử rồi dự báo tiếp; không nối actual trong horizon |
| Bias | mean(forecast − actual), dương = dự báo cao |
| WAPE | 100 × sum(abs(error)) / sum(actual); NULL nếu tổng actual = 0 |
| MAE / RMSE | Mean absolute error / căn bậc hai mean squared error; đơn vị tổng lượng bán trên horizon |

Ngày không giao dịch được gán **lượng bán ghi nhận** bằng 0 trong chuỗi bán, với giả định sổ giao dịch đầy đủ. Không đồng nghĩa nhu cầu thực bằng 0: hết hàng, mất doanh số và khách bỏ đi không quan sát được. **Không có snapshot tồn kho nghĩa là chưa biết**, tuyệt đối không thay bằng 0. Các ô thiếu trong giao diện và tồn đầu báo cáo giữ NULL.

## Audit đã chạy

125.751 dòng sales, 284.755 dòng inventory, 2.326 SKU, 40 cửa hàng. Không có dòng trùng hoàn toàn trong hai CSV. Có 1.380 dòng tồn âm, 7.491 dòng trả hàng (7.547 đơn vị), 22.701 khoảng tồn mở. Không có khoảng chồng lấn hoặc kết thúc trước bắt đầu.

Có 8.607 khoảng trống giữa các khoảng tồn liên tiếp, tương ứng 299.671 ngày-cặp SKU/cửa hàng. Đây **không** phải tổng toàn bộ ngày thiếu trong tích SKU × cửa hàng: không tính thời gian ngoài hai đầu chuỗi hoặc các cặp chưa từng ghi nhận. Số NULL của Qty on hand bằng 0 trong CSV không có nghĩa mọi cặp/ngày có snapshot.

Đối soát khóa và `PRAGMA integrity_check` nằm trong `data_quality.json`. Các kiểm tra này không chứng minh dataset hoàn chỉnh hoặc nhu cầu thực được quan sát. Nguồn giao dịch và tồn kho không cung cấp các phiếu nhập/xuất gốc hoặc ngày nhập lô để khôi phục tuổi hàng chính xác.

## Database vận hành

`data/demo.db` chứa products, stores, store_products, categories, brands, units, suppliers, users, operational_stock, movements, stock_opening, stock_ledger, schema_version. Các khóa nghiệp vụ có FK; ứng dụng bật `PRAGMA foreign_keys=ON` ở mỗi kết nối. `retail.db` chứa dữ liệu lịch sử và kết quả gốc; ứng dụng attach read-only. Các bảng lịch sử cũ được kiểm tra tham chiếu trong audit, chưa chuyển toàn bộ fact lịch sử sang schema có FK vật lý.

Brand/ĐVT `Unknown`/`unit` là giá trị demo vì nguồn không cung cấp hai thuộc tính này. Nhà cung cấp mặc định Lead Time 7 ngày là **giả định**, có thể quản lý riêng 1–365 ngày. Không tạo đơn mua thật hoặc tự cộng đơn mua vào incoming. Phiếu pending chưa làm thay đổi tồn.

Sổ kho bắt đầu tại migration v1: `stock_opening` là mốc đối soát; mỗi phiếu approved có dòng ledger cho từng kho bị ảnh hưởng. Kiểm kê kho chưa biết có `before_qty=NULL`, `delta=NULL`; không thể giả vờ biết tồn đầu để cân đối. Thời gian phiếu SQLite lưu UTC. Báo cáo demo hiện dùng toàn kỳ từ mốc migration, chưa có lọc khoảng ngày tùy ý.

## Rà soát cuối — fingerprint và phạm vi

`data/source_manifest.json` ghi hash ZIP và các CSV gốc dùng khi bootstrap. Bootstrap/experiment kiểm tra trước khi tạo output, không ghép dataset khác với kết quả cũ. ZIP nguồn đã kiểm tra: `f65cb8ace7d2d7864986dde91ae658311cd334e5d6c742d3a9f9f8bfc9675480`.

`results/final_polish/dictionary_examples.csv` bổ sung kiểu, ví dụ thực đọc từ nguồn, missing và distinct cho từng cột; bảng trên giải thích ý nghĩa, cách dùng và bất thường. `store_coverage.csv` đối chiếu từng cửa hàng: SKU từng ghi nhận, có bán, có tồn lịch sử, snapshot tại 24/04, snapshot 0, chưa biết snapshot và số SKU toàn hệ thống chưa từng ghi nhận tại cửa hàng. Không lưu tích Descartes SKU × store.

Trạng thái sản phẩm UI dựa trên union `store_products` đã ghi nhận và `operational_stock` đã xác lập. Một SKU chưa từng có tại cửa hàng không xuất hiện như tồn 0/chưa biết trong mặc định cửa hàng. SKU demo chưa gắn kho xuất hiện tại danh mục toàn hệ thống với kho và tồn NULL; sau COUNT mới có cặp kho vận hành.

Nhập–xuất–tồn có thêm `external_received`, `external_issued`, `transfer_received`, `transfer_issued`. `received`/`issued` cũ vẫn là tổng vào/ra (gồm điều chuyển) để đối soát từng kho. Toàn hệ thống chỉ tính external_received là nhập mới; điều chuyển vào/ra phải bù nhau. Không cộng snapshot nhiều ngày để tính tồn hiện tại.

`replenishment_gap` là chênh lệch từ inventory position đến target; `order` chỉ đề xuất khi đã chạm ROP. SKU inactive luôn order=0; tồn chưa biết/dự báo thiếu/Lead+Review quá 30 ngày giữ order trống. Sản phẩm còn tồn mà không bán 28 ngày vẫn được hiển thị để kiểm tra, không coi là an toàn mặc định.

## Bổ sung 21/12

movement_groups.line_id và document_id là khóa số nguyên trỏ tới movements. expected có thể trống khi chưa biết tồn. reason là văn bản. Trong backtest, origin là ngày đầu kỳ, actual và forecast là tổng đơn vị SKU. Trong sku_errors, origins là số mốc. Trong summary, orders đếm lần đặt dương theo SKU, terminal_incoming là tổng đang vận chuyển sau tuần cuối.
