# Máy căng chỉ tự động cho tranh chỉ (string art): thiết kế ý tưởng

> Phạm vi: máy tự động căng **một sợi chỉ liên tục** quanh các đinh đã đóng sẵn trên **tấm gỗ tròn**, gồm 4 phần: cơ khí, mạch điều khiển, firmware, và phần mềm chuyển ảnh thành mã cho firmware đọc.
> Phần mềm chuyển đổi đã có bản mẫu chạy được trong `software/` (xem §7). Định dạng mã máy: [`SAC_FORMAT.md`](SAC_FORMAT.md).

---

## 0. Tóm tắt các quyết định chính

| Hạng mục | Lựa chọn | Lý do chính |
|---|---|---|
| Động học | **Bàn xoay + đầu cấp chỉ đứng yên có 2 trục nhỏ (R hướng kính, Z đứng)** | Tấm gỗ tròn với đinh ở mép là bài toán 1 trục quay. Chỉ tự kéo thành dây cung khi bàn quay, nên không cần gantry XY. Đây cũng là cách của Barton Dring, ChanchalSakardeQH, Sacsitha, WiIdStorm |
| Truyền động bàn | NEMA17 + **đai GT2 quấn quanh mâm Ø300** (tỉ số ≈ 23,6:1) | ≈ 251 bước/đinh, sai số ở mép ≈ 0,02 mm, khe hở (backlash) thấp khi quấn đổi chiều liên tục |
| Đầu quấn | Ống kim inox Ø2 mm, chu trình **"vượt qua – hạ – ra – quét ngược – vào – nâng"** | Ống chỉ vẽ một hình chữ U quanh đinh. Bàn xoay đảm nhận chuyển động tiếp tuyến |
| Chống sai đinh | **Lấy chính các đinh làm thước đo**: cảm biến quang phản xạ nhìn mũ đinh, có bước khảo sát bàn | Tấm gỗ đóng tay nên đinh không đều. Đo vị trí từng đinh thì vừa khử sai số chia, vừa phát hiện mất bước |
| MCU / driver | ESP32-S3 + 3× TMC2209 (UART) | Có WiFi để tải job và xem tiến độ. Phát xung STEP bằng phần cứng (RMT/MCPWM). Driver êm, có StallGuard |
| Firmware | Giai đoạn 1: **FluidNC + G-code** (chạy ngay). Giai đoạn 2: **firmware riêng đọc tệp SAC** | Giai đoạn 1 để kiểm chứng cơ khí. Giai đoạn 2 để có vòng kín theo đinh, chạy tiếp sau mất điện và cảm biến chỉ |
| Mã máy | **SAC**: `TIE p`, `W p`, `PAUSE`, `COLOR`, `END` + CRC32 | Tệp chỉ nói đi tới đinh nào, macro quấn nằm trong firmware theo hiệu chuẩn của máy |
| Thuật toán ảnh | Tham lam (greedy) với **mô hình vật lý độ phủ chỉ**, sai số theo độ sáng cảm nhận, ràng buộc của máy | Tự dừng khi tranh "đủ mực", tôn trọng số vòng tối đa mỗi đinh chứa được |

---

## 1. Bài toán và thông số mục tiêu

**Đầu vào:** một tấm gỗ tròn đã đóng sẵn N đinh quanh mép, và một bức ảnh.
**Đầu ra:** tấm gỗ có một sợi chỉ liên tục căng lần lượt qua các đinh theo chuỗi `p0 → p1 → … → pL`.

Thông số tham chiếu dùng cho mọi tính toán trong tài liệu (thay bằng số đo tấm gỗ thực tế):

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| Đường kính vòng tâm đinh D | 500 mm | |
| Số đinh N | 300 | bước đinh 5,24 mm = 1,2° |
| Đinh | có mũ, thân Ø1,2–1,5 mm, phần thân lộ ra 10–15 mm | **đinh phải có mũ**, nếu không chỉ tuột (Chanchal ghi rõ điều này) |
| Chỉ | polyester/cotton đen 0,15–0,35 mm | |
| Số đường | 1.000–3.000 | thuật toán tự quyết theo độ dày chỉ (§7.5) |
| Chiều dài chỉ | 400–1.100 m | trung bình ≈ 0,77·D mỗi đường |
| Thời gian | 1–2 giờ | giả định 1,6 s/lần quấn + quay 180°/s |

**Ràng buộc vật lý quan trọng, nên đưa vào ngay từ thiết kế:**

1. **Sức chứa của đinh.** Mỗi lần quấn chồng thêm chỉ lên thân đinh. Số vòng tối đa xấp xỉ `chiều cao thân lộ ra / (2 × đường kính chỉ)`. Với thân 12 mm và chỉ 0,25 mm thì khoảng 25 vòng. Phần mềm phải giới hạn số vòng này, và firmware nên nâng dần độ cao quấn theo số vòng đã có trên đinh đó (§6.4).
2. **Đường quá ngắn** (hai đinh gần nhau) gần như không đóng góp cho ảnh mà lại khó quấn, nên đặt khoảng cách tối thiểu ≈ N/15 đinh.
3. **Tấm gỗ đóng tay thì đinh không đều**, có thể lệch tâm. Máy phải đo, không được giả định lưới đều.

---

## 2. Tham khảo từ GitHub và các dự án đã làm

### 2.1 Máy căng chỉ

