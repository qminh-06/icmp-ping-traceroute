# ICMP: Implementing Ping and Traceroute

> Điền kết quả từ các lần đo thực tế; không suy đoán hoặc thay số liệu bằng ví dụ.

## 1. Mục tiêu

Xây dựng công cụ ping bằng ICMP raw socket và traceroute bằng UDP probe kết hợp ICMP; quan sát RTT, packet loss và đường đi qua các router. So sánh với công cụ hệ thống trên Windows ở một host trong nước và một host quốc tế.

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
| **3** | Destination Unreachable | 0 (Net), 1 (Host), 2 (Protocol), 3 (Port) | The packet cannot be delivered to its destination. In `traceroute`, **Port Unreachable (3, 3)** is returned by the target when a UDP probe reaches a closed port — the signal that the trace has arrived. |
| **8** | Echo Request | 0 | Requests a reply from the destination to test reachability (used by `ping`). |
| **11** | Time Exceeded | 0 (TTL expired in transit), 1 (Fragment reassembly time exceeded) | The packet was discarded because its **TTL reached 0**. Intermediate routers send this back during `traceroute`. |

### 2.2 TTL và traceroute

* **TTL (Time To Live):** an 8-bit field in the IP header that prevents packets from looping indefinitely in the network. Each router (hop) decrements the TTL by **1**. If `TTL` reaches **0**, the router drops the packet and sends an **ICMP Time Exceeded (Type 11, Code 0)** message back to the source.
* **How `traceroute` works:**
  1. Sends probe packets toward the destination starting with `TTL = 1`, then incrementally increases `TTL = 2, 3, ...`.
  2. When a packet with `TTL = k` reaches the `k`-th router, its TTL drops to 0, and that router replies with **ICMP Time Exceeded** — revealing the IP address and RTT of hop `k`.
  3. Continues until the destination host replies **Destination Unreachable / Port Unreachable (Type 3, Code 3)** — the classic UDP-probe traceroute of RFC 792 and Kurose §5.6.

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

`src/traceroute.py` gửi UDP probe bằng socket datagram thường với `IP_TTL` tăng dần từ 1 sau mỗi hop (mặc định 3 probe/hop, cổng đích bắt đầu từ 33434). Trên Windows, ICMP error do UDP probe sinh ra **không được hệ điều hành giao cho raw socket** — đã kiểm chứng thực nghiệm — nên chương trình mở thêm một phiên **libpcap/Npcap** (thư viện đi kèm Wireshark) trên interface chứa địa chỉ egress để bắt trực tiếp các gói ICMP Time Exceeded (Type 11, Code 0) và Destination Unreachable trên đường truyền. Với mỗi gói ICMP error, parser đọc IP header và phần gói gốc được nhúng trong ICMP (8 byte đầu của UDP header) để đối chiếu source/destination port với đúng probe đã gửi — đúng nguyên tắc matching của Kurose §5.6.

Điểm khác biệt quan trọng so với raw socket: RTT được tính từ **kernel timestamp của gói capture** (`pcap_pkthdr.ts`) thay vì thời điểm đọc được gói, nên không bị đội thêm độ trễ của đường ống capture (~200 ms trên Windows). Probe timeout in là `*`. Tuỳ chọn `--csv` lưu một dòng cho từng probe, kể cả probe timeout, để `src/plot_rtt.py` tổng hợp RTT min/mean/max theo hop.

Đã chạy thật trên Windows: `8.8.8.8` nhận được **Port Unreachable (3, 3)** từ đích ở hop 12 và trace dừng đúng; `hust.edu.vn` trả lời tới hop 13 (`14.238.146.30`, trùng `tracert`) nhưng đích không gửi Port Unreachable — nhiều khả năng firewall biên của trường lọc ICMP error cho UDP probe, nên trace chạy hết 30 hop. CSV: `docs/results/traceroute_8-8-8-8.csv`, `docs/results/traceroute_hust.csv`; log `tracert` tương ứng: `docs/results/tracert_*.txt`.

## 4. Môi trường và phương pháp đo

- Hệ điều hành / máy chạy: Windows, PowerShell; traceroute dùng thêm Npcap (đi kèm Wireshark) để bắt gói ICMP.
- Kiểu kết nối mạng: Wi-Fi qua router cục bộ `192.168.1.1` (hop 1 với probe ICMP của `tracert`; router này không trả lời UDP probe), sau đó ra mạng ISP trong nước rồi quốc tế.
- Ngày giờ đo: ping và capture Wireshark ngày 22/12/2026; traceroute UDP, `tracert` và biểu đồ RTT ngày 29/12/2026 (giờ địa phương +07).
- Tham số ping trong các log đã lưu: 5 gói; chương trình tự viết dùng payload 8 byte. Traceroute: tối đa 30 hop, 3 probe/hop, timeout 2 giây/probe, cổng đích từ 33434; `tracert`: tối đa 30 hop, timeout 2000 ms/probe.
- Host trong nước: `hust.edu.vn` (`202.191.59.134`). Host quốc tế: `8.8.8.8`.
- Các log ping, traceroute và `tracert` nằm trong `docs/results/`; biểu đồ RTT theo hop (`traceroute_hust_rtt.png`, `traceroute_8-8-8-8_rtt.png`) được vẽ từ CSV bằng `src/plot_rtt.py`.

## 5. Kết quả và so sánh

### 5.1 Host trong nước

Với `hust.edu.vn`, cả công cụ hệ thống và chương trình tự viết nhận 5/5 phản hồi (0% loss). Công cụ hệ thống ghi min/avg/max là 29/43/64 ms; chương trình tự viết ghi 27.35/52.60/145.18 ms. Giá trị trung bình tự viết bị kéo lên bởi mẫu đầu tiên 145.18 ms, trong khi bốn mẫu còn lại nằm trong khoảng 27.35–34.28 ms.

