# Link-afftilate – đổi link Shopee → link affiliate

Dán link Shopee (link dài hoặc `s.shopee.vn/...`) → nhận link affiliate + mã code. Chỉ dùng thư viện chuẩn Python.

## Biến môi trường
| Biến | Ý nghĩa |
|---|---|
| `AFFILIATE_ID` | Mã affiliate Shopee (mặc định `17339110411`) |
| `APP_ID`, `SECRET` | Shopee Affiliate Open API (tùy chọn) → link rút gọn `s.shopee.vn/xxxx`. **Không ghi vào repo.** |
| `PORT` | Cổng, mặc định `8000` |

## Triển khai
**Coolify / Dokploy (tên miền sslip.io tự cấp):** tạo app từ repo GitHub này → Build Pack: **Dockerfile** → cổng **8000** →
thêm biến môi trường ở trên (nếu có) → Deploy. Tên miền dạng `http://<chuoi>.<IP-VPS>.sslip.io`.

**Docker thường trên VPS:**
```bash
git clone https://github.com/Sa-luy/Link-afftilate.git && cd Link-afftilate
docker build -t link-aff . && docker run -d --restart unless-stopped -p 80:8000 --name link-aff link-aff
```
Mở `http://<IP-VPS-dấu-gạch>.sslip.io` (ví dụ IP 1.2.3.4 → `http://1-2-3-4.sslip.io`).

**Không Docker:** `PORT=8000 python3 app.py`
