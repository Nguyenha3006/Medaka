"""Đo Medaka trên hồ sơ do người khác viết: bản khóa d30b130 và bản đang dùng, cùng một bộ hồ sơ, mỗi bản chạy đúng một lần.

Thư mục nhận về gồm dap-an.xlsx và ho-so/<mã>/ (mẫu và lời nhắn gửi người viết: mau/answer-key-template.xlsx, blind-test/message-to-writers.md).
python blind_test.py kiem <thư mục>   kiểm đáp án từng dòng, soát thông tin thật, ghi dap-an.json. Không chạy AI.
python blind_test.py khoa <thư mục>   ghi khoa.json: mã băm của đáp án, hồ sơ và cả hai bản mã. Sau bước này không sửa gì nữa.
python blind_test.py chay <thư mục>   chạy AI thật. Từ chối nếu có gì khác bản khóa. Hồ sơ đã đọc xong thì không chạy lại.
python blind_test.py cham <thư mục>   chấm lại từ sổ, không gọi AI, ghi ket-qua.md.

Cách chấm, chốt trước khi đo và cố ý chọn cách khắt khe:
- Số liệu: đúng khi trùng cả loại, giá trị, tệp và trang.
- Lỗi: mâu thuẫn và cần hỏi trên cùng một số liệu là cùng một chỗ sai; khác mức thì tính bắt được nhưng nhầm mức.
- Slide thiếu một phần mà Medaka chỉ hỏi "chưa nhận ra phần đó": đếm riêng ở dòng "chỉ hỏi", không cộng vào số bắt được.
- Hỏi số thành viên khi không tệp nào ghi số: vẫn tính là báo ngoài đáp án.
- "Lỗi khác" mà Medaka chưa có luật: tính là sót.
- AI hỏng vì mạng hay hạn mức thì được chạy lại, và lần hỏng vẫn nằm trong sổ.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

GOC = Path(__file__).parents[1]
sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
import do_moi  # noqa: E402
import careful_read as doc_chac  # noqa: E402
import nhanh  # noqa: E402
from kiem import khuon  # noqa: E402
from ai_doc import tach_trang  # noqa: E402
from call_ai import goi_gemini  # noqa: E402
from doc_tep import DIEN_THOAI, EMAIL, doc_tep  # noqa: E402
from answer_key_template import nhap  # noqa: E402
from review_ledger import SoXem  # noqa: E402

BAN = {"khoa": "Bản khóa d30b130", "dang_dung": "Bản đang dùng (đọc hai lượt)"}
PHAN = {k: v["ten"] for k, v in khuon.nap(do_moi.KHUON)["phan_bat_buoc"].items()}


def _bam(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _tep(d):
    return [p for m in sorted((d / "ho-so").iterdir()) if m.is_dir() for p in sorted(m.iterdir()) if p.is_file()]


def thong_tin_that(d):
    """Email không thuộc example.* và số điện thoại trong hồ sơ: dấu hiệu có thông tin thật, mà tệp sẽ gửi cho AI bên ngoài."""
    ra = []
    for p in _tep(d):
        for t in tach_trang(doc_tep(p)):
            la = [m[0] for m in EMAIL.finditer(t["chu"]) if not re.search(r"@example\.\w+$", m[0], re.I)] + [m[0] for m in DIEN_THOAI.finditer(t["chu"])]
            ra += [f"{p.parent.name}/{p.name} trang {t['trang']}: có email hoặc số điện thoại trông như thật" for _ in la[:1]]
    return ra


def kiem(d):
    dap, sai = nhap(d)
    sai += thong_tin_that(d)
    if sai:
        sys.exit(f"CHƯA GHI: có {len(sai)} chỗ cần sửa\n" + "\n".join(sai))
    (d / "dap-an.json").write_bytes((json.dumps(dap, ensure_ascii=False, indent=1) + "\n").encode())
    print(f"Đã ghi dap-an.json: {len(dap['ten'])} hồ sơ, {len(dap['truong'])} mục số liệu, {len(dap['loi'])} lỗi, {len(dap['loi_khac'])} lỗi khác")


def _hien_tai(d):
    return {"ban_khoa": do_moi._hien_tai(), "ban_dang_dung": {"cach_doc": doc_chac.BAN, **{p.relative_to(GOC).as_posix(): _bam(p) for p in sorted((duong_dan.AI).glob("*.py")) if not p.name.startswith("test")}},
            "cach_cham": _bam(Path(__file__)), "dap_an": _bam(d / "dap-an.json"), "ho_so": {p.relative_to(d).as_posix(): _bam(p) for p in _tep(d)}}


def khoa(d):
    if (d / "khoa.json").exists():
        sys.exit("DỪNG: bộ này đã khóa. Muốn đổi thì làm bộ mới.")
    ht = _hien_tai(d)
    cu = json.loads(do_moi.KHOA.read_text(encoding="utf-8"))
    cu.pop("commit")
    if cu != ht["ban_khoa"]:
        sys.exit("DỪNG: loi/ hoặc khuon/ khác bản khóa d30b130")
    (d / "khoa.json").write_bytes((json.dumps({"luc": time.strftime("%Y-%m-%d %H:%M"), **ht}, ensure_ascii=False, indent=1) + "\n").encode())
    print("Đã khóa đáp án, hồ sơ, hai bản mã và cách chấm. Nên commit thư mục này trước khi chạy.")


def _con_khoa(d):
    if not (d / "khoa.json").exists():
        sys.exit("DỪNG: chưa khóa. Chạy: python blind_test.py khoa <thư mục>")
    cu = json.loads((d / "khoa.json").read_text(encoding="utf-8"))
    ht = _hien_tai(d)
    if khac := [k for k in ht if cu[k] != ht[k]]:
        sys.exit("DỪNG: đã thay đổi sau khi khóa: " + ", ".join(khac))


def chay(d, goi=goi_gemini):
    _con_khoa(d)
    for ban, doc in (("khoa", nhanh.chay_1), ("dang_dung", doc_chac.chay_1)):
        so = SoXem(d / "ket-qua" / ban)
        for m in sorted(p for p in (d / "ho-so").iterdir() if p.is_dir()):
            pb, _ = so.nop(m.name, [(p.name, p.read_bytes(), doc_tep(p)) for p in sorted(m.iterdir())])
            lan = so.phieu(m.name, pb)["lan_chay"]["1"]
            if lan and not lan["loi"]:
                print(BAN[ban], m.name, "đã chạy, bỏ qua", flush=True)
                continue
            t = time.time()
            r = doc(so, m.name, pb, do_moi.KHUON, goi=goi)
            nhanh.chay_2(so, m.name, pb, do_moi.KHUON)
            nhanh.chay_3(so, m.name, pb, do_moi.KHUON)
            with open(d / "ket-qua" / "thoi-gian.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"ban": ban, "ho_so": m.name, "giay": round(time.time() - t, 1), "loi": r["loi"]}, ensure_ascii=False) + "\n")
            print(BAN[ban], m.name, f"{time.time() - t:.0f}s", r["loi"] or "", flush=True)
    cham(d)


def cham_mot(so, dap):
    ma = sorted(dap["ten"])
    dung, sot, thua, _ = do_moi.cham_truong(so, dap["truong"], ma)
    d, nham, sot_loi, ngoai = do_moi.cham_loi(so, dap["loi"], ma)
    hoi = {m: " ".join(p["noi_dung"] for p in so.phieu(m)["phat_hien"] if p["chi_tieu"] == "phan_bat_buoc") for m in ma}
    chi_hoi = [x for x in sot_loi if x[1] == "thieu" and f"'{PHAN.get(x[2])}'" in hoi[x[0]]]
    bo = lambda x: x[2] == "phan_bat_buoc" and any(y[0] == x[0] for y in chi_hoi)  # noqa: E731
    ngoai = [x for x in ngoai if not bo(x)]
    sot_loi = [x for x in sot_loi if x not in chi_hoi]
    hs = [so.ho_so(m) for m in ma]
    return {"Số liệu đọc đúng": f"{len(dung)}/{len(dap['truong'])}", "Số liệu đọc thừa": len(thua), "Lỗi bắt được": f"{len(d) + len(nham)}/{len(dap['loi']) + len(dap['loi_khac'])}", "Trong đó nhầm mức": len(nham),
            "Thiếu phần, chỉ hỏi": len(chi_hoi), "Lỗi sót": len(sot_loi) + len(dap["loi_khac"]), "Báo ngoài đáp án": len(ngoai), "Cảnh báo người phải xem": sum(len(h["canh_bao"]) for h in hs),
            "Hồ sơ AI chưa đọc được": sum(h["ai_loi"] for h in hs)}, {"Số liệu sót": sot, "Số liệu thừa": thua, "Lỗi sót": [*sot_loi, *dap["loi_khac"]], "Thiếu phần, chỉ hỏi": chi_hoi, "Báo ngoài đáp án": ngoai}


def cham(d):
    dap = json.loads((d / "dap-an.json").read_text(encoding="utf-8"))
    dap.setdefault("loi_khac", [])
    kq = {b: cham_mot(SoXem(d / "ket-qua" / b), dap) for b in BAN}
    chu = [f"# Kết quả đo, {len(dap['ten'])} hồ sơ\n", "| | " + " | ".join(BAN.values()) + " |", "|---|---|---|"]
    chu += [f"| {k} | " + " | ".join(str(kq[b][0][k]) for b in BAN) + " |" for k in kq["khoa"][0]]
    for b, ten in BAN.items():
        chu.append(f"\n## {ten}, chi tiết\n")
        for k, ds in kq[b][1].items():
            chu += [f"{k}: {len(ds)}", *("- " + ", ".join(map(str, x)) for x in ds), ""]
    (d / "ket-qua" / "ket-qua.md").write_bytes(("\n".join(chu) + "\n").encode())
    print("\n".join(chu[:3 + len(kq["khoa"][0])]))
    return kq


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or sys.argv[1] not in ("kiem", "khoa", "chay", "cham"):
        sys.exit(__doc__)
    globals()[sys.argv[1]](Path(sys.argv[2]).resolve())