### 5.2 Host quốc tế

Với `8.8.8.8`, cả hai công cụ nhận 5/5 phản hồi (0% loss). Công cụ hệ thống ghi min/avg/max là 25/27/29 ms; chương trình tự viết ghi 26.11/27.23/28.86 ms. Hai kết quả trung bình gần nhau trong lần đo này.

### 5.3 Traceroute quốc tế (8.8.8.8)

Với `8.8.8.8`, traceroute UDP tự viết nhận **ICMP Port Unreachable (Type 3, Code 3) từ chính `8.8.8.8` ở hop 12** và dừng đúng — đúng cơ chế kết thúc của traceroute kinh điển. `tracert` (probe ICMP Echo) tới đích ở hop 13. Địa chỉ các hop trùng nhau ở phần lớn chặng (`100.123.0.135`, `42.114.244.x`, `42.116.170.x`, `118.69.x`, `118.70.x`, `74.125.32.112`); khác biệt 1 hop và một số IP phụ (`1.53.123.84`, `118.69.131.169`) do load balancing theo từng flow — mỗi probe UDP là một flow riêng nên có thể đi đường hơi khác nhau. RTT hop cuối ~22–24 ms, khớp ping ~25 ms.

### 5.4 Traceroute trong nước (hust.edu.vn)

Với `hust.edu.vn`, traceroute UDP tự viết trả lời liên tục tới hop 13 (`14.238.146.30`, trùng hop 13 của `tracert`) với RTT ~24–27 ms, nhưng **không nhận được Port Unreachable từ `202.191.59.134`** nên chạy hết 30 hop; `tracert` tới đích ở hop 15 nhờ Echo Reply. Suy luận hợp lý: firewall/edge của trường lọc hoặc không sinh ICMP error cho UDP probe tới cổng đóng — hạn chế kinh điển của UDP traceroute, không phải lỗi cài đặt (cùng code đã nhận Port Unreachable từ 8.8.8.8).

### 5.5 So sánh với công cụ hệ thống

Các log ping cho thấy chương trình tự viết hoạt động và thống kê packet loss/RTT nhất quán với số reply nhận được. Công cụ hệ thống gửi 32 byte dữ liệu còn chương trình tự viết gửi 8 byte timestamp, nên ping chỉ là so sánh tham khảo. Về traceroute: hai công cụ cho cùng dãy router chính và cùng độ trễ tương đương trên cả hai host; khác biệt là probe khác loại (UDP vs ICMP Echo) nên điều kiện kết thúc khác nhau — `8.8.8.8` trả lời cả hai loại, `hust.edu.vn` chỉ trả lời Echo.

## 6. Phân tích các hop `* * *`

`*` biểu thị một probe không nhận được ICMP trả lời trước timeout. Trong các lần đo này có ba mẫu rõ ràng: (1) hop 1 — router `192.168.1.1` trả lời `tracert` (ICMP Echo) nhưng im lặng với UDP probe, cho thấy router có thể trả lời chọn lọc theo loại probe; (2) hop 3 và 6 im lặng ở cả hai đích trong cả hai công cụ — nhiều khả năng router chặn/giới hạn ICMP error trong khi vẫn forward gói, nên hop `*` không đồng nghĩa route đứt; (3) các hop cuối của `hust.edu.vn` (14–30) toàn `*` vì đích không sinh Port Unreachable — minh hoạ rằng UDP traceroute chỉ chứng minh được tới 'hop trả lời cuối', không chứng minh được tới đích nếu đích lọc ICMP.

## 7. Wireshark

Repo có `docs/captures/ping_8-8-8-8.pcapng` cùng ảnh Echo Request/Reply; `traceroute_udp_8-8-8-8.pcapng` ghi lại trọn phiên traceroute UDP tự viết với 18 gói Time Exceeded và 1 gói Port Unreachable thật từ `8.8.8.8`; ảnh chụp `traceroute_time_exceeded.png` minh hoạ gói Type 11, Code 0 khi TTL chạm 0. Các field Type, Code, Checksum, Identifier và Sequence Number của Echo được chú giải trong `docs/captures/README.md`.

## 8. Hạn chế và kết luận

Kết quả ping hiện có chỉ gồm năm probe cho mỗi host và chưa ghi lại thời điểm đo chi tiết từng gói; do đó chưa đủ để kết luận về độ ổn định dài hạn. Traceroute UDP đã chạy tới `8.8.8.8` (nhận Port Unreachable thật ở hop 12) và `hust.edu.vn` (tới hop 13 rồi im lặng do đích lọc ICMP); có CSV, log `tracert` đối chiếu và biểu đồ RTT theo hop (`docs/results/traceroute_hust_rtt.png`, `docs/results/traceroute_8-8-8-8_rtt.png`). Lưu ý: traceroute phụ thuộc Npcap nên cần cài Wireshark/Npcap; UDP probe không đảm bảo luôn nhận được Port Unreachable nếu đích chặn ICMP — đó là bản chất của giao thức, không phải lỗi triển khai. Bộ test tự động đã chạy thành công: 10 test passed.

## Tài liệu tham khảo

- Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., Section 5.6.
- RFC 792: Internet Control Message Protocol.
- Wireshark Lab: ICMP.
- [`raw(7)` — Linux manual page](https://man7.org/linux/man-pages/man7/raw.7.html) (tham khảo nền tảng raw socket theo danh mục đề bài; dự án chạy trên Windows).
- libpcap/Npcap documentation: `pcap_open_live`, `pcap_next_ex`, `pcap_compile` (dùng để bắt ICMP error trên Windows, nơi raw socket không nhận được ICMP error của UDP probe).
- Microsoft Learn, [tracert command](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/tracert).
