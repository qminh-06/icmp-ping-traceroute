# ICMP: Implementing Ping and Traceroute

> Điền kết quả từ các lần đo thực tế; không suy đoán hoặc thay số liệu bằng ví dụ.

## 1. Mục tiêu

Xây dựng công cụ ping bằng ICMP raw socket và traceroute Windows bằng ICMP Echo qua Windows IP Helper; quan sát RTT, packet loss và đường đi qua các router. So sánh với công cụ hệ thống trên Windows ở một host trong nước và một host quốc tế.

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
| **3** | Destination Unreachable | 0 (Net), 1 (Host), 2 (Protocol), 3 (Port) | The packet cannot be delivered to its destination. This project documents the message type but its Windows traceroute uses ICMP Echo probes. |
| **8** | Echo Request | 0 | Requests a reply from the destination to test reachability (used by `ping`). |
| **11** | Time Exceeded | 0 (TTL expired in transit), 1 (Fragment reassembly time exceeded) | The packet was discarded because its **TTL reached 0**. Intermediate routers send this back during `traceroute`. |

### 2.2 TTL và traceroute

* **TTL (Time To Live):** an 8-bit field in the IP header that prevents packets from looping indefinitely in the network. Each router (hop) decrements the TTL by **1**. If `TTL` reaches **0**, the router drops the packet and sends an **ICMP Time Exceeded (Type 11, Code 0)** message back to the source.
* **How `traceroute` works:**
  1. Sends probe packets toward the destination starting with `TTL = 1`, then incrementally increases `TTL = 2, 3, ...`.
  2. When a packet with `TTL = k` reaches the `k`-th router, its TTL drops to 0, and that router replies with **ICMP Time Exceeded** — revealing the IP address and RTT of hop `k`.
  3. This Windows implementation sends ICMP Echo probes and continues until an **Echo Reply** is received from the destination host.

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

`src/traceroute.py` tăng TTL từ 1 sau mỗi hop và mặc định gửi ba probe/hop. Chương trình gọi Windows IP Helper `IcmpSendEcho` để gửi ICMP Echo Request với TTL được chọn; API trả địa chỉ hop, RTT và trạng thái ICMP. Trạng thái TTL expired được ghi là ICMP Type 11 Code 0; Echo Reply từ IP đích đánh dấu đã tới đích. Timeout được in là `*`. Tuỳ chọn `--csv` lưu một dòng cho từng probe, kể cả probe timeout, để `src/plot_rtt.py` tổng hợp RTT min/mean/max theo hop.

> Cách này theo mô hình ICMP Echo của `tracert` trên Windows. Nó không chờ Port Unreachable (Type 3, Code 3), vốn gắn với probe UDP; vì vậy chưa khớp nguyên văn tiêu chí Port Unreachable trong đề. Nếu giảng viên yêu cầu bắt buộc Type 3 Code 3 thì cần xác nhận cho phép dùng Echo Reply làm điều kiện kết thúc hoặc đổi lại sang UDP traceroute.

Hai lần đo traceroute trên Windows đã tới đích: `hust.edu.vn` tại hop 15 và `8.8.8.8` tại hop 13. CSV từ chương trình tự viết nằm trong `docs/results/traceroute_hust.csv` và `docs/results/traceroute_8-8-8-8.csv`; kết quả `tracert` tương ứng nằm trong các file `tracert_*.txt`.

## 4. Môi trường và phương pháp đo

- Hệ điều hành / máy chạy: Windows, PowerShell (chạy với quyền Administrator cho raw socket).
- Kiểu kết nối mạng: qua router cục bộ `192.168.1.1` (hop 1 trong traceroute), sau đó ra mạng ISP trong nước rồi quốc tế.
- Ngày giờ đo: ping và capture Wireshark ngày 22/12/2026; traceroute, `tracert` và biểu đồ RTT ngày 29/12/2026 (giờ địa phương +07).
- Tham số ping trong các log đã lưu: 5 gói; chương trình tự viết dùng payload 8 byte. Traceroute: tối đa 30 hop, 3 probe/hop, timeout 2 giây/probe; `tracert`: tối đa 30 hop, timeout 2000 ms/probe.
- Host trong nước: `hust.edu.vn` (`202.191.59.134`). Host quốc tế: `8.8.8.8`.
- Các log ping, traceroute và `tracert` nằm trong `docs/results/`; biểu đồ RTT theo hop (`traceroute_hust_rtt.png`, `traceroute_8-8-8-8_rtt.png`) được vẽ từ CSV bằng `src/plot_rtt.py`.

## 5. Kết quả và so sánh

### 5.1 Host trong nước

