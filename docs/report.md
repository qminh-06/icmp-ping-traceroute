# ICMP: Implementing Ping and Traceroute

> Điền kết quả từ các lần đo thực tế; không suy đoán hoặc thay số liệu bằng ví dụ.

## 1. Mục tiêu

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

### 3.2 Traceroute

## 4. Môi trường và phương pháp đo

- Hệ điều hành / VM:
- Kiểu kết nối mạng:
- Ngày giờ đo:
- Tham số ping/traceroute:

## 5. Kết quả và so sánh

### 5.1 Host trong nước

### 5.2 Host quốc tế

### 5.3 So sánh với công cụ hệ thống

## 6. Phân tích các hop `* * *`

## 7. Wireshark

Lưu capture đã chọn lọc trong `docs/captures/` và chú thích các field ICMP quan sát được.

## 8. Hạn chế và kết luận

## Tài liệu tham khảo

- Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., Section 5.6.
- RFC 792: Internet Control Message Protocol.
- Wireshark Lab: ICMP.
- Linux `man 7 raw`.
