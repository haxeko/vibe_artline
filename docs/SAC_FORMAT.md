# SAC — String Art Code, phiên bản 1

Định dạng tệp mà phần mềm (`software/artline`) xuất ra và firmware đọc để chạy máy.

**Nguyên tắc thiết kế:** tệp chỉ mô tả *cái gì* (đi tới đinh nào), còn *làm thế nào* (quay bao nhiêu bước, hạ/nâng ống chỉ ra sao) là việc của firmware, dựa trên số liệu hiệu chuẩn lưu trong máy. Nhờ vậy:

- tệp rất nhỏ (≈ 6 byte/đường, 4.000 đường ≈ 24 KB, đọc thẳng từ thẻ SD hoặc LittleFS);
- cùng một tệp chạy được trên mọi máy dùng cùng loại tấm gỗ, sau khi máy hiệu chuẩn lại vẫn không phải xuất lại tệp;
- firmware biết trước toàn bộ chuỗi đinh, nên tính được trước số vòng quấn trên từng đinh, chiều dài chỉ và thời gian còn lại.

Khi cần chạy máy bằng firmware CNC có sẵn (FluidNC), phần mềm xuất thêm G-code, trong đó macro quấn đã được bung ra sẵn trên PC (`artline.export.to_gcode`).

## Cấu trúc

```
;SAC 1
;BOARD pins=300 diameter_mm=500 nail_mm=1.4 start_deg=90 numbering=cw
;THREAD diameter_mm=0.25 color=#000000
;STATS lines=1593 thread_m=613.4 est_min=72
;CRC32 f70f5246
TIE 0
W 136
W 37
...
END
```

- Văn bản ASCII, mỗi lệnh một dòng, kết thúc bằng `\n`. Dòng trống được bỏ qua.
- Dòng bắt đầu bằng `;` là **header/chú thích**. Dạng `;KEY k=v k=v ...`. Firmware bỏ qua những khóa mà nó không biết.
- Các dòng còn lại là **lệnh**. Lệnh không nhận ra → firmware từ chối cả tệp, không chạy dở.

## Header

| Khóa | Bắt buộc | Ý nghĩa |
|---|---|---|
| `;SAC 1` | có, dòng đầu | phiên bản định dạng |
| `;BOARD pins=N diameter_mm=D nail_mm=d start_deg=a numbering=cw\|ccw` | có | tấm gỗ mà chuỗi được tính cho. Firmware **so `pins` với số đinh đo được khi khảo sát bàn** và từ chối nếu lệch |
| `;THREAD diameter_mm=t color=#rrggbb` | không | để hiển thị và ước lượng |
| `;STATS lines=L thread_m=M est_min=T` | không | để hiển thị và kiểm tra cuộn chỉ còn đủ không |
| `;CRC32 xxxxxxxx` | nên có | CRC-32 (zlib/IEEE) của **toàn bộ phần thân**, tức mọi dòng lệnh, mỗi dòng giữ nguyên `\n`. Firmware đọc trước một lượt để kiểm tra rồi mới chạy |

## Lệnh

| Lệnh | Tham số | Firmware làm gì |
|---|---|---|
| `TIE p` | đinh `p` | đưa đinh `p` tới trước ống chỉ rồi **dừng chờ**. Người vận hành buộc đầu chỉ vào đinh và bấm Start. Luôn là lệnh đầu tiên |
| `W p` | đinh `p` | **quay bàn tới đinh `p` theo đường ngắn nhất rồi quấn** (chạy macro quấn, xem `DESIGN.md` §4.3). Mỗi `W` là một đường chỉ |
| `PAUSE [text]` | chuỗi tùy ý | nâng ống chỉ, dừng chờ, hiện `text` |
| `COLOR #rrggbb` | màu | như `PAUSE` nhưng báo thay chỉ màu khác (tranh nhiều màu) |
| `END` | – | nâng ống chỉ, dừng, báo xong. Sau `END` không được có lệnh nào |

Dự phòng cho bản sau: `W p CW|CCW` để ép chiều quấn. Với `W p` không ghi chiều, chiều quấn do chiều quay của bàn quyết định.

## Chỉ số dòng và chạy tiếp

Firmware đánh số các lệnh `W` từ 1. Tiến độ lưu trong NVS là cặp `(CRC32 của tệp, chỉ số W đang làm, cờ đã xác minh vị trí)`. Khi khởi động lại, nếu CRC khớp thì chạy tiếp từ lệnh đó. Nếu điện bị cắt giữa lúc bàn đang quay, firmware đặt cờ "chưa xác minh" và bắt buộc homing hoặc dò lại đinh trước khi chạy tiếp (cách làm học từ ChanchalSakardeQH/StringArt-CNC).

## Ví dụ phân tích (C, trên ESP32)

```c
// line: một dòng đã bỏ '\n'. Trả về false nếu lệnh không hợp lệ.
bool sac_parse_line(const char *line, sac_cmd_t *out) {
    while (*line == ' ' || *line == '\t') line++;
    if (*line == '\0' || *line == ';') { out->op = SAC_NOP; return true; }
    char op[8]; int pin;
    if (sscanf(line, "%7s %d", op, &pin) == 2 && (!strcmp(op, "W") || !strcmp(op, "TIE"))) {
        out->op = (op[0] == 'W') ? SAC_WRAP : SAC_TIE;
        out->pin = pin;                       // kiểm tra 0 <= pin < board.pins ở tầng trên
        return true;
    }
    if (!strncmp(line, "END", 3))   { out->op = SAC_END;   return true; }
    if (!strncmp(line, "PAUSE", 5)) { out->op = SAC_PAUSE; return true; }
    if (!strncmp(line, "COLOR", 5)) { out->op = SAC_COLOR; return true; }
    return false;
}
```

Bản Python tương đương dùng để kiểm thử: `artline.export.parse_sac`.
