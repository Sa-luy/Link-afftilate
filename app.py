# -*- coding: utf-8 -*-
"""
Web đổi link Shopee -> link affiliate. Chạy trên VPS (Docker) hoặc trên máy.

Cấu hình bằng biến môi trường (KHÔNG ghi Secret vào code):
  AFFILIATE_ID   mã affiliate Shopee (mặc định 17339110411)
  APP_ID, SECRET Shopee Affiliate Open API (tùy chọn) -> link rút gọn s.shopee.vn/xxxx
  HOST, PORT     mặc định 0.0.0.0:8000
Chưa có Open API / API lỗi -> ghép link an_redir với AFFILIATE_ID (vẫn tính hoa hồng).
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

THU_MUC = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))


# ---------------------------------------------------------------- cấu hình
def doc_cau_hinh():
    return {
        "affiliate_id": re.sub(r"\D", "", os.environ.get("AFFILIATE_ID", "17339110411")),
        "sub_id": os.environ.get("SUB_ID", ""),
        "app_id": os.environ.get("APP_ID", ""),
        "secret": os.environ.get("SECRET", ""),
    }


# ---------------------------------------------------------------- xử lý link
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


def mo_rong_link_ngan(url):
    """s.shopee.vn/xxx, shp.ee/xxx -> link đầy đủ (theo chuyển hướng)."""
    class KhongTheo(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener(KhongTheo)
    for _ in range(6):
        host = urllib.parse.urlparse(url).netloc
        if not re.search(r"(^|\.)(s\.shopee\.vn|shp\.ee|shope\.ee)$", host):
            break
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            r = opener.open(req, timeout=15)
            moi = r.headers.get("Location")
        except urllib.error.HTTPError as e:
            moi = e.headers.get("Location")
        if not moi:
            break
        url = urllib.parse.urljoin(url, moi)
    # link an_redir -> lấy origin_link bên trong
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    if "origin_link" in q:
        url = q["origin_link"][0]
    return url


def tach_ma_sp(url):
    """Trả về (shop_id, item_id) nếu tìm thấy."""
    m = re.search(r"-i\.(\d+)\.(\d+)", url) or re.search(r"/product/(\d+)/(\d+)", url)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"/([^/?#]+)/(\d{5,})/(\d{5,})", url)  # shopee.vn/ten-shop/123/456
    if m:
        return m.group(2), m.group(3)
    return None, None


def chuan_hoa(url):
    url = url.strip()
    if not url:
        return None
    if not url.startswith("http"):
        url = "https://" + url
    goc = mo_rong_link_ngan(url)
    shop, item = tach_ma_sp(goc)
    sach = f"https://shopee.vn/product/{shop}/{item}" if shop else goc.split("?")[0]
    return {"nhap": url, "goc": goc, "shop_id": shop, "item_id": item, "link_sach": sach}


def link_an_redir(link_sach, aff_id, sub_id=""):
    q = {"origin_link": link_sach, "affiliate_id": aff_id}
    if sub_id:
        q["sub_id"] = sub_id
    return "https://s.shopee.vn/an_redir?" + urllib.parse.urlencode(q)


# ---------------------------------------------------------------- Shopee Affiliate Open API
# API chính thức: https://open-api.affiliate.shopee.vn/graphql (AppID + Secret lấy ở
# affiliate.shopee.vn -> Open API). Chữ ký: SHA256(AppID + Timestamp + Payload + Secret).
API_URL = "https://open-api.affiliate.shopee.vn/graphql"


def goi_open_api(app_id, secret, link, sub_id=""):
    import hashlib
    import time
    q = 'mutation{generateShortLink(input:{originUrl:%s,subIds:%s}){shortLink}}' % (
        json.dumps(link), json.dumps([sub_id] if sub_id else []))
    payload = json.dumps({"query": q}, separators=(",", ":"))
    ts = str(int(time.time()))
    ky = hashlib.sha256((app_id + ts + payload + secret).encode()).hexdigest()
    req = urllib.request.Request(API_URL, data=payload.encode(), headers={
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={ky}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read())
    if d.get("errors"):
        raise RuntimeError(d["errors"][0].get("message", "lỗi API"))
    return d["data"]["generateShortLink"]["shortLink"]


# ---------------------------------------------------------------- xử lý 1 yêu cầu
def xu_ly(ds_link, sub_id):
    cfg = doc_cau_hinh()
    sub_id = (sub_id or cfg.get("sub_id") or "").strip()
    sub_id = re.sub(r"[^A-Za-z0-9_]", "", sub_id)[:50]
    kq = []
    for l in ds_link:
        try:
            info = chuan_hoa(l)
        except Exception as e:
            info = {"nhap": l, "loi": f"Không đọc được link: {e}"}
        if info:
            kq.append(info)
    app_id, secret = str(cfg.get("app_id") or "").strip(), str(cfg.get("secret") or "").strip()
    thong_bao = ""
    for k in kq:
        if "loi" in k:
            continue
        loi_api = ""
        if app_id and secret:
            try:
                k["link_aff"] = goi_open_api(app_id, secret, k["link_sach"], sub_id)
                k["nguon"] = "Shopee Affiliate Open API"
            except Exception as e:
                loi_api = f"Open API lỗi: {e}"
        if not k.get("link_aff"):
            if cfg.get("affiliate_id"):
                k["link_aff"] = link_an_redir(k["link_sach"], cfg["affiliate_id"], sub_id)
                k["nguon"] = "Link ghép có mã affiliate"
                if loi_api:
                    k["canh_bao"] = loi_api
            else:
                k["loi"] = loi_api or "Chưa cấu hình AFFILIATE_ID"
                continue
        m = re.search(r"s\.shopee\.vn/([A-Za-z0-9]+)$", k["link_aff"])
        k["ma_code"] = m.group(1) if m else (k.get("item_id") or "")
    return {"ket_qua": kq, "thong_bao": thong_bao if thong_bao != "ok" else ""}


# ---------------------------------------------------------------- web server
class XuLy(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def gui(self, ma, noi_dung, kieu="application/json; charset=utf-8"):
        b = noi_dung.encode("utf-8") if isinstance(noi_dung, str) else noi_dung
        self.send_response(ma)
        self.send_header("Content-Type", kieu)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(THU_MUC, "index.html"), encoding="utf-8") as f:
                self.gui(200, f.read(), "text/html; charset=utf-8")
        elif self.path == "/health":
            self.gui(200, '{"ok":true}')
        else:
            self.gui(404, "{}")

    def do_POST(self):
        if self.path != "/api/doi-link":
            return self.gui(404, "{}")
        # chỉ nhận yêu cầu từ chính trang này
        goc = self.headers.get("Origin", "")
        if goc and urllib.parse.urlparse(goc).netloc != self.headers.get("Host", ""):
            return self.gui(403, '{"thong_bao":"Không cho phép"}')
        n = min(int(self.headers.get("Content-Length", 0)), 100_000)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self.gui(400, '{"thong_bao":"Dữ liệu sai"}')
        text = body.get("links", "")
        ds = re.findall(r"(?:https?://)?(?:[\w-]+\.)*(?:shopee\.vn|shp\.ee|shope\.ee)/\S*", text)
        if not ds:
            return self.gui(200, json.dumps({"ket_qua": [], "thong_bao": "Không thấy link Shopee nào."}, ensure_ascii=False))
        ds = list(dict.fromkeys(ds))[:50]
        self.gui(200, json.dumps(xu_ly(ds, body.get("sub_id", "")), ensure_ascii=False))


def main():
    sv = ThreadingHTTPServer((HOST, PORT), XuLy)
    print(f"Đang chạy: http://{HOST}:{PORT}/", flush=True)
    sv.serve_forever()


if __name__ == "__main__":
    main()
