# vibe_artline

Máy tự động căng chỉ làm tranh chỉ (string art) trên tấm gỗ tròn đã đóng đinh sẵn.

| Tài liệu | Nội dung |
|---|---|
| [docs/DESIGN.md](docs/DESIGN.md) | Thiết kế ý tưởng: cơ khí, mạch điều khiển (ESP32-S3 + TMC2209), firmware, phần mềm, kế hoạch triển khai, tham khảo GitHub |
| [docs/SAC_FORMAT.md](docs/SAC_FORMAT.md) | Định dạng mã máy `.sac` mà firmware đọc |
| [software/](software/) | `artline`: chuyển ảnh thành chuỗi đinh (`.sac`, G-code FluidNC, danh sách quấn tay, ảnh xem trước) |

## Chạy thử phần mềm

```bash
cd software
pip install -r requirements.txt
python -m artline.cli anh.jpg -o out/ --pins 300 --diameter 500 --thread 0.25 --gcode
python -m pytest -q tests
```

Kết quả nằm trong `out/`: `job.sac`, `job.gcode`, `pins.txt`, `preview.png`, `compare.png`, `stats.json`.
