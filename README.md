# ICMP: Implementing Ping and Traceroute

Bài tập lớn môn Mạng máy tính, **Topic 15 (Tầng Network)**.
Tài liệu nền: Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., mục 5.6.

## 1. Phân công

| | TMinh | QMinh |
|---|---|---|
| Phụ trách chính | Ping, phần lý thuyết báo cáo | Traceroute, biểu đồ, phần thực nghiệm báo cáo |
| Nhánh làm việc | `feature/ping` | `feature/traceroute` |

Nguyên tắc: mỗi người phụ trách chính một phần nhưng **cả hai phải hiểu toàn bộ code của nhau** (giảng viên có thể hỏi chéo). Mọi thay đổi vào `main` đi qua Pull Request và người còn lại review.

## 2. Yêu cầu của đề

### 2.1 Lý thuyết
- Các loại message và code của ICMP.
- Trường TTL; cách `ping` và `traceroute` hoạt động.
- RTT và packet loss.

### 2.2 Thực hành
1. **Ping** bằng raw socket: tự tính checksum, đo RTT, thống kê min/avg/max, tỉ lệ loss.
2. **Traceroute**: tăng dần TTL, xử lý ICMP Time Exceeded và Port Unreachable — trên Windows hiện thực bằng UDP probe + bắt ICMP reply qua Npcap (xem §5).
3. **So sánh** với công cụ hệ thống trên host trong nước và host quốc tế; giải thích các dòng `* * *`.

