"""Đọc và soát bảng điểm Excel của ban tổ chức. Tính lại từ điểm từng giám khảo rồi so với tổng, trung bình và thứ hạng đang ghi. Không sửa tệp.

Mẫu bảng: trang "Điểm" có hàng tên cột, hàng "Tối đa", rồi mỗi phiếu một hàng. Trang "Tổng hợp" có mỗi hồ sơ một hàng.
"""
import io
import re
from collections import defaultdict

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter, range_boundaries

import sheet_languages as bang_tieng
from combine_scores import la_so

O = re.compile(r"(?:(?:'([^']+)'|([\w.À-ỹ]+))!)?(\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)")
QUA_LON = 5000
COT = ("Hồ sơ", "Giám khảo", "Có quan hệ", "Tổng")


QUAN_HE = {"yes": "có", "no": "không", "有": "có", "是": "có", "沒有": "không", "没有": "không", "否": "không", "無": "không"}   # bảng tiếng Anh, tiếng Trung


class LoiBang(ValueError):
    pass


def _o_dung(cong_thuc, trang):
    """Các ô mà công thức đọc: {(trang, 'D5')}."""
    ra = set()
    for a, b, vung in O.findall(cong_thuc):
        c1, r1, c2, r2 = range_boundaries(vung.replace("$", ""))
        if (c2 - c1 + 1) * (r2 - r1 + 1) > QUA_LON:
            raise LoiBang(f"công thức {cong_thuc} đọc vùng quá lớn")
        ra |= {(a or b or trang, f"{get_column_letter(c)}{r}") for c in range(c1, c2 + 1) for r in range(r1, r2 + 1)}
    return ra


class Bang:
    def __init__(self, noi_dung, tieu_chi=()):
        import intake_channels as kenh   # nằm trong hàm: kenh nạp sổ, mà sổ nạp tệp này
        kenh.xet_excel(noi_dung)
        try:
            self.ct, self.gt = load_workbook(io.BytesIO(noi_dung)), load_workbook(io.BytesIO(noi_dung), data_only=True)
        except Exception as e:
            raise LoiBang("không mở được tệp Excel") from e
        for wb in (self.ct, self.gt):
            bang_tieng.ve_viet(wb, {"Điểm": [*COT, *tieu_chi, *(f"Nhận xét: {t}" for t in tieu_chi)], "Tổng hợp": ["Hồ sơ", "Trung bình", "Hạng"]})
        for t in ("Điểm", "Tổng hợp"):
            if t not in self.ct.sheetnames:
                raise LoiBang(f"thiếu trang “{t}”")

    def hien(self, trang, o, sau=0):
        """Giá trị bảng đang hiện: bản Excel đã lưu; chưa lưu thì tự tính SUM, AVERAGE và phép cộng."""
        ct, gt = self.ct[trang][o].value, self.gt[trang][o].value
        if not (isinstance(ct, str) and ct.startswith("=")) or gt is not None:
            return gt
        ham = re.fullmatch(r"=\s*(SUM|AVERAGE)\(([^()]*)\)\s*|=\s*([^()*/\-&\"]+)", ct, re.I)
        if not ham or sau > 5:
            return None
        ds = [self.hien(t, x, sau + 1) for t, x in sorted(_o_dung(ct, trang)) if t in self.ct.sheetnames]
        ds = [x for x in ds if la_so(x)]
        return None if not ds else sum(ds) / len(ds) if (ham[1] or "").upper() == "AVERAGE" else sum(ds)

    def soat_o(self, trang, o, can_doc, dung, ten):
        """Một ô tổng hoặc trung bình: công thức có đọc đúng ô không, giá trị có đúng không."""
        ct, noi, ra = self.ct[trang][o].value, f"trang {trang}, ô {o}", []
        dang = self.hien(trang, o)
        if isinstance(ct, str) and ct.startswith("=") and (doc := _o_dung(ct, trang)) != can_doc:
            chu = [f"thiếu {', '.join(x for _, x in sorted(can_doc - doc))}" if can_doc - doc else "", f"đọc nhầm {', '.join(x for _, x in sorted(doc - can_doc))}" if doc - can_doc else ""]
            ra.append({"loai": "sai_tham_chieu", "noi": noi, "noi_dung": f"công thức {ten} " + " và ".join(filter(None, chu)) + (f"; đang hiện {dang:g}, tính lại là {dung:g}" if la_so(dang) and dung is not None else "")})
        elif dang is None:
            ra.append({"loai": "bo_trong", "noi": noi, "noi_dung": f"chưa có {ten}, hoặc Excel chưa tính"})
        elif not la_so(dang):
            ra.append({"loai": "khong_phai_so", "noi": noi, "noi_dung": f"{ten} ghi “{dang}”, không phải số"})
        elif dung is not None and abs(dang - dung) > 0.005:
            ra.append({"loai": "tong_sai", "noi": noi, "noi_dung": f"{ten} đang hiện {dang:g}, tính lại là {dung:g}"})
        return ra


