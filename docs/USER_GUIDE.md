# Hướng dẫn trình diễn và bảo vệ

## Khởi động

Cài đặt theo README. Dùng localhost với tài khoản mẫu manager và staff được khởi tạo theo [cấu hình mẫu](../src/demo_accounts.py). Trước buổi trình diễn, sao lưu cả `data/retail.db` và `data/demo.db`. Không dùng database dự phòng để ghi đè khi ứng dụng đang chạy.

## Bố cục giao diện ngày 25/12/2026

- **Tổng quan** có bộ chọn kỳ bán cạnh tiêu đề. Chọn một dòng trong **Việc cần xử lý** để mở danh sách đã lọc. Nút **Lập phiếu tự động** nằm ngay dưới các dòng này. Trên điện thoại, nhóm việc cần xử lý xuất hiện trước biểu đồ.
- **Sản phẩm và tồn kho** có ô tìm kiếm và trạng thái tồn ngay trên bảng. Nhấn **Bộ lọc** để chọn ngành hàng, danh mục hoặc trạng thái kinh doanh. Bảng mặc định rút gọn tiền tố mã phụ trong mô tả để dễ đọc tên. Mã SKU vẫn giữ nguyên. Bật **Hiện đủ cột** để xem mô tả gốc. Tìm kiếm và CSV luôn dùng nội dung đầy đủ.
- **Giao dịch kho** hiển thị **Thông tin phiếu** và **Dự kiến tồn kho**. Khi điều chuyển, kiểm tra cả kho giao và kho nhận. Bản xem trước chỉ tính dòng sản phẩm chính. Quản lý đối chiếu toàn bộ các dòng tại bước duyệt.
- **Dự báo và tối ưu tồn kho** trình bày biểu đồ bên cạnh phương pháp được chọn và sai số WAPE trên tập xác thực. Nhấn **Cảnh báo và lập phiếu theo kho** để xem đề xuất tại kho. Chuyển trang chưa tạo phiếu.
- **Quản trị** tách danh sách và biểu mẫu. Chọn sản phẩm cần sửa hoặc giữ **Thêm mới** rồi nhập thông tin và lưu.

Trên màn hình hẹp, các khối xếp dọc. Vuốt ngang trên dải thẻ hoặc trong bảng để xem các phần còn lại.

## Kịch bản Quản lý

1. Đăng nhập manager, chọn Toàn hệ thống tại sidebar. Tổng quan trình bày doanh thu lịch sử và tồn demo đã biết. Không gọi các KPI này là dữ liệu trực tiếp của doanh nghiệp.
2. Sản phẩm và tồn kho: tìm SKU, xem ô tồn trống khác với tồn 0. Phân tích ABC, chậm bán, bất thường và turnover là các chỉ báo lịch sử.
3. Quản trị → Danh mục: thêm nhóm, brand hoặc ĐVT. Sửa tên; mục đã tham chiếu chỉ ngừng hoạt động, không xóa cứng. Quản trị → Sản phẩm: thêm SKU demo, cập nhật thông tin hoặc bỏ “Đang kinh doanh” để xóa mềm.
4. Quản trị → Nhà cung cấp: chỉnh Lead Time và nhấn Lưu. Trình bày rõ đây là giả định. Quản trị → Tài khoản: tạo Nhân viên, gán kho; sửa quyền, trạng thái hoặc mật khẩu. Không thể tự khóa/hạ quyền tài khoản đang dùng.
5. Nhập – xuất – kiểm kê: với kho chưa biết tồn, lập phiếu Kiểm kê trước; COUNT là số đếm thực tế, không phải chênh lệch. Duyệt để xác lập tồn. Sau đó lập Nhập/Xuất, kiểm tra pending chưa đổi tồn; duyệt mới đổi tồn.
6. Điều chuyển: chọn hai kho khác nhau đã có tồn SKU, tạo và duyệt. Kiểm tra lịch sử ở cả hai kho và Giao dịch kho → Báo cáo nhập – xuất – tồn → Sổ biến động chi tiết. Tổng tồn hai kho không đổi.
7. Thử xuất vượt số lượng khả dụng. Màn hình cảnh báo và chặn gửi. Hệ thống kiểm tra lại số dư khi duyệt. Duyệt thành công không thể thực hiện lần hai. Có thể từ chối phiếu pending.
8. Dự báo AI/ML: chọn SKU và kỳ 7/14/30 ngày. Phương pháp được chọn theo Validation. Chọn thủ công trong Đánh giá và thực nghiệm. Mốc dự báo là 25/04/2026. Chọn bộ kết quả nâng cấp để so direct/recursive, MAE/RMSE/WAPE/Bias; chọn Validation trước khi trình bày Test.
9. Cảnh báo: chọn nhà cung cấp, lead/review và buffer. Toàn hệ thống chỉ áp dụng 100 SKU đã chọn, cần đủ coverage. Lead Time vượt phạm vi 30 ngày sẽ không tạo đề xuất thiếu căn cứ. Bảng kịch bản này chỉ dùng tham khảo; xem Tự động lập phiếu từ dự báo để chạy lập phiếu demo tại từng kho.
10. Thực nghiệm tồn kho: đổi 50%/75%/100%, xem hai chính sách, chi phí, fill rate và danh sách SKU bị loại. Tải CSV doanh thu ở Tổng quan → Báo cáo kinh doanh và đối soát ở Giao dịch kho → Báo cáo nhập – xuất – tồn; chênh lệch đối soát phải bằng 0 ở cặp có tồn đầu đã biết.

