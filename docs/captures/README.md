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
