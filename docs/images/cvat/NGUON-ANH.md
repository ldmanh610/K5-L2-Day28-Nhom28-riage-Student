# Nguồn ảnh CVAT

## `sau-loai-loi-pandaset.png`

- **Dữ liệu:** PandaSet, cảnh 091, frame 0–19 (LiDAR và cuboid). Bản lấy từ mirror Hugging Face `georghess/pandaset`.
- **Bản quyền:** PandaSet © Hesai & Scale AI, phát hành theo giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Trích dẫn:** Xiao et al., "PandaSet: Advanced Sensor Suite Dataset for Autonomous Driving", IEEE ITSC 2021.
- **Cách tạo:** nạp LiDAR và cuboid vào CVAT 3D 2.85.0 chạy cục bộ. Nhãn gốc là `nhan`. Bản sao `v2` có sáu lỗi được cấy tay: bỏ một xe (miss), thêm một hộp ma (fp), đổi danh tính hai xe từ frame 12 (id), đổi lớp Car thành Truck (cls), xoay hướng 180° (yaw), phóng kích thước (size). Sau đó chụp màn hình, cắt khung và thêm vòng số vàng.
- **Đã sửa đổi so với bản gốc:** cấy lỗi, cắt ảnh, thêm chú thích. Lỗi là giả, không phải lỗi của bộ PandaSet.
- **Không chứa:** dữ liệu VinFast, đáp án của lab, ảnh camera.

## `giao-dien-error-triage-that.png` và `hinh-dang-nguyen-nhan-that.png`

- **Dữ liệu:** PandaSet, cảnh 091, frame 0–79 (LiDAR và cuboid), cùng nguồn và giấy phép CC BY 4.0 như trên.
- **Cách tạo:** dựng một gói `student_pack` minh họa từ cảnh này: chia thành bốn sequence, tạo dự đoán v1/v2 từ nhãn rồi cấy có chủ đích bốn kiểu lỗi (PRC quanh khoảng đứt dữ liệu, LBL, MDL, SNS). Mở gói bằng chính `error_triage.html` của lab, chụp màn hình thẻ 2 và thẻ 3, cắt khung và thêm vòng số vàng.
- **Đã sửa đổi so với bản gốc:** dự đoán và lỗi là giả, không phải lỗi của bộ PandaSet hay của mô hình thật. Gói minh họa không nằm trong repo.
- **Không chứa:** dữ liệu VinFast, đáp án của lab, ảnh camera.