## Kịch bản Nhân viên

Đăng xuất manager rồi đăng nhập staff. Chỉ thấy bốn trang được cấp quyền và kho STR-1006. Có thể tra cứu, lập phiếu nhập/xuất/kiểm kê; không có quyền duyệt, điều chuyển, sửa danh mục/tài khoản hoặc thực nghiệm gộp. Cảnh báo cửa hàng dùng Moving Average 28 ngày tại cửa hàng. Lập phiếu rồi đăng nhập lại manager để duyệt. Staff xem lịch sử điều chuyển nhận hàng trong kho được giao.

## Câu hỏi bảo vệ nên chuẩn bị

- Mục tiêu là lượng bán ra quan sát, không phải nhu cầu tiềm ẩn. Không có nhãn mất doanh số hoặc stockout để huấn luyện classifier.
- 100 SKU giữ nguyên từ lựa chọn Train; tổng dataset vẫn 2.326 SKU và 40 cửa hàng. Không tuyên bố mô hình đã dự báo được mọi SKU hoặc riêng từng cửa hàng.
- Direct H ngày cắt các mẫu có ngày kết thúc nhãn vượt Train; recursive không nhìn actual trong horizon. Lịch sử đã xảy ra trước origin Validation/Test được phép dùng làm đầu vào, mô hình không refit bằng Test.
- Test cũ đã được xem trước nâng cấp. Thử nghiệm mới là thăm dò, không phải một holdout chưa từng sử dụng. Chọn cách dự báo bằng WAPE Validation và không ép ML thắng baseline.
- Safety stock = ceil(1,645 × std tổng lượng bán tuần trước Test × sqrt(L+R)); chỉ có bốn tuần để ước lượng nên độ tin cậy còn hạn chế.
- Order-up-to tuần dùng target = dự báo 7 ngày × (L+1) + safety; giả định mức bán tuần tiếp theo tương tự. Inventory position = on-hand + incoming. Min-Max dùng min/max cố định từ bốn tuần trước Test.
- Mô phỏng: nhận hàng đầu tuần, đặt trước bán, bán mất doanh số khi thiếu, tính holding trên tồn cuối tuần. Lead 1 tuần nghĩa là đơn đặt tuần t đến đầu tuần t+1. Không suy ra ngày thiếu chính xác từ tổng tuần.
- Chi phí giữ kho = tồn cuối tuần × giá vốn × 20%/52; shortage = lượng thiếu × giá vốn × 50%; ordering = 5 khi lượng đặt > 0. Không bao gồm mua hàng hoặc định giá pipeline cuối kỳ.
- Tồn đầu 50/75/100% là giả định (làm tròn xuống đơn vị nguyên), không phải số đo mới. 27/100 SKU đủ điều kiện không đại diện toàn ngành.

