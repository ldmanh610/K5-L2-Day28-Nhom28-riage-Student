# Quy định làm bài · Day 28

- **Dữ liệu VinFast (theo thỏa thuận bảo mật):** không chụp, không chia sẻ, không nộp file/ảnh/nhãn VinFast; báo cáo chỉ ghi số tổng hợp.
- `student_pack/` nằm trong `.gitignore`; không commit, không gửi qua chat, không chép sang máy ngoài nhóm. Hết buổi thì xóa bản giải nén nếu coach yêu cầu.
- Không đưa ảnh chụp màn hình trình xem BEV hay bản đồ nhiệt vào slide, báo cáo hay kênh chat. Cần minh họa thì mở `error_triage.html` trực tiếp khi trình bày.
- Công cụ AI chỉ dùng khi coach cho phép, và chỉ trên số liệu tổng hợp. Không tải gói, ảnh hay số liệu từng hộp lên công cụ AI bên ngoài. Nếu dùng, ghi cách nhóm kiểm lại gợi ý.
- Dùng owner, quyền đọc của coach và phương án repo bài nộp do Key Coach xác nhận. Xem [Bước 0](SUBMISSION.md#bước-0--tạo-repo-nhóm). Giữ hồ sơ có số liệu theo episode hoặc track trong kênh nội bộ được lớp duyệt.
- Không có nhãn chuẩn. Không xin đáp án; không suy ra nhãn sạch từ nguồn khác. Nếu `python check_setup.py` báo tệp ngoài danh sách phát, dừng và báo coach.
- Mẫu 40 episode cố định theo mã nhóm. Chọn mã ở phút 10 và giữ nguyên; `sample40.json` phải trùng với mẫu `error_triage.html` hiện.
- Mỗi `evidence` trong `triage.json` có ít nhất một con số. Khi hai giả thuyết cùng khớp, nêu cả hai và phép đo phân biệt chúng.
- Sửa nhãn tối đa 30 thao tác, dựa trên điểm LiDAR, không dựa trên việc làm nhãn khớp dự đoán v2. `fixes.csv` nộp **một lần** ở phút 110; coach chấm một lần và chỉ trả điểm tổng hợp.
- Ghi họ tên và MSSV trong `TEAM.md` và báo cáo cá nhân của repo nộp được lớp cấp quyền. Dùng mã vai trong dữ liệu thực hành.