def doc_bang(noi_dung, tieu_chi):
    """Trả ({hồ sơ: [phiếu]}, {hồ sơ hoặc '' (cả bảng): [lỗi]}). Điểm giữ nguyên như trong ô."""
    b, loi, phieu = Bang(noi_dung, [t["ten"] for t in tieu_chi]), defaultdict(list), defaultdict(list)
    d = b.gt["Điểm"]
    dau = {str(o.value).strip(): o.column for o in d[1] if o.value is not None}
    cot = [dau.get(t["ten"]) for t in tieu_chi]
    for ten in COT:
        if ten not in dau:
            raise LoiBang(f"trang Điểm thiếu cột “{ten}”")
    ten_tc = {t["ten"] for t in tieu_chi}
    la = [k for k in dau if k not in ten_tc | set(COT) and not k.startswith("Nhận xét")]
    if None in cot or la:
        thieu = [t["ten"] for t, c in zip(tieu_chi, cot) if c is None]
        raise LoiBang("tiêu chí khác thể lệ: " + "; ".join(filter(None, [f"thiếu {', '.join(thieu)}" if thieu else "", f"lạ {', '.join(la)}" if la else ""])))
    for t, c in zip(tieu_chi, cot):
        if (m := d.cell(2, c).value) != t["diem"]:
            loi[""].append({"loai": "khac_thang", "noi": f"trang Điểm, ô {get_column_letter(c)}2", "noi_dung": f"{t['ten']} ghi tối đa {m}, thể lệ là {t['diem']}"})
    o_tong = defaultdict(list)
    for r in range(3, d.max_row + 1):
        ma, gk = (str(d.cell(r, dau[k]).value or "").strip() for k in ("Hồ sơ", "Giám khảo"))
        diem = [d.cell(r, c).value for c in cot]
        if not ma and not gk and not any(x is not None for x in diem):
            continue
        if not ma or not gk:
            loi[ma].append({"loai": "bo_trong", "noi": f"trang Điểm, dòng {r}", "noi_dung": "thiếu mã hồ sơ hoặc tên giám khảo"})
            continue
        qh = str(d.cell(r, dau["Có quan hệ"]).value or "").strip().lower()
        qh = QUAN_HE.get(qh, "có" if re.match(r"(?:có|co|yes)\b|有", qh) else qh)   # "Có, em họ" cũng là có
        if qh not in ("có", "không"):
            loi[ma].append({"loai": "bo_trong", "noi": f"trang Điểm, dòng {r}", "noi_dung": "giám khảo chưa khai có quan hệ với đội hay không"})
        nx = [str(d.cell(r, dau[f"Nhận xét: {t['ten']}"]).value or "").strip() if f"Nhận xét: {t['ten']}" in dau else "" for t in tieu_chi]
        o = f"{get_column_letter(dau['Tổng'])}{r}"
        phieu[ma].append({"dong": r, "giam_khao": gk, "quan_he": qh == "có", "diem": diem, "nhan_xet": nx, "tong_ghi": b.hien("Điểm", o)})
        if qh != "có":
            o_tong[ma].append(("Điểm", o))
            du = all(map(la_so, diem))
            loi[ma] += b.soat_o("Điểm", o, {("Điểm", f"{get_column_letter(c)}{r}") for c in cot}, sum(diem) if du else None, "tổng")
    _soat_tong_hop(b, phieu, o_tong, loi)
    _nghi_khac_thang(phieu, tieu_chi, loi)
    return dict(phieu), {k: v for k, v in loi.items() if v}


def _soat_tong_hop(b, phieu, o_tong, loi):
    t = b.gt["Tổng hợp"]
    dau = {str(o.value).strip(): o.column for o in t[1] if o.value is not None}
    if not {"Hồ sơ", "Trung bình"} <= set(dau):
        raise LoiBang("trang Tổng hợp cần cột “Hồ sơ” và “Trung bình”")
    tb = {}
    for ma, ds in phieu.items():
        dung = [sum(p["diem"]) for p in ds if not p["quan_he"] and all(map(la_so, p["diem"]))]
        tb[ma] = sum(dung) / len(dung) if dung else None
    dong = {str(t.cell(r, dau["Hồ sơ"]).value).strip(): r for r in range(2, t.max_row + 1) if t.cell(r, dau["Hồ sơ"]).value}
    for ma in phieu:
        if ma not in dong:
            loi[ma].append({"loai": "bo_trong", "noi": "trang Tổng hợp", "noi_dung": f"không có dòng của {ma}"})
            continue
        loi[ma] += b.soat_o("Tổng hợp", f"{get_column_letter(dau['Trung bình'])}{dong[ma]}", set(o_tong[ma]), tb[ma], "trung bình")
        if "Hạng" in dau and tb[ma] is not None:
            o = f"{get_column_letter(dau['Hạng'])}{dong[ma]}"
            ghi, dung = b.hien("Tổng hợp", o), 1 + sum(x is not None and round(x, 6) > round(tb[ma], 6) for x in tb.values())
            if ghi is not None and ghi != dung:
                loi[ma].append({"loai": "sai_hang", "noi": f"trang Tổng hợp, ô {o}", "noi_dung": f"thứ hạng đang ghi {ghi}, tính lại là {dung}"})


def _nghi_khac_thang(phieu, tieu_chi, loi):
    """Một người chấm mọi ô không quá 10 trong khi người khác vượt 10 ở mọi tiêu chí: có thể chấm theo thang 10. Chỉ hỏi, không quy đổi."""
    if min(t["diem"] for t in tieu_chi) <= 10:
        return
    for ma, ds in phieu.items():
        du = [p for p in ds if not p["quan_he"] and all(map(la_so, p["diem"]))]
        thap = [p for p in du if max(p["diem"]) <= 10]
        if thap and any(min(p["diem"]) > 10 for p in du):
            loi[ma] += [{"loai": "khac_thang", "noi": f"trang Điểm, dòng {p['dong']}", "noi_dung": "mọi điểm đều không quá 10, có thể giám khảo chấm theo thang 10. Cần hỏi lại"} for p in thap]