Báo cáo demo lọc ngày UTC từ mốc khởi tạo sổ. Phiếu có thể gồm nhiều SKU. Hệ thống chỉ ghi giao dịch trong kho demo. Tiền tệ và quyền phân phối dataset chưa xác minh. Giao diện dùng widget native, có mô tả biểu đồ/bảng và nhãn; không tuyên bố chứng nhận WCAG.

## Cách đọc các chỉ số

- Dashboard dùng đúng SKU/cửa hàng trong scope, ghi riêng doanh thu/bán lịch sử và tồn demo. Cảnh báo nhanh xét SKU đang kinh doanh, tồn hiện tại và ngưỡng đã lưu. Kịch bản lịch sử có tham số riêng và không sửa cấu hình.
- Trang sản phẩm có bộ lọc ngành hàng/danh mục/tồn/active. Cửa hàng chỉ liệt kê các cặp từng ghi nhận; không tìm thấy SKU chưa từng có không có nghĩa tồn 0. Xem phần mở rộng để phân biệt lịch sử bán/tồn/snapshot.
- Cảnh báo không bỏ hàng chậm bán hoặc thiếu lịch sử. Lọc rủi ro Cao/Trung bình để xử lý trước; lọc Chưa đánh giá để kiểm kê/kiểm tra dữ liệu. Đổi nhà cung cấp hoặc Lead cấu hình sẽ nạp đúng slider. Không nhập thêm SKU ngừng kinh doanh.
- Dự báo nâng cấp chọn strategy và split, xem backtest từng SKU: trục y là tổng horizon, trục x là origin. Không xem đường này như lượng bán theo từng ngày. Tổng ở đầu phần nâng cấp lấy đúng backtest đang lọc.
- Tại kỳ kiểm tra, đặt phần còn thiếu đến mục tiêu. ROP để tham khảo. Stockout day và order_in_days đều tính từ origin lịch sử, không phải lịch hiện tại.
- Phiếu tạo trước khi SKU ngừng kinh doanh sẽ không được duyệt; Quản lý có thể từ chối. Kiểm kê một SKU inactive cần kiểm tra và kích hoạt lại theo quyết định nghiệp vụ.
- Báo cáo có riêng nhập/xuất ngoài và điều chuyển vào/ra. Không trình bày tổng điều chuyển nội bộ như hàng mua mới.

## Thao tác bổ sung 21/12

Trong sidebar mở Đổi mật khẩu, nhập mật khẩu cũ và mật khẩu mới từ 8 ký tự. Trong Giao dịch kho chọn SKU đầu, thêm từng dòng theo mẫu MÃ_SKU,3. Không lặp SKU. Quản lý tra toàn bộ dòng cùng mã phiếu trước khi duyệt hoặc nhập lý do từ chối. Nếu kiểm kê báo thay đổi tồn, từ chối rồi kiểm đếm lại. Báo cáo lọc hai đầu ngày UTC, có thể bỏ trống.

Trong Dự báo chọn mã hoặc tìm theo tên. Biểu đồ ngày giữ dự báo gốc. Tại Đánh giá chọn bộ nâng cấp để xem review21 và mô phỏng inventory21. alternative21 nằm riêng trong CSV. Dashboard hiển thị Pareto trong phần sản phẩm bán chạy.


## Quy trình bổ sung hàng theo kho

Trong PowerShell ở thư mục dự án, chạy lệnh sau để mở bản sao thử nghiệm.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.smart_demo
~~~

Mỗi lần chạy tạo một thư mục riêng trong test-artifacts và in kho, nhân viên và SKU ra terminal. Cửa sổ này dùng dữ liệu giả định cho đúng một số dư thử nghiệm. Không dùng để ghi giao dịch thật. Dừng với Ctrl+C. Dùng run.bat để mở lại dữ liệu thường.