| Dự án | Cơ khí | Điều khiển | Điều đáng học |
|---|---|---|---|
| [ChanchalSakardeQH/StringArt-CNC…](https://github.com/ChanchalSakardeQH/StringArt-CNC-USING-28BYJ48-EPS8266-SG90) | Đĩa đinh xoay bằng 28BYJ-48, 1 servo SG90 lắc ống chỉ | ESP8266, web UI chạy ngay trên chip, OLED | **Chu trình quấn bằng 1 servo**: đĩa chạy quá đinh → ống vào → đĩa quét ngược qua đinh → ống ra. **Chiều quấn đi theo chiều bàn vừa quay**. Lưu tiến độ 2 lần mỗi đinh để chạy tiếp sau mất điện. Hiệu chuẩn số bước/vòng (64:1 danh định so với 63,68:1 thực tế, lệch ≈ 1,8°/vòng). "Checkpoint" hỏi người dùng để học sai số. Liệt kê rõ hạn chế: động cơ không cảm nhận được mất bước |
| Barton Dring, [Hackaday 2019](https://hackaday.com/2019/02/23/polar-platform-spins-out-intricate-string-art-portraits) | Bàn xoay lớn + tay cấp chỉ ra/vào | ESP32 + G-code qua WiFi ([Grbl_ESP32](https://github.com/bdring/Grbl_Esp32), nay là [FluidNC](https://github.com/bdring/FluidNC)) | Coi máy như một CNC để tái dùng firmware có sẵn. **Đinh cắm nghiêng nên chỉ tự tìm độ cao, không cần trục Z**. Con lăn ép chỉ ở bản đầu hóa ra không cần |
| [WiIdStorm/String-Art-Machine](https://github.com/WiIdStorm/String-Art-Machine) | Bàn xoay + cơ cấu khoan/đóng đinh tự động | ESP32-WROOM, NEMA23 vòng kín (có encoder), endstop quang | Dùng vòng kín để không mất bước, homing quang. Tách nguồn động lực và nguồn logic, chuyển mức 5 V sang 3,3 V |
| [aadithkichu/String-Art-Machine](https://github.com/aadithkichu/String-Art-Machine) | Bước + servo | ESP32 + AccelStepper, web UI | Đọc lệnh từ tệp, **lưu trạng thái vào NVS để chạy tiếp** |
| [Sacsitha/String-art-machine](https://github.com/Sacsitha/String-art-machine) | Bàn 300 đinh xoay | ESP32/Mega, A4988/DRV8825 | Cảm biến Hall để về gốc. LED WS2812 ở từng đinh để chỉ đinh kế tiếp (cũng hữu ích khi quấn tay) |
| [kodell80305/three-in-one-robot](https://github.com/kodell80305/three-in-one-robot) | Mâm xoay dùng vòng bi lazy-susan + bánh răng lớn, thiết kế tham số hóa (Fusion 360) | – | Một mâm xoay dùng chung cho nhiều loại robot. Tham số hóa độ cao mâm, bánh răng và động cơ |
| [loiclegault/StringUs](https://github.com/loiclegault/StringUs) | Tay SCARA | – | Phương án tay robot: linh hoạt nhưng phức tạp hơn nhiều so với bàn xoay |
| [JaroslawMatlak/StringArtCncFeeder](https://github.com/JaroslawMatlak/StringArtCncFeeder) | Máy CNC có sẵn | G-code | Xuất G-code cho CNC kéo chỉ |
| [Hackaday 2020](https://hackaday.com/2020/12/11/cnc-router-frame-repurposed-for-colorful-string-art-bot), [Hackaday 2023 (Paul MH)](https://hackaday.com/2023/09/27/string-art-build-uses-cnc-to-make-stringy-art) | Khung CNC/gantry, tự đóng đinh | – | Tự đóng đinh là phần khó và kém tin cậy nhất. **Tấm gỗ của bạn đã đóng đinh sẵn nên tránh được rủi ro lớn nhất này** |
| [quintindunn/StringArtRobot](https://github.com/quintindunn/StringArtRobot) | Gỗ + in 3D, kim may 40 mm, servo MG996R | Arduino Uno + TMC2209 | Linh kiện rẻ, dễ mua |

### 2.2 Thuật toán chuyển ảnh

| Dự án | Ý chính |
|---|---|
| [kaspar98/StringArt](https://github.com/kaspar98/StringArt) | Tham lam: tại đinh hiện tại, chọn đường làm giảm bình phương sai số nhiều nhất, dừng khi không còn đường nào cải thiện. Có thể chọn ngẫu nhiên một phần đinh để tăng tốc |
| [callummcdougall/computational-thread-art](https://github.com/callummcdougall/computational-thread-art) | Hàm phạt có **lightness penalty**, **bản đồ trọng số quan trọng** (importance map) và chuẩn hóa theo độ dài. Theo dõi **mặt quấn của từng móc**. Khuyên dưới 3.500 đường cho tranh thật. Có bản nhiều màu |
| [birsakm/StringArt](https://github.com/birsakm/StringArt) (Birsak et al., Eurographics 2018) | Bài báo nền tảng: tối ưu rời rạc trên ảnh độ phân giải cao, so sánh ở độ phân giải thấp (siêu lấy mẫu). Dùng robot công nghiệp để căng chỉ |
| [a-m-farahani/StringArt](https://github.com/a-m-farahani/StringArt) | Theo Birsak. **Thêm nhiễu vào vị trí đinh để giảm moiré** (tấm gỗ đóng tay vốn đã có "nhiễu" tự nhiên) |
| [halfmonty/StringArtGenerator](https://github.com/halfmonty/StringArtGenerator), [piellardj/image-stylization-threading](https://github.com/piellardj/image-stylization-threading) | Chạy trên trình duyệt. Hướng tới việc nhúng bộ chuyển đổi vào web UI của máy |

---

## 3. Kiến trúc tổng thể

```mermaid
flowchart LR
  subgraph PC["PC / điện thoại"]
    IMG[Ảnh] --> CONV["artline<br/>ảnh → chuỗi đinh"] --> SAC[("job.sac<br/>(hoặc job.gcode)")]
    SURV[("pin_angles.csv<br/>từ khảo sát bàn")] --> CONV
  end
  SAC -- "WiFi / thẻ SD" --> FW
  subgraph CTRL["Bộ điều khiển ESP32-S3"]
    FW["Firmware<br/>job runner + macro quấn<br/>+ vòng kín theo đinh"] --> DRV["3× TMC2209"]
    SENS["Cảm biến: mũ đinh (analog),<br/>home Hall, bánh đo chỉ AS5600,<br/>dancer, E-stop"] --> FW
    FW -- "khảo sát bàn" --> SURV
  end
  DRV --> MT["θ: NEMA17 + đai GT2<br/>quay mâm + tấm gỗ"]
  DRV --> MR["R: trục hướng kính"]
  DRV --> MZ["Z: trục đứng"]
  MR --> HEAD["Đầu cấp chỉ<br/>ống kim inox"]
  MZ --> HEAD
  SPOOL["Cuộn chỉ → đĩa căng → dancer → bánh đo"] --> HEAD
```

Luồng làm việc:

1. **Lắp tấm gỗ** lên mâm (đồng tâm), rồi **Home**.
2. **Khảo sát bàn** (chỉ làm một lần cho mỗi tấm gỗ): máy quay chậm một vòng, đo góc thật của từng đinh, rồi xuất `pin_angles.csv`.
3. **Chuyển ảnh** trên PC bằng `artline --pin-angles pin_angles.csv` để được `job.sac`, rồi tải lên máy.
4. **Chạy**: máy dừng ở `TIE` để buộc đầu chỉ, sau đó tự chạy và có thể chạy tiếp sau khi mất điện. Xong thì người vận hành buộc nút cuối.

---

## 4. Cơ khí

### 4.1 Chọn phương án động học

| Phương án | Ưu | Nhược | Kết luận |
|---|---|---|---|
| **A. Bàn xoay + đầu cố định (R, Z)** | 1 trục lớn + 2 trục nhỏ. Chỉ tự thành dây cung. Cuộn chỉ đứng yên. Gọn | Phải quay tấm gỗ nặng (quán tính). Cần gá đồng tâm | **Chọn** |
| B. Gantry XY(Z) trên tấm gỗ đứng yên | Tái dùng CNC/máy in 3D có sẵn. Hợp với tấm gỗ vuông | Đầu kéo chỉ đi ngang qua lớp chỉ đã căng, dễ vướng. Khung phải lớn hơn tấm gỗ | Phương án dự phòng nếu đã có sẵn CNC |
| C. Tay SCARA / robot | Linh hoạt | Đắt, khó đạt độ chính xác ở bán kính 250 mm | Không |
| D. Cánh tay quay quanh tấm gỗ đứng yên | Không phải quay tấm gỗ | Cuộn chỉ phải quay theo tay, cần vành răng lớn | Chỉ khi tấm gỗ rất lớn (> 1 m) |

### 4.2 Bàn xoay

```
                 ┌──────── tấm gỗ Ø540, đinh ở Ø500 ─────────┐
                 │  ●  ●  ●  ●  ●  ●  ●  ●  ●  ●  ●  ●  ●  ●  │
                 └───────┬─────────────────────────┬──────────┘
          kẹp 3 chấu ──► │      mâm MDF/nhôm Ø300   │ ◄── đai GT2 dán quanh mép mâm (răng hướng ra)
                         └────────────┬─────────────┘
                     vòng bi lazy-susan Ø300 / trục giữa + 2× 6202
        NEMA17 + puly 20T ──(ôm đai, 2 puly dẫn hướng)
        nam châm dưới mâm ──► cảm biến Hall (home, 1 xung/vòng)
```

- **Gá tấm gỗ:** sai tâm e sẽ làm ống chỉ lệch hướng kính ±e so với đinh. Dùng **kẹp 3 chấu tự định tâm** ép vào mép tấm gỗ (như mâm cặp tiện, in 3D + vít me), hoặc chốt côn vào lỗ tâm nếu tấm gỗ có lỗ. Mục tiêu e < 0,5 mm.
- **Đỡ phẳng:** độ đảo mặt phẳng ảnh hưởng trực tiếp đến độ cao Z của ống chỉ so với mũ đinh. Nên thêm 2–3 bánh xe V (loại dùng cho máy in 3D) đỡ dưới mép tấm gỗ gần chỗ đặt đầu quấn.
- **Truyền động:** đai GT2 dán quanh mâm Ø300 có chu vi 942 mm, tương đương 471 răng. Puly động cơ 20T cho tỉ số ≈ 23,56:1.
  - 200 bước × 16 vi bước × 23,56 = **75.398 bước/vòng**, tức **251 bước mỗi đinh** (N=300), độ phân giải ở mép ≈ 0,02 mm.
  - Quay 180°/s thì tốc độ xung là 37,7 kHz (16 vi bước) và động cơ quay 707 v/ph. ESP32 phát xung bằng phần cứng làm được. Có thể hạ xuống 8 vi bước.
  - Không nên dùng hộp số hành tinh thường: khe hở 0,5–1° tương đương gần một bước đinh, mà chu trình quấn lại đổi chiều liên tục.
- **Mômen:** tấm gỗ ply Ø540×15 mm ≈ 2,1 kg, mâm ≈ 0,6 kg, quán tính J ≈ 0,082 kg·m². Tăng tốc 360°/s² cần 0,52 N·m ở mâm, tức 0,022 N·m ở động cơ. NEMA17 0,45 N·m dư nhiều cho ma sát và đai.

### 4.3 Đầu quấn chỉ và chu trình quấn

**Cấu tạo:** ống kim inox (ngoài Ø1,6–2 mm, trong ≥ 1 mm), **đầu ống loe nhẹ và đánh bóng** (hoặc gắn khoen sứ) để chỉ không bị xơ. Ống chúc xuống 30–45°, đặt trên 2 trục nhỏ:

- **R (hướng kính):** hành trình 15 mm, ray MGN9 + NEMA8/NEMA11 vít me, hoặc servo + thanh răng (bản rẻ).
- **Z (đứng):** hành trình 20 mm, cùng kiểu. Độ cao quấn nằm giữa mặt gỗ và mũ đinh.

> Bản rẻ nhất (giống Chanchal): **1 servo** lắc ống theo cung "ra và xuống". Bản của Barton Dring: **đinh cắm nghiêng** để bỏ trục Z. Vì tấm gỗ của bạn đã đóng đinh sẵn (thường là đinh thẳng đứng), nên giữ trục Z.

**Chu trình quấn một đinh k** (vẽ trong hệ quy chiếu của tấm gỗ, vì máy thật quay tấm gỗ còn ống chỉ đứng yên):

```
                 bên trong vòng đinh (vùng tranh, chỉ tới từ đinh trước)
   ───●──────────────●──────────────●───   vòng đinh
     k+1     ①↓      k      ④↑     k-1
             ②↓              ↑
              └──────③───────┘             bên ngoài vòng đinh (R = +6 mm)
```

| Pha | Trục chạy | Mô tả |
|---|---|---|
| Di chuyển | θ | Ống ở **trên mũ đinh** (Z cao), R = 0 (đúng bán kính vòng đinh). Bàn quay theo **đường ngắn nhất** tới khi đinh k **vượt qua** ống chỉ nửa bước đinh. Dây cung từ đinh trước tới ống nằm trọn trong vòng tròn, nên không vướng đinh nào |
| ① Hạ | Z | Hạ ống vào khe giữa đinh k và đinh kế sau, tới độ cao quấn |
| ② Ra | R | Đưa ống ra ngoài vòng đinh (≈ 6 mm) |
| ③ Quét ngược | θ | Quay bàn ngược lại **một bước đinh**. Đinh k đi qua phía trong ống chỉ, chỉ ôm mặt ngoài của đinh |
| ④ Vào | R | Đưa ống vào lại qua khe ở phía bên kia đinh k |
| ⑤ Nâng | Z | Nâng ống lên trên mũ đinh. Chỉ đã ôm đinh k khoảng 180° trở lên |

- Chiều quấn đi theo chiều quay vừa rồi (học từ Chanchal: quấn cố định một chiều thì một nửa số trường hợp sẽ tuột chỉ).
- Ngay sau khi nâng, đoạn chỉ từ đinh k lên ống chỉ rất dốc và kéo chỉ lên phía mũ đinh, nên **mũ đinh là bắt buộc**, và Z di chuyển chỉ nên cao hơn mũ đinh 2–4 mm.
- Thời gian mỗi lần quấn ước khoảng 1,2–2 s, gồm cả thời gian chờ bàn hết rung (Chanchal: nếu chỉ bị giật thì tăng thời gian chờ trước).

### 4.4 Đường chỉ, căng chỉ và đo chỉ

```
cuộn côn (trục đứng) → khoen sứ → đĩa căng lò xo (kiểu máy may) → tay dancer (lò xo + công tắc/hall)
      → bánh đo Ø20 + nam châm + AS5600 → khoen → ống kim
```

- **Lực căng** khoảng 50–150 gf, chỉnh bằng đĩa căng. Lực đủ để chỉ nằm thẳng nhưng không làm cong đinh. Chanchal khuyên căng nhẹ ở cuộn.
- **Dancer** hấp thụ chỗ chùng và giật trong chu trình quấn. Khi dancer chạm hành trình dưới (chỉ chùng hẳn) thì nghi đứt chỉ.
- **Bánh đo + AS5600** (12 bit): mỗi đường, chiều dài chỉ kéo ra phải xấp xỉ dây cung cộng thêm phần quấn quanh đinh. Bằng 0 nghĩa là đứt chỉ hoặc chỉ không ra. Lệch nhiều nghĩa là tuột chỉ hoặc quấn trượt. Phần mềm đã tính sẵn chiều dài từng dây cung.
- **Cuộn chỉ:** một bức cần 400–1.100 m, nên dùng cuộn côn 2.000–5.000 m.

### 4.5 "Thước đo bằng đinh": cảm biến mũ đinh và khảo sát bàn

Vì tấm gỗ đã đóng đinh sẵn, máy nên **đo vị trí đinh thật** thay vì tin vào lưới đều:

- **Cảm biến:** quang phản xạ tầm ngắn (QRE1113/TCRT5000 có ống che sáng), đặt **ngoài vòng đinh, ở độ cao mũ đinh**, chiếu hướng kính vào trong. Ở độ cao đó chỉ có mũ đinh đi qua vì chỉ nằm thấp hơn, dưới mũ. Lắp lệch góc với ống chỉ một số bước đinh đã biết, ví dụ 10 đinh. Tín hiệu analog đưa vào **ADC1** (ADC2 không dùng được khi bật WiFi).
  - Cảm biến cảm ứng (inductive) M8/M12 rẻ và bền, nhưng mặt cảm biến 8–12 mm rộng hơn bước đinh 5,2 mm. Chỉ dùng được để đếm thô.
- **Khảo sát bàn:** quay chậm 1 vòng và lấy mẫu ADC theo bước. Mỗi đỉnh tín hiệu là tâm một mũ đinh, cho ra bảng `nail_steps[k]`. Kiểm tra số đinh đếm được bằng `pins` trong header. Đinh số 0 được xác định bằng vị trí nam châm home (hoặc dán dấu ở đinh 0). Xuất bảng ra `pin_angles.csv` cho phần mềm dùng.
- **Khi chạy:**
  - Đếm số đỉnh đi qua trong lúc quay và so với số đinh dự kiến. Lệch nghĩa là mất bước, chuyển sang FAULT.
  - Trước khi quấn thì quét ±¼ bước đinh quanh vị trí dự kiến để bù offset nhỏ. Cách này thay cho vòng "checkpoint hỏi người dùng" của Chanchal, nhưng hoàn toàn tự động.
- **Bù lệch tâm (tùy chọn):** nếu đo được độ đảo hướng kính của từng đinh (đồng hồ so khi khảo sát), firmware cộng thêm `R_offset[k]` vào trục R.

### 4.6 Yêu cầu với tấm gỗ đóng sẵn

- Đinh **có mũ**. Độ cao mũ đồng đều ±0,5 mm (vì Z cố định). Thân lộ ra ≥ 10 mm.
- Ghi lại: số đinh, đường kính vòng đinh, đinh nào là số 0, đánh số theo chiều nào.
- Mặt gỗ phẳng, không cong vênh quá 1 mm. Nếu có thể, khoan lỗ tâm để định tâm.

---

## 5. Mạch điều khiển

### 5.1 Sơ đồ khối

```
 AC ─► PSU 24 V 6 A ─┬─► 3× TMC2209 (VM) ─► θ NEMA17, R, Z
        (cầu chì,     ├─► buck 24→5 V 3 A ─► servo (nếu dùng), cảm biến 5 V, OLED/SD qua 3V3
         TVS)         └─► (cảm biến cảm ứng 24 V, nếu dùng → PC817)
                       E-stop NC ─► kéo EN của driver lên (tắt) bằng phần cứng + báo về MCU
 ESP32-S3 (3V3) ◄─► STEP/DIR ×3, EN chung, UART một dây tới PDN_UART (địa chỉ 0/1/2 qua MS1/MS2)
                 ◄── ADC1: cảm biến mũ đinh | GPIO: Hall home, dancer, E-stop, encoder núm xoay
                 ◄─► I2C: AS5600 (bánh đo) + SSD1306 | SPI: microSD
```

### 5.2 Gán chân ESP32-S3 (DevKitC-1, module N8R8)

Đã kiểm tra bằng bộ validator của skill ESP32: không dùng chân strapping (0, 3, 45, 46), chân flash/PSRAM (26–37), chân USB (19, 20) hay UART0 (43, 44). Cảm biến analog nằm trên ADC1.

| Chức năng | GPIO | Ghi chú |
|---|---|---|
| θ STEP / DIR | 4 / 5 | xung phần cứng (RMT/MCPWM) |
| R STEP / DIR | 6 / 7 | |
| Z STEP / DIR | 15 / 16 | |
| EN chung (mức thấp = chạy) | 17 | kéo lên 10 kΩ; E-stop cũng kéo lên bằng phần cứng |
| UART1 TX / RX → PDN_UART | 18 / 8 | TX qua điện trở 1 kΩ, RX nối thẳng (một dây, 3 địa chỉ) |
| Servo (bản rẻ) | 9 | LEDC 50 Hz |
| I2C SDA / SCL | 1 / 2 | 400 kHz, kéo lên 4,7 kΩ lên 3V3 |
| microSD CS / MOSI / SCK / MISO | 14 / 11 / 12 / 13 | |
| Cảm biến mũ đinh (analog) | 10 | ADC1_CH9, lọc RC |
| Hall home | 21 | |
| Dancer / đứt chỉ | 47 | |
| E-stop (NC) | 39 | |
| Encoder núm xoay A / B / SW | 40 / 41 / 42 | |

### 5.3 BOM (bản tiêu chuẩn)

| Hạng mục | SL | Ghi chú |
|---|---|---|
| Nguồn 24 V 6 A (loại LRS-150-24) | 1 | |
| Mạch buck 24→5 V 3 A | 1 | cho servo, cảm biến |
| Driver TMC2209 (module StepStick) | 3 | UART, StealthChop, StallGuard |
| NEMA17 0,45 N·m (17HS4401) | 1 | trục θ |
| NEMA11 vít me 20 mm hoặc NEMA8 + ray MGN9 100 mm | 2 | trục R, Z (bản rẻ: 1–2 servo MG90S) |
| Đai GT2 6 mm (≈ 1,2 m) + puly 20T + 2 puly dẫn hướng | 1 bộ | |
| Vòng bi lazy-susan 300 mm (hoặc trục + 2× 6202) + 3 bánh xe V | 1 bộ | |
| Ống kim inox 2 mm / 1,2 mm + khoen sứ | 1 | |
| Đĩa căng chỉ máy may + lò xo dancer | 1 | |
| AS5600 + nam châm đường kính 6 mm + bánh đo in 3D | 1 | đo chiều dài chỉ |
| QRE1113 (analog) | 1 | cảm biến mũ đinh |
| Cảm biến Hall A3144 + nam châm | 1 | home |
| Công tắc hành trình | 2 | home R, Z (hoặc homing bằng StallGuard) |
| OLED SSD1306 0,96" I2C | 1 | |
| Encoder EC11 | 1 | |
| Khe microSD (SPI, 3,3 V) | 1 | |
| Nút dừng khẩn NC | 1 | |
| Tụ 100 µF/35 V (mỗi driver), TVS SMBJ28A, cầu chì 5 A, JST-XH, cầu đấu | – | |
| Khung nhôm 2020 hoặc ply 18 mm, chi tiết in 3D (PETG) | – | |

Khi làm PCB riêng (KiCad, 2 lớp): đặt driver dạng StepStick cắm chân để dễ thay, tách vùng đất động lực khỏi vùng đất logic, đi dây STEP ngắn.

---

## 6. Firmware

### 6.1 Hai lộ trình

| | Lộ trình A: FluidNC + G-code | Lộ trình B: firmware riêng + SAC |
|---|---|---|
| Làm gì | Cấu hình YAML, không phải viết mã. Phần mềm xuất `job.gcode` (`--gcode`): trục **A** quay bàn (đơn vị độ, A_steps_per_deg = 75398/360 ≈ 209,4), **X** = R, **Z** = Z. Macro quấn được bung ra sẵn trên PC | Viết bằng PlatformIO (Arduino-ESP32 hoặc ESP-IDF). Đọc `job.sac`, macro quấn nằm trong firmware |
| Ưu | Chạy được ngay, có sẵn WebUI, cấu hình driver | Có vòng kín theo đinh, cảm biến chỉ, chạy tiếp sau mất điện, Z thích nghi, khảo sát bàn |
| Nhược | Không biết gì về đinh và chỉ. Chạy tiếp giữa chừng phải xuất lại G-code từ dòng N | Tốn công phát triển |
| Dùng khi | Giai đoạn 1: kiểm chứng cơ khí và chu trình quấn | Giai đoạn 2 trở đi |

> Với lộ trình A, kiểm tra danh sách chip mà FluidNC hỗ trợ trước khi chọn bo mạch (FluidNC phát triển chủ yếu trên ESP32 dòng gốc).

### 6.2 Cấu trúc tác vụ (FreeRTOS, lộ trình B)

| Task | Core / ưu tiên | Việc |
|---|---|---|
| `motion` | 1 / cao | Sở hữu bộ phát xung (FastAccelStepper: RMT/MCPWM). Nhận lệnh chuyển động cơ bản từ hàng đợi: `MoveTheta(abs)`, `MoveR`, `MoveZ`, `Dwell`, `WaitIdle`. Theo dõi lỗi driver qua UART |
| `job` | 1 / trung bình | Máy trạng thái. Đọc SAC theo luồng từ SD/LittleFS. Bung `W p` thành macro quấn. Lưu tiến độ |
| `sense` | 1 / trung bình | Lấy mẫu ADC mũ đinh (timer khoảng 5–10 kHz trong lúc quay), dò đỉnh, đếm đinh, đọc AS5600, dancer |
| `ui` | 0 / thấp | WiFi (AP/STA), HTTP: upload, start/pause/stop, jog, hiệu chuẩn. WebSocket gửi tiến độ. OLED, encoder |
| An toàn | ngắt | E-stop qua ngắt GPIO (đồng thời phần cứng đã cắt EN). Watchdog (TWDT) cho mọi task |

### 6.3 Máy trạng thái

```mermaid
stateDiagram-v2
  [*] --> NEED_HOME
  NEED_HOME --> HOMING: Home
  HOMING --> SURVEY: tấm gỗ mới
  HOMING --> READY: đã có bảng đinh
  SURVEY --> READY: số đinh khớp
  READY --> TIE: Start (CRC đúng, số đinh khớp)
  TIE --> RUN: người vận hành bấm tiếp
  state RUN {
    TRAVEL --> ALIGN
    ALIGN --> WRAP
    WRAP --> CHECKPOINT
    CHECKPOINT --> TRAVEL
  }
  RUN --> PAUSED: Pause / PAUSE / COLOR
  PAUSED --> RUN: tiếp tục
  RUN --> FAULT: đứt chỉ / lệch đinh / E-stop / lỗi driver
  FAULT --> NEED_HOME
  RUN --> DONE: END
```

### 6.4 Macro quấn (giả mã)

```cpp
// pin: đinh đích; dir: +1/-1 là chiều bàn vừa quay để tới đinh (đường ngắn nhất)
void wrap_nail(int pin, int dir) {
  const int32_t c = cal.nail_steps[pin];                  // tâm đinh, từ khảo sát bàn
  const int32_t h = dir > 0 ? cal.gap_after[pin] / 2      // nửa khe thật giữa hai đinh
                            : cal.gap_before[pin] / 2;
  move_theta(c + dir * h);  dwell(cfg.settle_ms);          // chạy quá đinh nửa khe
  move_z(z_wrap(pin));                                     // ① hạ vào khe
  move_r(cfg.r_out_mm + cal.r_offset[pin]);                // ② ra ngoài vòng đinh
  move_theta(c - dir * h);                                 // ③ quét ngược: đinh đi qua trong ống
  move_r(cal.r_offset[pin]);                               // ④ vào lại
  move_z(cfg.z_travel_mm);                                 // ⑤ nâng lên trên mũ đinh
  wraps_done[pin]++;
}

// Z thích nghi: chỉ chồng dần lên thân đinh nên nâng dần độ cao quấn
float z_wrap(int pin) {
  return min(cfg.z_wrap0_mm + wraps_done[pin] * cfg.dz_per_wrap_mm, cfg.z_wrap_max_mm);
}

void run_line(int from, int to) {
  int dir = shortest_dir(theta_now(), cal.nail_steps[to]);
  int expect = nails_between(from, to, dir);
  sense.start_count();
  move_theta_near(to, dir);                                // TRAVEL
  if (abs(sense.count() - expect) > 0) fault(POSITION_LOST);
  align_on_nail(to);                                       // ALIGN: quét ±1/4 bước, bù offset
  wrap_nail(to, dir);                                      // WRAP
  check_thread(chord_mm(from, to));                        // so chiều dài chỉ kéo ra (AS5600)
  checkpoint_save(line_index);                             // NVS
}
```

### 6.5 Độ tin cậy

- **Chạy tiếp sau mất điện:** lưu `(CRC32 job, chỉ số dòng, cờ đã xác minh)` vào NVS khi bắt đầu và khi xong mỗi đường. Mất điện giữa lúc quay thì bắt buộc home hoặc dò lại đinh rồi mới chạy tiếp (học từ Chanchal). NVS tự san đều số lần ghi, khoảng 3.000 lần mỗi job là chấp nhận được.
- **Mất bước:** đếm đinh khi quay, căn theo đinh trước khi quấn, đọc trạng thái StallGuard/driver qua UART.
- **Đứt hoặc hết chỉ:** dancer và bánh đo. Khi gặp thì chuyển PAUSED, nâng ống và báo lên OLED/web.
- **Ước lượng thời gian còn lại** từ thời gian đo thực tế mỗi đường, không đoán.
- **Kiểm tra trước khi chạy:** CRC, `pins` khớp với bảng khảo sát, mọi chỉ số đinh hợp lệ, số vòng trên mỗi đinh không vượt sức chứa (firmware tự đếm được từ tệp).

### 6.6 Giao diện người dùng

- **Web UI** (chạy trên chip): tải tệp, Start/Pause/Stop, jog θ/R/Z, hiệu chuẩn (độ cao Z, R_out, thời gian chờ), khảo sát bàn, tải `pin_angles.csv`. Trình duyệt tự vẽ các đường đã căng từ tệp SAC để xem trực quan.
- **OLED:** trạng thái, đinh hiện tại và đinh kế tiếp, %, thời gian còn lại, IP.
- **Núm xoay:** Start/Pause, jog khi lắp tấm gỗ.

---

## 7. Phần mềm chuyển ảnh thành mã (`software/artline`)

### 7.1 Luồng xử lý

```
ảnh ─► cắt vuông, xám, autocontrast, (gamma), mặt nạ tròn ─► ảnh đích (độ tối 0..1)
tấm gỗ (N, D, góc đinh 0, chiều đánh số | pin_angles.csv đo thật) ─► tọa độ đinh
       ─► bảng tra (LUT) điểm ảnh của mọi cặp đinh hợp lệ (≈ 39k đường với N=300)
       ─► solver tham lam có ràng buộc ─► chuỗi đinh
       ─► job.sac | job.gcode | pins.txt (quấn tay) | preview.png | compare.png | stats.json
```

Cách chạy:

```bash
cd software
pip install -r requirements.txt
python -m artline.cli anh.jpg -o out/ --pins 300 --diameter 500 --thread 0.25 --gcode
# tấm gỗ đã khảo sát:  --pin-angles pin_angles.csv
# nhấn mạnh khuôn mặt: --weight mask.png   (đen = quan trọng)
```

### 7.2 Mô hình vật lý (điểm khác so với các bộ sinh "đẹp trên màn hình")

- Mỗi sợi chỉ che một tỉ lệ `c = đường kính chỉ / kích thước điểm ảnh` của mỗi điểm ảnh nó đi qua, có hiệu chỉnh theo độ nghiêng để tổng "mực" đúng bằng `đường kính chỉ × chiều dài thật`.
- Nhiều sợi chồng lên nhau thì độ truyền sáng **nhân** với nhau: `T = Π(1 − c_i)`. Mô hình này tự bão hòa, không cộng tuyến tính.
- Sai số đo trên độ sáng cảm nhận `L = T^0,45`. Vì `L` vẫn có tính nhân, lợi ích khi thêm một đường có **công thức đóng**, chỉ cần 2 tổng dọc theo đường:

  `gain = (1 − k²)·Σ W·L² − 2(1 − k)·Σ W·L·L_đích`, với `k = (1 − c)^0,45`

  Nhờ vậy mỗi bước chỉ tốn 2 phép `reduceat` cho khoảng 260 đường. 1.600 đường chạy trong khoảng 3–4 s bằng numpy thuần.
- Thử nghiệm: phiên bản đầu dùng mật độ quang học `−ln T` làm vùng tối có trọng số quá lớn, thuật toán kéo chỉ xuyên cả vùng sáng làm cả ảnh xám mù. Chuyển sang sai số theo độ sáng thì vùng sáng (bầu trời) giữ được độ sáng.

### 7.3 Ràng buộc của máy trong solver

- `--min-skip` (mặc định N/15): bỏ đường giữa hai đinh quá gần nhau.
- Không đi lại một đường đã có.
- `--max-wraps` (mặc định 25): sức chứa của đinh (§1).
- Khi bị kẹt (mọi đường từ đinh hiện tại đều làm ảnh xấu đi): nhìn trước 2 bước, chấp nhận một đường "cầu nối" nếu đường sau đó bù lại được.
- Góc đinh đo thật (`--pin-angles`) thay cho lưới đều.

### 7.4 Kết quả chạy thử bản mẫu

Tấm gỗ 300 đinh, Ø500 mm, ảnh chân dung thử (`astronaut` trong scikit-image):

| Chỉ | Số đường | Chỉ dùng | Thời gian máy (ước) | Số vòng tối đa trên một đinh | Thời gian tính |
|---|---|---|---|---|---|
| 0,15 mm | 2.749 | 1.066 m | ≈ 125 phút | 25 (chạm giới hạn) | vài giây |
| 0,25 mm | 1.593 | 613 m | ≈ 72 phút | 18 | ≈ 4 s |
| 0,35 mm | 1.049 | 406 m | ≈ 48 phút | 20 | vài giây |

Chỉ càng mảnh thì càng nhiều đường và càng chi tiết, nhưng máy chạy lâu hơn và đinh mau đầy. Số đường do mô hình vật lý quyết định, không cần đoán thông số "độ đậm" như các bộ sinh khác.

Ảnh phù hợp (theo kinh nghiệm của callummcdougall): tương phản cao, nền trơn khác hẳn độ sáng với chủ thể, nhiều nét thẳng dài. Tránh mảng trắng lớn và mặt bị bóng tối một bên.

### 7.5 Hướng nâng cấp

1. **Mô hình mặt quấn:** đường thật tiếp tuyến với thân đinh ở mặt quấn, không đi qua tâm đinh. Với đinh Ø1,4 mm ở bước 5,2 mm, sai lệch này nhìn thấy được. Cần tính theo chiều quấn mà firmware sẽ dùng (§4.3).
2. **Tối ưu sau tham lam:** tìm kiếm cục bộ (bỏ hoặc thay đoạn), hoặc theo hướng Birsak (siêu lấy mẫu, so sánh ở độ phân giải mắt nhìn).
3. **Bản đồ trọng số tự động** (phát hiện khuôn mặt) và tách tiền cảnh.
4. **Nhiều màu:** phân lớp màu, xuất `COLOR` giữa các lớp (máy dừng để thay chỉ).
5. **Chạy trong trình duyệt** (JS/WASM) để web UI của máy tự chuyển ảnh, như Chanchal và halfmonty đã làm.
6. Tối ưu thứ tự để giảm tổng góc quay, tức giảm thời gian chạy máy.

---

## 8. Kế hoạch triển khai

| Giai đoạn | Mục tiêu | Tiêu chí xong |
|---|---|---|
| **M0: phần mềm** (đã có bản mẫu) | Đo tấm gỗ thật, chạy `artline`, **quấn tay một bức theo `pins.txt`** | Kiểm chứng ảnh trên tấm gỗ thật trước khi làm máy, rất rẻ |
| **M1: cơ khí + FluidNC** | Bàn xoay, đầu R/Z, đường chỉ. Chạy `job.gcode` | Quấn 200 đường liên tiếp không tuột hay đứt. Tinh chỉnh Z, R_out, thời gian chờ |
| **M2: firmware SAC** | Firmware riêng: job runner, macro, NVS chạy tiếp, OLED, web upload | Cắt điện giữa chừng rồi chạy tiếp đúng |
| **M3: vòng kín** | Cảm biến mũ đinh, khảo sát bàn, đếm đinh, AS5600 + dancer | Chạy trọn một bức 1.500 đường không cần người canh |
| **M4: hoàn thiện** | PCB riêng, vỏ, nhiều màu, chuyển ảnh ngay trên web | |

### Rủi ro chính và cách giảm

| Rủi ro | Giảm thiểu |
|---|---|
| Chỉ tuột khỏi đinh | Đinh có mũ, Z di chuyển thấp, quấn theo chiều quay, dancer giữ căng |
| Chỉ xơ hoặc kẹt ở đầu ống | Đầu ống loe và đánh bóng, hoặc khoen sứ. Chỉ polyester trơn |
| Mất bước hoặc trượt đai | Tỉ số đai lớn, đếm đinh, căn theo đinh, StallGuard |
| Đinh đầy chỉ, chỉ trèo lên mũ | `--max-wraps`, Z thích nghi |
| Tấm gỗ lệch tâm hoặc đinh lệch | Kẹp 3 chấu, khảo sát bàn, `R_offset[k]` |
| Thời gian chạy dài (1–2 giờ) | Chạy tiếp sau mất điện, cảnh báo cuộn chỉ, ước lượng thời gian thật |
| An toàn (kẹp tay ở bàn xoay) | E-stop cắt EN bằng phần cứng, nắp che vùng đai/puly |

---

## 9. Nguồn tham khảo

- Máy: [ChanchalSakardeQH/StringArt-CNC-USING-28BYJ48-EPS8266-SG90](https://github.com/ChanchalSakardeQH/StringArt-CNC-USING-28BYJ48-EPS8266-SG90) · [WiIdStorm/String-Art-Machine](https://github.com/WiIdStorm/String-Art-Machine) · [aadithkichu/String-Art-Machine](https://github.com/aadithkichu/String-Art-Machine) · [Sacsitha/String-art-machine](https://github.com/Sacsitha/String-art-machine) · [quintindunn/StringArtRobot](https://github.com/quintindunn/StringArtRobot) · [loiclegault/StringUs](https://github.com/loiclegault/StringUs) · [kodell80305/three-in-one-robot](https://github.com/kodell80305/three-in-one-robot) · [JaroslawMatlak/StringArtCncFeeder](https://github.com/JaroslawMatlak/StringArtCncFeeder)
- Firmware: [bdring/FluidNC](https://github.com/bdring/FluidNC) · [bdring/Grbl_Esp32](https://github.com/bdring/Grbl_Esp32)
- Thuật toán: [kaspar98/StringArt](https://github.com/kaspar98/StringArt) · [callummcdougall/computational-thread-art](https://github.com/callummcdougall/computational-thread-art) · [birsakm/StringArt](https://github.com/birsakm/StringArt) · [a-m-farahani/StringArt](https://github.com/a-m-farahani/StringArt) · [halfmonty/StringArtGenerator](https://github.com/halfmonty/StringArtGenerator) · [piellardj/image-stylization-threading](https://github.com/piellardj/image-stylization-threading)
- Bài viết: [Hackaday 2019: máy bàn xoay của Barton Dring](https://hackaday.com/2019/02/23/polar-platform-spins-out-intricate-string-art-portraits) · [Hackaday 2020: CNC nhiều màu](https://hackaday.com/2020/12/11/cnc-router-frame-repurposed-for-colorful-string-art-bot) · [Hackaday 2023: máy CNC của Paul MH](https://hackaday.com/2023/09/27/string-art-build-uses-cnc-to-make-stringy-art) · [Instructables: StringIT!](https://www.instructables.com/StringIT-Automated-String-Art-Machine)
- Bài báo: M. Birsak, F. Rist, P. Wonka, P. Musialski, *String Art: Towards Computational Fabrication of String Images*, Computer Graphics Forum 37(2), 2018, doi:10.1111/cgf.13359
