"""Mở Medaka cùng n8n trên máy này, ba phần dùng chung một sổ. Chạy: python n8n/run_with_n8n.py [tên sổ]. Bấm Ctrl+C để tắt cả ba.

- Màn hình Medaka: http://127.0.0.1:8020
- API cho n8n:     http://127.0.0.1:8016
- n8n:             http://127.0.0.1:5678, nộp hồ sơ ở /form/medaka-intake, nộp báo cáo của dự án được chọn ở /form/medaka-report
Trước khi nhận hồ sơ đầu tiên, duyệt bộ luật và thêm giám khảo ở http://127.0.0.1:8020/mo-vong
Bản Docker làm sẵn việc này. Không dùng Docker thì cài n8n riêng ở thư mục medaka-n8n cạnh thư mục này (đổi bằng biến MEDAKA_N8N). Lần đầu mở sẽ nhập và bật luồng medaka.json; sửa luồng xong thì chạy lại với --nhap-lai.
"""
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

DAY = Path(__file__).parent
sys.path.insert(0, str(DAY.parent))
import paths as duong_dan  # noqa: E402
import access_guard as cua  # noqa: E402
from app import chuan_bi, loi_chao  # noqa: E402

GOC = duong_dan.GOC
N8N = Path(os.environ.get("MEDAKA_N8N") or GOC.parent / "medaka-n8n")
MA_LUONG = "medakaLuongChinh"
CONG = {"màn hình": (8020, "/api/may"), "API": (8016, "/suc-khoe"), "n8n": (5678, "/healthz/readiness")}


def _song(cong, duong):
    try:
        return urllib.request.urlopen(f"http://127.0.0.1:{cong}{duong}", timeout=2).status == 200
    except OSError:
        return False


def moi_truong():
    """n8n chỉ nghe trên máy này, không gửi thống kê ra ngoài, dữ liệu nằm trong medaka-n8n/du-lieu."""
    return {**os.environ, "N8N_USER_FOLDER": str(N8N / "du-lieu"), "N8N_LISTEN_ADDRESS": "127.0.0.1", "N8N_HOST": "127.0.0.1", "N8N_PORT": "5678", "WEBHOOK_URL": "http://127.0.0.1:5678/",
            "N8N_DIAGNOSTICS_ENABLED": "false", "N8N_VERSION_NOTIFICATIONS_ENABLED": "false", "N8N_TEMPLATES_ENABLED": "false", "N8N_PERSONALIZATION_ENABLED": "false"}


def _n8n(*lenh, **k):
    return [["node", str(N8N / "node_modules/n8n/bin/n8n"), *lenh], {"env": moi_truong(), "cwd": str(N8N), **k}]


def nhap():
    """Khóa máy được điền vào một bản tạm rồi xóa bản đó; medaka.json trong thư mục này không có khóa."""
    tam = N8N / "du-lieu" / "medaka-tam.json"
    tam.parent.mkdir(parents=True, exist_ok=True)
    try:
        tam.write_text((DAY / "medaka.json").read_text(encoding="utf-8").replace("__KHOA_MAY__", cua.khoa_may(tao=True)), encoding="utf-8")
        for lenh in (("import:workflow", f"--input={tam}"), ("publish:workflow", f"--id={MA_LUONG}")):
            a, k = _n8n(*lenh, capture_output=True, text=True, encoding="utf-8", errors="replace")
            r = subprocess.run(a, **k)
            if r.returncode:
                sys.exit(f"n8n {lenh[0]} hỏng:\n{(r.stdout + r.stderr)[-1500:]}")
    finally:
        tam.unlink(missing_ok=True)
    (N8N / "du-lieu" / "da-nhap-khoa").touch()


def mo(so, nhap_lai=False):
    if ban := [t for t, (c, d) in CONG.items() if _song(c, d)]:
        sys.exit(f"Đang có chương trình khác dùng cổng của {', '.join(ban)}. Tắt chương trình đó trước.")
    if not (N8N / "node_modules/n8n").exists():
        sys.exit(f"Chưa có n8n ở {N8N}. Cài bằng: npm install n8n@2.50.20 trong thư mục đó.")
    if nhap_lai or not (N8N / "du-lieu" / "da-nhap-khoa").exists():
        print("Đang nhập luồng vào n8n...", flush=True)
        nhap()
    chay = [subprocess.Popen([sys.executable, "-W", "ignore", "-c", "import sys, uvicorn, app as may_chu; a = may_chu.tao_app(sys.argv[1]); may_chu.mo_tu_nhan(a); uvicorn.run(a, host='127.0.0.1', port=8020, log_level='warning')", str(so)], cwd=duong_dan.MAY_CHU)]
    try:
        # Màn hình mở trước để sổ được tạo xong.
        cho(["màn hình"], chay)
        chay.append(subprocess.Popen([sys.executable, "-W", "ignore", "-m", "uvicorn", "workflow_api:app", "--host", "127.0.0.1", "--port", "8016", "--log-level", "warning"], cwd=duong_dan.DIEU_PHOI, env={**os.environ, "MEDAKA_SO": str(so)}))
        a, k = _n8n("start", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        chay.append(subprocess.Popen(a, **k))
        print("Đang mở n8n. Lần đầu sau khi bật máy có thể mất vài phút.", flush=True)
        cho(["API", "n8n"], chay, 300)
        print("Đã mở. Làm trước: http://127.0.0.1:8020/mo-vong\nNộp hồ sơ: http://127.0.0.1:5678/form/medaka-intake\nNộp báo cáo dự án: http://127.0.0.1:5678/form/medaka-report\nMàn hình: http://127.0.0.1:8020\nTrang nộp cho thí sinh: địa chỉ ghi ở màn hình Bài nộp\nCtrl+C để tắt.", flush=True)
        while all(p.poll() is None for p in chay):
            time.sleep(1)
        print("Một trong ba phần đã dừng, tắt cả ba.")
    except KeyboardInterrupt:
        pass
    finally:
        for p in chay:
            p.terminate()


def cho(ten, chay, giay=90):
    het = time.time() + giay
    while not all(_song(*CONG[t]) for t in ten):
        if time.time() > het or any(p.poll() is not None for p in chay):
            raise SystemExit(f"Không mở được {', '.join(t for t in ten if not _song(*CONG[t]))}.")
        time.sleep(.5)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ten = next((x for x in sys.argv[1:] if not x.startswith("-")), None)
    print(loi_chao(), flush=True)
    mo(Path(ten) if ten and Path(ten).is_absolute() else chuan_bi(ten), "--nhap-lai" in sys.argv)