1. Đăng nhập nhân viên và quản lý ở hai phiên trình duyệt riêng. Nhân viên vào Giao dịch kho, chọn Xuất kho, tìm mã in trong terminal, nhập 40. Kiểm tra 50 → 10 rồi tạo phiếu.
2. Quản lý mở Lịch sử và duyệt phiếu, đối chiếu các dòng, xác nhận và duyệt.
3. Nhân viên mở lại Tổng quan cửa hàng → Ưu tiên nhập và phiếu chờ duyệt. Chọn SKU ở nhóm Cần xử lý. Tồn 10 chạm ngưỡng 10, mục tiêu 60 nên cần 50. Bấm **Tạo phiếu nhập** để mở Giao dịch kho. Kiểm tra kho, SKU, lượng 50 và lý do điền sẵn. Có thể sửa lượng. Chỉ khi bấm **Tạo phiếu chờ duyệt**, hệ thống mới ghi phiếu.
4. Tồn vẫn bằng 10. Phiếu chờ nhập hoặc điều chuyển đến sẽ chặn đề nghị trùng. Nếu từ chối, nhập lý do. Khi nhận đủ, quản lý xác nhận nhận hàng và duyệt. Không xác nhận nếu mới nhận một phần.
5. Mở lại Tổng quan và chọn Tất cả để xem trạng thái An toàn, tồn 60. Báo cáo nhập xuất tồn toàn kỳ của cặp này có đầu 50, nhập 50, xuất 40, cuối 60.

### Thiết lập với dữ liệu đang dùng

Quản lý chọn Tất cả, kho và SKU trong Ưu tiên nhập hoặc Bổ sung hàng theo tồn tại kho. Mở Ngưỡng theo SKU và kho. Xác minh hai mức rồi lưu. Khi đủ dữ liệu, form dùng MA 28 ngày lịch sử tại đúng kho, thời gian giao, chu kỳ kiểm tra và tồn an toàn. Mục tiêu ít nhất bằng ngưỡng cộng một. Mặc định ngưỡng chưa lưu chỉ được ước tính cho lần chạy lập phiếu. Quản lý có thể chọn áp dụng ngưỡng MA28 cho các cặp SKU–kho đủ dữ liệu và chưa có ngưỡng. Số dư chưa biết cần kiểm kê. Tồn bằng 0 vẫn được đánh dấu hết hàng khi chưa thiết lập.

Lượng cần nhập khi tồn chạm ngưỡng bằng mục tiêu trừ tồn và lượng chờ đến, chặn dưới ở 0. Chỉ tạo một phiếu đến đang chờ cho mỗi SKU và kho. Khi kho khác có dư sau khi trừ phiếu chờ xuất, quản lý có thể tạo phiếu điều chuyển thay vì nhập. Cần đặt ngưỡng ở cả hai kho. Tồn chỉ đổi khi duyệt. Phiên khác cần thao tác hoặc tải lại trang để đọc dữ liệu mới.

Các biểu đồ ML dùng số liệu lịch sử toàn hệ thống. Kịch bản tại kho dùng MA theo kho. Ngày thiếu được tính từ mốc lịch sử, không phải dự báo trực tiếp từ hôm nay.


### Liên kết các trang

