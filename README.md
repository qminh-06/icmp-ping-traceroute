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
2. **Traceroute**: tăng dần TTL, xử lý ICMP Time Exceeded và Port Unreachable.
3. **So sánh** với công cụ hệ thống trên host trong nước và host quốc tế; giải thích các dòng `* * *`.

### 2.3 Tài liệu tham khảo của đề
1. Kurose & Ross, 8th ed., Section 5.6
2. RFC 792
3. Wireshark Lab: ICMP
4. `man 7 raw`

### 2.4 Checklist nghiệm thu
- [x] Ping: checksum, Echo Reply, min/avg/max và % loss đã được cài đặt; có log đo ở `docs/results/`
- [ ] Traceroute: hiển thị từng hop, dừng đúng khi tới đích
- [ ] So sánh kết quả với `ping`/`traceroute` hệ thống: 1 host trong nước + 1 host quốc tế
- [ ] Giải thích được `* * *`
- [x] Ảnh/file capture Wireshark có chú thích field ICMP trong `docs/captures/README.md`
- [ ] Báo cáo/slide có đủ lý thuyết, thiết kế, kết quả
- [ ] Cả hai thành viên giải thích được toàn bộ code

## 3. Môi trường

| Mục | Yêu cầu |
|---|---|
| OS | Ubuntu 22.04 / 24.04 (VM) |
| Mạng VM | **Bridged Adapter** (tránh NAT vì traceroute dễ thiếu hop). Nếu buộc dùng NAT, ghi chú lại trong báo cáo |
| Python | 3.10+ |
| Quyền | Raw socket cần `sudo` |
| Công cụ | `traceroute`, `tcpdump`, Wireshark, `git` |
| Thư viện Python | `matplotlib`, `pytest` (phần lõi chỉ dùng thư viện chuẩn) |

Không dùng thư viện làm sẵn ping/traceroute (scapy, icmplib, pythonping...) cho phần cài đặt chính.

### Cài đặt
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv traceroute tcpdump wireshark git
git clone <repo-url> && cd icmp-ping-traceroute
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### Kiểm tra môi trường (làm ngay ngày 1)
```bash
ping -c 3 8.8.8.8
traceroute 8.8.8.8
traceroute hust.edu.vn
```
Nếu `traceroute` ra toàn `* * *` từ hop 2, đổi chế độ mạng của VM.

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

```bash
# Ping
sudo .venv/bin/python src/ping.py 8.8.8.8 -c 5

# Traceroute
sudo .venv/bin/python src/traceroute.py hust.edu.vn -m 30 -q 3

# Lưu dữ liệu từng probe để vẽ RTT
sudo .venv/bin/python src/traceroute.py hust.edu.vn -m 30 -q 3 -w 2 --csv docs/results/traceroute_hust.csv
python src/plot_rtt.py docs/results/traceroute_hust.csv -o docs/results/traceroute_hust_rtt.png

# Test
pytest tests/
```
> Dùng đường dẫn Python của venv khi chạy `sudo` để không mất môi trường ảo.

`traceroute.py` dùng UDP probe và nhận ICMP qua raw socket. Mỗi dòng CSV là một probe; khi timeout, trường `address` và `rtt_ms` để trống. `reached=1` nghĩa là nhận được ICMP Destination Unreachable / Port Unreachable (Type 3, Code 3) từ IP đích.

## 6. Kế hoạch 4 ngày

| Ngày | TMinh | QMinh | Kết quả cuối ngày |
|---|---|---|---|
| 1 | Đọc K&R 5.6, RFC 792. Viết `checksum()`, `build_icmp_echo()` | Dựng VM, viết hàm nhận gói, bóc IP header (theo IHL), parse ICMP | Gửi 1 Echo Request, nhận Echo Reply |
| 2 | Hoàn thiện ping: vòng gửi/nhận, timeout, RTT, thống kê, `-c`, `-t` | Viết traceroute: tăng TTL, bắt Time Exceeded, dừng ở đích, 3 probe/hop | Ping ổn định, traceroute chạy được ít nhất 1 host |
| 3 | Chạy thực nghiệm host trong nước và quốc tế, chụp Wireshark, chú thích field ICMP | Xử lý `* * *`, so sánh với `traceroute` hệ thống, vẽ biểu đồ RTT theo hop | Đủ số liệu, capture, biểu đồ |
| 4 | Viết lý thuyết, tài liệu tham khảo cho báo cáo/slide | Viết thực nghiệm, demo, quay video demo dự phòng | Tập thuyết trình 2 lượt, hỏi đáp chéo, nộp bài |

Dự phòng: nếu ngày 2 traceroute chưa xong, làm bản 1 probe/hop trước, ngày 3 mới nâng lên 3 probe và timeout hoàn chỉnh.

## 7. Quy trình GitHub

- Nhánh: `main` (ổn định), `feature/ping`, `feature/traceroute`, `docs/report`.
- Commit theo dạng `feat:`, `fix:`, `docs:`, `test:`.
- Merge vào `main` bằng Pull Request, người kia review trước khi merge.
- Không commit file `.pcapng` lớn (>20 MB); chỉ commit bản đã cắt gọn.
- `.gitignore` tối thiểu: `__pycache__/`, `.venv/`, `*.pyc`.

## 8. Lưu ý kỹ thuật dễ vấp

- **Checksum**: cộng từng cặp 16-bit, cuộn carry, lấy bù 1; tính khi trường checksum = 0.
- **Nhận gói**: raw socket trả về cả IP header, bóc theo IHL rồi mới đọc ICMP.
- **Time Exceeded / Unreachable**: gói gốc được nhúng bên trong, đối chiếu `identifier`/`sequence` để chắc là reply của mình.
- **Timeout**: dùng `select` hoặc `settimeout` để không bị treo.
- **`* * *`**: router chặn hoặc giới hạn ICMP, firewall drop probe, đường về khác, timeout quá ngắn.
