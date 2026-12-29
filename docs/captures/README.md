# Chú giải capture ICMP

`ping_8-8-8-8.pcapng` ghi lại các Echo Request/Reply ICMP tới `8.8.8.8`. Hai ảnh Wireshark phóng to phần ICMP của một request và reply tương ứng.

| Field | Echo Request (`echo_ping_request.png`) | Echo Reply (`echo_ping_reply.png`) | Ý nghĩa |
|---|---:|---:|---|
| Type | 8 | 0 | Request yêu cầu phản hồi; reply xác nhận đã nhận request. |
| Code | 0 | 0 | Mã phụ của message; Echo Request/Reply dùng code 0. |
| Checksum | `0xe994` | `0xf194` | Checksum riêng của từng ICMP message; Wireshark đánh dấu `correct`. |
| Identifier | `0x15cc` | `0x15cc` | Giúp ghép reply với tiến trình gửi request. |
| Sequence Number | 1 | 1 | Ghép reply với lần gửi thứ nhất. |
| Data | 8 bytes | 8 bytes | Payload của request được phản hồi lại trong Echo Reply. |

Trong ảnh reply, Wireshark cũng hiển thị response time khoảng `27.318 ms`. Đây là một gói trong capture, không thay thế thống kê của toàn bộ lần đo.

`traceroute_time_exceeded.png` là ảnh chụp Wireshark trong lúc chạy traceroute: router trung gian trả về **ICMP Time Exceeded (Type 11, Code 0)** kèm IP header và 8 byte đầu của gói probe bị drop — đúng cơ chế traceroute dùng để xác định từng hop.

## Capture traceroute UDP (`traceroute_udp_8-8-8-8.pcapng`)

File này ghi lại các gói ICMP phản hồi trong cùng phiên traceroute UDP tự viết tới `8.8.8.8` với CSV `docs/results/traceroute_8-8-8-8.csv` (lọc `icmp` trên interface Wi-Fi bằng `dumpcap`). Trong capture có **21 gói ICMP Time Exceeded (Type 11, Code 0)** từ các router trung gian và **2 gói ICMP Destination Unreachable / Port Unreachable (Type 3, Code 3)** từ `8.8.8.8`.

Đã kiểm chứng trực tiếp bằng `tshark`: bộ lọc `icmp.type == 11 && icmp.code == 0` trả 21 frame; bộ lọc `icmp.type == 3 && icmp.code == 3` trả 2 frame (22 và 23). Hai gói cuối có IP nguồn `8.8.8.8`, UDP source port `63542` và destination port `33461` / `33463`. Theo quy tắc đánh số cổng, đây là hop 10, probe 1 và probe 3. Cả 23 phản hồi trong capture khớp địa chỉ, loại/mã ICMP và probe tương ứng trong CSV; probe còn lại ở hop 10 timeout. Có thể tái lập số đếm capture bằng PowerShell:

```powershell
tshark -r docs/captures/traceroute_udp_8-8-8-8.pcapng -Y "icmp.type == 11 && icmp.code == 0" -T fields -e frame.number | Measure-Object -Line
tshark -r docs/captures/traceroute_udp_8-8-8-8.pcapng -Y "icmp.type == 3 && icmp.code == 3" -T fields -e frame.number | Measure-Object -Line
```

Cách đọc gói ICMP error trong Wireshark:

| Field | Time Exceeded (11/0) | Port Unreachable (3/3) | Ý nghĩa |
|---|---|---|---|
| Type / Code | 11 / 0 | 3 / 3 | Router báo TTL hết; đích báo cổng UDP probe không mở |
| Checksum | khác nhau từng gói | khác nhau | Checksum của phần ICMP header + dữ liệu quote |
| Unused | 0 | 0 | 32 bit không dùng theo RFC 792 |
| Internet Header + Data | IP header gốc + 8 byte UDP header | tương tự | Phần quote cho phép đối chiếu UDP source/destination port với probe đã gửi — chính là cơ chế matching của chương trình |

Để tái tạo capture: chạy `dumpcap -i <interface> -f "icmp" -w file.pcapng` rồi chạy `src/traceroute.py 8.8.8.8`.