- **Tổng quan** → **Kỳ bán hàng lịch sử** lọc KPI doanh thu, sản lượng, biểu đồ, ABC, top bán và báo cáo tháng theo cùng phạm vi. Tồn và phiếu chờ là số hiện tại. Muốn tra sổ kho theo ngày, mở Giao dịch kho → Báo cáo nhập – xuất – tồn, chọn ngày UTC.
- **Sản phẩm và tồn kho** → tìm SKU, chọn trạng thái và kho. Mỗi trang hiển thị tối đa 100 dòng. Bật **Hiện đủ cột** để xem ngưỡng, lượng giữ chỗ và thông tin bổ sung. CSV chứa đủ các cột và toàn bộ dòng sau lọc, kể cả các trang khác. Trong **Lịch sử và thao tác nhanh**, chọn cặp SKU và kho để xem phiếu hoặc mở form kiểm kê, nhập. Nếu chưa có tồn, kiểm kê trước.
- **Giao dịch kho** → khả dụng bằng tồn ghi nhận trừ lượng chờ xuất và chờ điều chuyển đi. Duyệt vẫn kiểm tra số dư thực tế. Nếu số dư hoặc ngưỡng đổi trong lúc mở đề xuất, quay lại cảnh báo để tạo lại bản nháp.
- **Quản trị** → để ngừng kinh doanh, bỏ chọn Đang kinh doanh, đánh dấu xác nhận và lưu. Dữ liệu phiếu cũ vẫn được giữ.
- **Dự báo** → chọn kỳ 7, 14 hoặc 30 ngày. So sánh phương pháp đang xem với phương pháp có WAPE thấp nhất trên tập xác thực cùng kỳ. Sản lượng bán là đại diện cho nhu cầu. Nếu tổng tồn không đủ độ bao phủ, không dùng tổng một phần để tính ngày thiếu.


## Tự động hóa và cách trình diễn

### Lập và duyệt phiếu tự động

1. Tại **Tổng quan**, nhấn **Lập phiếu tự động**. Cũng có thể mở trực tiếp **Giao dịch kho → Lập phiếu tự động** hoặc mục **Cảnh báo và đề xuất nhập hàng**.
2. Kiểm tra kho cần bổ sung. Chỉ khi bấm **Chạy dự báo và tự lập phiếu** hệ thống mới tạo phiếu chờ. Nhân viên chỉ được lập phiếu nhập cho kho phân công.
3. Nhấn **Xem phiếu chờ duyệt**. Quản lý đối chiếu mã phiếu, kho, người lập, từng dòng và số lượng thực tế. Xác nhận rồi nhấn **Duyệt và cập nhật tồn** khi giao dịch đã diễn ra. Nếu từ chối, ghi lý do. Có thể quay lại danh sách qua **Tổng quan → Phiếu chờ**.
4. Kiểm tra sổ trong **Giao dịch kho → Báo cáo nhập – xuất – tồn**.

Hệ thống tính MA28 theo lịch sử tại kho và dùng ngưỡng đã lưu nếu có, nếu chưa có thì mặc định ước tính theo thời gian giao, chu kỳ 7 ngày và đệm 25% cho lần chạy. Chỉ xét SKU hoạt động, có lịch sử đủ 28 ngày, lượng bán dương, tồn đã biết, nhà cung cấp hoạt động và kỳ bảo vệ không quá 30 ngày. Quản lý được ưu tiên điều chuyển nếu cả hai kho có ngưỡng đã lưu và nguồn dư đủ sau giữ chỗ; nếu không, lập phiếu nhập. Nhóm phiếu theo kho/nhà cung cấp hoặc tuyến điều chuyển. Bỏ qua SKU đã có phiếu chờ đến kho; chạy lại không tạo phiếu chờ trùng. Vào **Xem phiếu chờ duyệt** để xác nhận giao dịch thực tế. Phiếu xuất bán và kiểm kê phải có giao dịch/số đếm thực, không tự sinh từ dự báo. Dữ liệu MA28 dùng cho demo tại kho, không phân bổ kết quả ML toàn hệ thống thành doanh số từng kho. Không có chạy nền hay gửi đơn mua hàng ra ngoài.


### Kiểm tra khi trình diễn