Với `hust.edu.vn`, cả công cụ hệ thống và chương trình tự viết nhận 5/5 phản hồi (0% loss). Công cụ hệ thống ghi min/avg/max là 29/43/64 ms; chương trình tự viết ghi 27.35/52.60/145.18 ms. Giá trị trung bình tự viết bị kéo lên bởi mẫu đầu tiên 145.18 ms, trong khi bốn mẫu còn lại nằm trong khoảng 27.35–34.28 ms.

### 5.2 Host quốc tế

Với `8.8.8.8`, cả hai công cụ nhận 5/5 phản hồi (0% loss). Công cụ hệ thống ghi min/avg/max là 25/27/29 ms; chương trình tự viết ghi 26.11/27.23/28.86 ms. Hai kết quả trung bình gần nhau trong lần đo này.

### 5.3 Traceroute trong nước

Với `hust.edu.vn`, traceroute tự viết và `tracert` đều tới `202.191.59.134` tại hop 15. Các địa chỉ hop trả lời khớp nhau. Ở hop đích, traceroute tự viết ghi RTT 26/27/28 ms; `tracert` ghi 28/34/35 ms. Cả hai đều có hop không phản hồi tại 3, 6, 7 và 14; traceroute tự viết còn có probe timeout lẻ tại hop 8, 10 và 11.

### 5.4 Traceroute quốc tế

Với `8.8.8.8`, cả hai công cụ tới đích tại hop 13 và ghi cùng địa chỉ cho các hop phản hồi. Traceroute tự viết ghi RTT đích 25/24/25 ms; `tracert` ghi 34/25/26 ms. Hop 3 và 6 không phản hồi trong cả hai kết quả. Tại hop 8, traceroute tự viết nhận một trong ba probe còn `tracert` không nhận probe nào.

### 5.5 So sánh với công cụ hệ thống

Các log ping cho thấy chương trình tự viết hoạt động và thống kê packet loss/RTT nhất quán với số reply nhận được. Công cụ hệ thống gửi 32 byte dữ liệu còn chương trình tự viết gửi 8 byte timestamp, nên ping chỉ là so sánh tham khảo. Traceroute tự viết và `tracert` tới cùng đích và cùng số hop trên cả hai host; RTT khác nhau giữa các lần đo do probe được gửi tuần tự và điều kiện mạng có thể thay đổi.

## 6. Phân tích các hop `* * *`

`*` biểu thị một probe không nhận được ICMP trả lời trước timeout. Trong các lần đo này, các hop 3 và 6 không phản hồi ở cả hai đích, nhưng các hop tiếp theo vẫn trả lời và traceroute tới đích. Đây là bằng chứng rằng một hop `*` không đồng nghĩa route đã dừng; router có thể lọc hoặc giới hạn phản hồi ICMP trong khi vẫn chuyển tiếp gói.

## 7. Wireshark

Repo có `docs/captures/ping_8-8-8-8.pcapng` cùng ảnh Echo Request/Reply, và ảnh chụp Wireshark `traceroute_time_exceeded.png` ghi lại gói **ICMP Time Exceeded (Type 11, Code 0)** mà router trung gian trả về khi TTL của probe traceroute chạm 0 — minh hoạ trực tiếp cơ chế traceroute dựa trên TTL. Các field Type, Code, Checksum, Identifier và Sequence Number của Echo được chú giải trong `docs/captures/README.md`.

## 8. Hạn chế và kết luận

Kết quả ping hiện có chỉ gồm năm probe cho mỗi host và chưa ghi lại thời điểm đo chi tiết từng gói; do đó chưa đủ để kết luận về độ ổn định dài hạn. Traceroute đã được chạy tới cả hai đích, có CSV, log `tracert` để đối chiếu và biểu đồ RTT theo hop (`docs/results/traceroute_hust_rtt.png`, `docs/results/traceroute_8-8-8-8_rtt.png`). Lưu ý RTT trong CSV chỉ có độ phân giải 1 ms do giới hạn của `IcmpSendEcho`, và traceroute kết thúc bằng Echo Reply thay vì Port Unreachable — khác nguyên văn đề bài nếu đề yêu cầu UDP probe. Bộ test tự động đã chạy thành công: 10 test passed.

## Tài liệu tham khảo

- Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., Section 5.6.
- RFC 792: Internet Control Message Protocol.
- Wireshark Lab: ICMP.
- [`raw(7)` — Linux manual page](https://man7.org/linux/man-pages/man7/raw.7.html) (tham khảo nền tảng raw socket theo danh mục đề bài; dự án vẫn chạy trên Windows).
- Microsoft Learn, [IcmpSendEcho function](https://learn.microsoft.com/en-us/windows/win32/api/icmpapi/nf-icmpapi-icmpsendecho).
- Microsoft Learn, [tracert command](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/tracert).
