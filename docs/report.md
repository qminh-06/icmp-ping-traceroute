# ICMP: Implementing Ping and Traceroute

> Điền kết quả từ các lần đo thực tế; không suy đoán hoặc thay số liệu bằng ví dụ.

## 1. Mục tiêu

Xây dựng công cụ ping bằng ICMP raw socket và traceroute bằng UDP probe kết hợp ICMP; quan sát RTT, packet loss và đường đi qua các router. So sánh ping tự viết với công cụ hệ thống trên một host trong nước và một host quốc tế.

## 2. Cơ sở lý thuyết

### 2.1 ICMP message type và code

**ICMP (Internet Control Message Protocol)** is a Network Layer protocol defined in **RFC 792**. Although ICMP messages are encapsulated within the payload of IP packets, they are not used to carry user application data; instead, they are used for **error reporting** and **control/diagnostic messaging** between hosts and routers.

Basic structure of an ICMP header (the first 8 bytes for Echo messages):
* **Type (8 bits):** identifies the ICMP message type.
* **Code (8 bits):** provides additional context for the `Type` field.
* **Checksum (16 bits):** verifies the integrity of the entire ICMP message (calculated as the one's complement sum of 16-bit words, with the checksum field set to `0` during computation).
* **Identifier (16 bits) & Sequence Number (16 bits):** used in Echo Request/Reply messages to match each reply with its corresponding request from the same process.

| Type | Message Name | Common Codes | Description |
| :---: | :--- | :---: | :--- |
| **0** | Echo Reply | 0 | Sent in response to an Echo Request (used by `ping`). |
| **3** | Destination Unreachable | 0 (Net), 1 (Host), 2 (Protocol), 3 (Port) | The packet cannot be delivered to its destination. In `traceroute`, **Port Unreachable (3, 3)** typically indicates that the probe has reached the target host. |
| **8** | Echo Request | 0 | Requests a reply from the destination to test reachability (used by `ping`). |
| **11** | Time Exceeded | 0 (TTL expired in transit), 1 (Fragment reassembly time exceeded) | The packet was discarded because its **TTL reached 0**. Intermediate routers send this back during `traceroute`. |

### 2.2 TTL và traceroute

* **TTL (Time To Live):** an 8-bit field in the IP header that prevents packets from looping indefinitely in the network. Each router (hop) decrements the TTL by **1**. If `TTL` reaches **0**, the router drops the packet and sends an **ICMP Time Exceeded (Type 11, Code 0)** message back to the source.
* **How `traceroute` works:**
  1. Sends probe packets toward the destination starting with `TTL = 1`, then incrementally increases `TTL = 2, 3, ...`.
  2. When a packet with `TTL = k` reaches the `k`-th router, its TTL drops to 0, and that router replies with **ICMP Time Exceeded** — revealing the IP address and RTT of hop `k`.
  3. Continues until a reply is received from the destination host itself (**Echo Reply** or **Port Unreachable**).

### 2.3 Ping, RTT và packet loss

* **How `ping` works:**
  1. Constructs an **ICMP Echo Request (Type 8, Code 0)** packet with an `Identifier`, `Sequence Number`, and send timestamp.
  2. Sends the packet to the destination using a raw socket.
  3. Waits for the matching **ICMP Echo Reply (Type 0, Code 0)**, calculates the Round-Trip Time (RTT), and repeats for the specified count (`-c`).
* **RTT (Round-Trip Time):** the elapsed time from when a packet is sent by the source until the corresponding reply is received (typically measured in milliseconds – `ms`).
  * `min`: the minimum observed RTT (represents best-case latency under low congestion).
  * `avg`: the average RTT (reflects typical connection latency).
  * `max`: the maximum observed RTT (highlights latency spikes caused by temporary congestion or processing delays).
* **Packet Loss:**
  $$\text{Packet Loss (\%)} = \frac{\text{Packets Sent} - \text{Packets Received}}{\text{Packets Sent}} \times 100\%$$
  * Common causes: router congestion, full queues, firewalls blocking or **rate-limiting** ICMP traffic, wireless interference, or asymmetric routing.

## 3. Thiết kế và cài đặt

### 3.1 Ping

`src/ping.py` phân giải hostname sang IPv4, mở raw ICMP socket và tạo Echo Request bằng `build_echo_request()` trong `src/icmp_utils.py`. Mỗi gói mang identifier, sequence number và timestamp 8 byte. Chương trình chờ bằng `select`, bỏ qua gói không khớp, tính RTT từ timestamp trong Echo Reply và in số gói gửi/nhận, packet loss, min/avg/max RTT. Mỗi lần chờ có timeout cấu hình được bằng `-t`.

### 3.2 Traceroute

`src/traceroute.py` gửi UDP probe với TTL bắt đầu từ 1 và tăng sau mỗi hop. Raw ICMP socket nhận Time Exceeded (Type 11) từ router trung gian; parser đọc IPv4 header được nhúng cùng UDP source/destination port để khớp đúng probe. Type 3 Code 3 từ IP đích đánh dấu đã tới đích. Mỗi hop mặc định có ba probe; timeout được in là `*`. Tuỳ chọn `--csv` lưu một dòng cho từng probe, kể cả probe timeout, để `src/plot_rtt.py` tổng hợp RTT min/mean/max theo hop.

Phần cài đặt traceroute đã được thêm vào repo; kết quả chạy thực tế và kiểm chứng trên Ubuntu VM chưa được ghi nhận trong bản báo cáo này.

## 4. Môi trường và phương pháp đo

- Hệ điều hành / VM: chưa được ghi lại trong các file kết quả hiện có.
- Kiểu kết nối mạng: chưa được ghi lại.
- Ngày giờ đo: chưa được ghi lại.
- Tham số ping: 5 gói; chương trình tự viết dùng payload 8 byte. Tham số traceroute: cần ghi lại sau khi chạy đo.
- Host trong nước: `hust.edu.vn` (`202.191.59.134`). Host quốc tế: `8.8.8.8`.
- Các log ping hiện có được lưu trong `docs/results/`; chúng chưa kèm metadata môi trường và thời điểm đo.

## 5. Kết quả và so sánh

### 5.1 Host trong nước

Với `hust.edu.vn`, cả công cụ hệ thống và chương trình tự viết nhận 5/5 phản hồi (0% loss). Công cụ hệ thống ghi min/avg/max là 29/43/64 ms; chương trình tự viết ghi 27.35/52.60/145.18 ms. Giá trị trung bình tự viết bị kéo lên bởi mẫu đầu tiên 145.18 ms, trong khi bốn mẫu còn lại nằm trong khoảng 27.35–34.28 ms.

### 5.2 Host quốc tế

Với `8.8.8.8`, cả hai công cụ nhận 5/5 phản hồi (0% loss). Công cụ hệ thống ghi min/avg/max là 25/27/29 ms; chương trình tự viết ghi 26.11/27.23/28.86 ms. Hai kết quả trung bình gần nhau trong lần đo này.

### 5.3 So sánh với công cụ hệ thống

Các log cho thấy ping tự viết hoạt động được và thống kê packet loss/RTT nhất quán với số reply nhận được. Tuy nhiên, công cụ hệ thống gửi 32 byte dữ liệu còn chương trình tự viết gửi 8 byte timestamp; vì payload khác nhau, đây là so sánh tham khảo chứ không phải phép đo hoàn toàn đồng nhất. Chưa có kết quả traceroute hệ thống hay traceroute tự viết trong repo để đối chiếu.

## 6. Phân tích các hop `* * *`

`*` biểu thị một probe không nhận được ICMP trả lời trước timeout. Nguyên nhân có thể là router/firewall lọc hoặc giới hạn ICMP, probe bị drop, đường về bất đối xứng hoặc timeout quá ngắn. Một hop `*` không chứng minh rằng router hay mạng phía sau đã ngừng hoạt động; các hop sau vẫn có thể trả lời. Cần bổ sung nhận xét dựa trên route đo thực tế.

## 7. Wireshark

Repo có `docs/captures/ping_8-8-8-8.pcapng` cùng ảnh Echo Request/Reply. Cần hoàn thiện chú thích trực tiếp các field Type, Code, Checksum, Identifier và Sequence Number theo capture được nộp.

## 8. Hạn chế và kết luận

Kết quả ping hiện có chỉ gồm năm probe cho mỗi host và không ghi lại OS, kiểu kết nối mạng hoặc thời điểm đo; do đó chưa đủ để kết luận về độ ổn định dài hạn. Traceroute đã có phần cài đặt và xuất CSV, nhưng chưa có số liệu thực tế hoặc biểu đồ RTT trong repo. Sau khi chạy trên Ubuntu VM, cần bổ sung CSV, ảnh biểu đồ, lệnh/cấu hình đã dùng và so sánh với traceroute hệ thống trước khi chốt kết luận.

## Tài liệu tham khảo

- Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., Section 5.6.
- RFC 792: Internet Control Message Protocol.
- Wireshark Lab: ICMP.
- Linux `man 7 raw`.