1. Mở Tổng quan. Kỳ mặc định là 90 ngày tính tới ngày cuối dữ liệu bán (hoặc toàn bộ nếu lịch sử ngắn hơn). Trong Kỳ bán hàng lịch sử, chọn nhanh 7, 30, 90, 180, 365 ngày, toàn bộ dữ liệu hoặc tùy chỉnh từ ngày đến ngày. Các kỳ tính cả hai ngày đầu và cuối; ngày chọn không vượt phạm vi lịch sử. Kiểm tra so sánh với kỳ liền trước có cùng số ngày. Nếu vượt biên lịch sử của kho hoặc mẫu số không dương, phần trăm tương ứng được bỏ qua. Phiếu và tồn lấy số hiện hành. Nhấn Hết hàng, Sắp hết hàng, Tồn dư hoặc Phiếu chờ để mở đúng bộ lọc.
2. Ở Dự báo nhu cầu, chọn kỳ 7, 14 hoặc 30 ngày. Lần đầu hệ thống chọn SKU có tổng dự báo lớn nhất. Với cùng tổng, ưu tiên lượng bán 28 ngày cuối cao hơn rồi mã tăng dần. Dự báo 0 nằm cuối và vẫn xem được. Thử chọn SKU khác rồi đổi kỳ. Chỉ chuyển sang SKU đầu nếu chưa chủ động chọn hoặc lựa chọn không còn hợp lệ.
3. Mở Đánh giá và thực nghiệm để chọn phương pháp xem lại. Thao tác này không đổi dự báo tự động. Bảng nâng cấp là một thí nghiệm riêng.
4. Trong Tổng quan, mở Ưu tiên nhập và phiếu chờ duyệt. Chọn kho và SKU. Mục Ngưỡng theo SKU và kho hiển thị cơ sở tính. Kiểm tra lịch sử cũ có còn phù hợp trước khi lưu. Thiếu dữ liệu thì nhập ngưỡng thủ công. Các thanh trượt trong Kịch bản dự báo lịch sử ở trang cảnh báo chỉ dùng thử kịch bản lịch sử, ghi nhớ trong phiên theo nhà cung cấp.
5. Khi lập phiếu nhập, xem lượng đề nghị, nhà cung cấp và lượng chờ. Khi xuất, đối chiếu lượng khả dụng và dự kiến cần bổ sung. Khi kiểm kê, kiểm tra ghi chú tự điền và bổ sung nguyên nhân thực tế nếu biết.
6. Nếu có gợi ý điều chuyển, bấm để mở phiếu điền sẵn, kiểm tra cả hai kho, gửi chờ duyệt rồi xác nhận khi phù hợp. Mở trang hoặc đổi lọc không tạo phiếu. Phiếu đề xuất có thể giảm lượng nhưng không được vượt phần thiếu.
7. Mở báo cáo nhập xuất tồn, lọc kho và kỳ, đối chiếu số dư rồi tải CSV. Tên gồm loại báo cáo, phạm vi và ngày xuất hoặc hai mốc báo cáo. Giá trị đầu/cuối để mở đại diện toàn bộ phần dữ liệu tương ứng.

### Phân loại tồn và xác nhận nhanh

- Trong **Lập phiếu tự động**, quản lý chọn kho và bật **Áp dụng ngưỡng MA28 cho mã đủ dữ liệu chưa có ngưỡng**. Thao tác lưu ngưỡng còn thiếu cho cả hàng không cần nhập, giữ nguyên ngưỡng đã lưu; giúp nhận diện sắp hết hàng và tồn dư. Không coi tồn chưa biết là 0 hoặc tạo số liệu bán giả. SKU thiếu lịch sử vẫn cần xác nhận ngưỡng thủ công.
- Chế độ mặc định lập phiếu chờ duyệt. Trong **Lịch sử và duyệt phiếu**, mở **Duyệt hàng loạt phiếu nhập và điều chuyển**, chọn phiếu, kiểm tra đủ hàng, xác nhận và duyệt. Ghi tồn toàn bộ hoặc hoàn tác toàn bộ nếu có lỗi.
- Chỉ khi trình diễn trên kho demo, quản lý có thể bật **Mô phỏng đã giao nhận đủ hàng và cập nhật tồn ngay** để tạo và ghi sổ các phiếu mới trong một lần chạy. Phiếu được đánh dấu mô phỏng; không duyệt các phiếu cũ hoặc tạo phiếu xuất bán từ dự báo.