### 2.3 Tài liệu tham khảo của đề
1. Kurose & Ross, 8th ed., Section 5.6
2. RFC 792
3. Wireshark Lab: ICMP
4. `man 7 raw` (tài liệu nền theo đề; chỉ tham khảo khái niệm raw socket, không phải hướng dẫn chạy trên Linux). Bổ sung cho phần Windows: tài liệu [libpcap/Npcap](https://npcap.com) và [tracert](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/tracert).

### 2.4 Checklist nghiệm thu
- [x] Ping: checksum, Echo Reply, min/avg/max và % loss đã được cài đặt; có log đo ở `docs/results/`
- [x] Traceroute: tăng TTL, bắt Time Exceeded, dừng đúng khi nhận Port Unreachable (3,3) từ `8.8.8.8`; với `hust.edu.vn` đích không trả lời UDP probe nên trace hết max hop — đã phân tích trong báo cáo
- [x] So sánh ping và traceroute tự viết với `ping`/`tracert` hệ thống cho 1 host trong nước và 1 host quốc tế
- [x] Giải thích được `* * *` trong README và báo cáo
- [x] Ảnh/file capture Wireshark có chú thích field ICMP trong `docs/captures/README.md`
- [ ] Báo cáo/slide có đủ lý thuyết, thiết kế, kết quả
- [ ] Cả hai thành viên giải thích được toàn bộ code

## 3. Môi trường

| Mục | Yêu cầu |
|---|---|
| OS | Windows 10/11, chạy trực tiếp trên máy host |
| Python | 3.10+ |
| Quyền | Khuyến nghị PowerShell **Run as administrator** cho cả ping (raw socket) và traceroute (Npcap capture) |
| Công cụ | `ping`, `tracert`, Wireshark/Npcap (traceroute cần Npcap để bắt ICMP reply) |
| Thư viện Python | `matplotlib`, `pytest` (phần lõi chỉ dùng thư viện chuẩn) |

Không dùng thư viện làm sẵn ping/traceroute (scapy, icmplib, pythonping...) cho phần cài đặt chính.

### Cài đặt (PowerShell)
Cài Python 3.10+ trên Windows và bật tuỳ chọn thêm Python vào `PATH`. Mở PowerShell bằng **Run as administrator**, vào thư mục repo, xác nhận `python --version`, rồi chạy:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Kiểm tra mạng (PowerShell)
```powershell
ping -n 3 8.8.8.8
tracert -d -h 30 -w 2000 8.8.8.8
tracert -d -h 30 -w 2000 hust.edu.vn
```
`tracert` là công cụ traceroute có sẵn trên Windows. Các hop không phản hồi có thể hiện timeout; ghi lại các hop đó để phân tích trong báo cáo.

## 4. Cấu trúc repo

```
icmp-ping-traceroute/
├── README.md
├── requirements.txt
├── src/
│   ├── icmp_utils.py      # checksum, build/parse packet
│   ├── ping.py
│   ├── traceroute.py
│   └── plot_rtt.py
├── tests/
│   └── test_icmp_utils.py
├── docs/
│   ├── captures/          # .pcapng, ảnh và chú giải field ICMP
│   ├── results/           # output so sánh, CSV traceroute và biểu đồ RTT
│   └── report.md
└── .gitignore
```

## 5. Cách chạy

```powershell
# Ping
.\.venv\Scripts\python.exe src\ping.py 8.8.8.8 -c 5

# Traceroute
.\.venv\Scripts\python.exe src\traceroute.py hust.edu.vn -m 30 -q 3

# Lưu dữ liệu từng probe để vẽ RTT
.\.venv\Scripts\python.exe src\traceroute.py hust.edu.vn -m 30 -q 3 -w 2 --csv docs\results\traceroute_hust.csv
.\.venv\Scripts\python.exe src\plot_rtt.py docs\results\traceroute_hust.csv -o docs\results\traceroute_hust_rtt.png

# Test
.\.venv\Scripts\python.exe -m pytest tests\
```
> Chạy ping tự viết trong PowerShell đã mở bằng quyền Administrator. Traceroute cần **Npcap** (đi kèm Wireshark) để bắt gói ICMP reply; khuyến nghị cũng chạy quyền Administrator. Dùng Python trong `.venv` để đảm bảo đúng thư viện.

`traceroute.py` dành cho Windows: gửi **UDP probe** với `IP_TTL` tăng dần và bắt ICMP reply bằng **libpcap/Npcap** — trên Windows, ICMP error của UDP probe không được giao cho raw socket nên phải capture ở tầng driver. Parser đọc phần gói gốc nhúng trong ICMP error để đối chiếu cặp UDP port, dừng khi nhận **Port Unreachable (Type 3, Code 3)** từ IP đích. RTT lấy từ kernel timestamp của gói capture. Mỗi dòng CSV là một probe; khi timeout, trường `address` và `rtt_ms` để trống. `reached=1` ứng với Port Unreachable từ IP đích. Có thể chỉ định interface bằng `--iface` nếu auto-detect chọn sai.

## 6. Kế hoạch 4 ngày

| Ngày | TMinh | QMinh | Kết quả cuối ngày |
|---|---|---|---|
| 1 | Đọc K&R 5.6, RFC 792. Viết `checksum()`, `build_icmp_echo()` | Cài Python trên Windows, kiểm tra quyền Administrator và mạng host; viết hàm nhận gói, bóc IP header (theo IHL), parse ICMP | Gửi 1 Echo Request, nhận Echo Reply |
| 2 | Hoàn thiện ping: vòng gửi/nhận, timeout, RTT, thống kê, `-c`, `-t` | Viết traceroute: tăng TTL, bắt Time Exceeded, dừng ở đích, 3 probe/hop | Ping ổn định, traceroute chạy được ít nhất 1 host |
| 3 | Chạy thực nghiệm host trong nước và quốc tế, chụp Wireshark, chú thích field ICMP | Xử lý `* * *`, so sánh với `tracert` hệ thống, vẽ biểu đồ RTT theo hop | Đủ số liệu, capture, biểu đồ |
| 4 | Viết lý thuyết, tài liệu tham khảo cho báo cáo/slide | Viết thực nghiệm, demo, quay video demo dự phòng | Tập thuyết trình 2 lượt, hỏi đáp chéo, nộp bài |

Dự phòng: nếu ngày 2 traceroute chưa xong, làm bản 1 probe/hop trước, ngày 3 mới nâng lên 3 probe và timeout hoàn chỉnh.

## 7. Quy trình GitHub

- Nhánh: `main` (ổn định), `feature/ping`, `feature/traceroute`, `feature/windows-icmp-traceroute`, `feature/udp-traceroute-npcap`, `docs/report`.
- Commit theo dạng `feat:`, `fix:`, `docs:`, `test:`.
- Merge vào `main` bằng Pull Request, người kia review trước khi merge.
- Không commit file `.pcapng` lớn (>20 MB); chỉ commit bản đã cắt gọn.
- `.gitignore` tối thiểu: `__pycache__/`, `.venv/`, `*.pyc`.

## 8. Lưu ý kỹ thuật dễ vấp

- **Checksum**: cộng từng cặp 16-bit, cuộn carry, lấy bù 1; tính khi trường checksum = 0.
- **Ping nhận gói**: raw socket trả về cả IP header, bóc theo IHL rồi mới đọc ICMP.
- **Traceroute trên Windows**: raw socket `IPPROTO_ICMP` chỉ nhận được ICMP liên quan probe ICMP; ICMP error của UDP probe phải bắt qua Npcap (`wpcap.dll`). RTT nên lấy từ `pcap_pkthdr` timestamp vì đường ống capture có độ trễ ~200 ms; `timeBeginPeriod(1)` giúp `time.monotonic()` đủ mịn.
- **Timeout**: ping dùng `select`; traceroute dùng deadline với `pcap_next_ex` (read timeout 200 ms).
- **`* * *`**: router chặn hoặc giới hạn ICMP, firewall drop probe, đường về khác, timeout quá ngắn.
