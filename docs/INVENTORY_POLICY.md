# Chính sách tồn kho

Tại kỳ kiểm tra, vị thế bằng tồn cộng hàng đang về (không mô hình hóa nợ đơn). Mục tiêu S bằng tổng dự báo trong L ngày giao và R ngày kiểm tra cộng tồn an toàn, làm tròn lên. Đặt ngay max(0, S − vị thế). ROP bằng dự báo L ngày cộng đệm, là mốc tham khảo. Hàm recommendation vẫn hỗ trợ quy tắc ROP cũ. Giao diện dùng kiểm tra định kỳ, đệm theo tỷ lệ. Ngày chạm 0 khi tổng tích lũy ≥ tồn, thiếu khi > tồn. Không cộng hàng chưa biết ngày đến để tính rủi ro. Đây là quy tắc, không ước lượng xác suất.

inventory21 dùng 27 SKU đủ tồn, chi phí dương và bao phủ ít nhất 80% kho bán gần đây. Nhận, đặt, bán rồi tính phí. Đệm = ceil(1,645 × độ lệch chuẩn mẫu của 4 tổng tuần trước Test × √2). Giả định L = R = 1 tuần. Dùng 6 mốc có cả dự báo 7 và 14 ngày, quyết định theo tổng 14 ngày, bán theo thực tế 7 ngày. Min-Max dùng trung bình trước Test. Tồn đầu thử 50/75/100%.

Với 100% tồn và đệ quy, trên 921 đơn vị, MA thiếu 4, 11 lần đặt, chi phí 1640,17. LightGBM thiếu 1, 10 lần đặt, chi phí 1569,74. Chi phí thiếu giảm 75,90 và phí đặt giảm 5, vượt mức tăng giữ kho 10,47. WAPE toàn nhóm không tối thiểu hóa chi phí nhóm nhỏ. Chi phí = tồn cuối tuần × giá vốn × 20% / 52 + thiếu × giá vốn × 50% + 5 mỗi lần đặt. Fill rate = lượng đáp ứng / tổng bán quan sát. Không định giá hàng về sau kỳ.

sensitivity21 dùng đối chứng cũ 7 tuần, nhân dự báo tuần theo kỳ bảo vệ. MA cơ sở 1824,87, bỏ đệm 1792,98, giao 2 tuần 1951,61, giữ kho 30% 2659,20, thiếu 100% 1926,07. Không so trực tiếp hai kỳ hoặc suy ra tiết kiệm thực tế.


## Ngưỡng vận hành và điều chuyển

Khi có lịch sử tại kho từ ít nhất 28 ngày trước tính cả ngày cuối, bán dương trong cửa sổ và nhà cung cấp hoạt động, đặt d bằng tổng bán 28 ngày chia 28, L là thời gian giao đã cấu hình, R mặc định 7 ngày. Đệm B = ceil(0,25 × d × (L + R)). Mức tối thiểu gợi ý = ceil(d × L) + B. Mục tiêu = ceil(d × (L + R)) + B, tối thiểu cao hơn ngưỡng một đơn vị. Đây là gợi ý cần quản lý xác nhận. Ngưỡng đã lưu được ưu tiên. Không suy ra nhu cầu hiện tại từ chuỗi gộp.

Khi tồn ≤ ngưỡng, phần thiếu bằng max(0, mục tiêu − tồn − chờ đến). Không cộng hàng chờ vào số dư. Lượng dư an toàn = max(0, tồn − mục tiêu − chờ đi). Chọn kho có dư lớn nhất, đề nghị min(dư, thiếu). Bảng suggested_transfers chỉ lưu mã dòng tham chiếu movements khi người dùng gửi phiếu từ gợi ý. Lúc duyệt, kiểm tra lại mục tiêu hai kho và lượng giữ chỗ khác. Nếu không còn đủ điều kiện thì không cập nhật tồn.
