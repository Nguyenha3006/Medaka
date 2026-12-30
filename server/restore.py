"""Đưa bản sao lưu trở lại. Không xóa gì: sổ đang có cùng tên được đổi tên và giữ lại.

Tắt Medaka trước, rồi chạy: python server/restore.py <thư mục sao lưu>
Thư mục sao lưu là bản chép của du-lieu: trong đó mỗi sổ là một thư mục có tệp so.db, bộ luật tải lên từ màn hình nằm ở chuong-trinh.
"""
import json
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402


def cac_so(goc):
    return [p for p in sorted(Path(goc).iterdir()) if p.is_dir() and re.fullmatch(r"[\w-]{1,40}", p.name) and (p / "so.db").is_file()]


def _nguyen_ven(so):
    """Sổ mở được, và mọi tệp ghi trong sổ đều có trong bản sao lưu."""
    c = None
    try:
        c = sqlite3.connect(f"{(so / 'so.db').resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            return "sổ bị hỏng"
        thieu = [ten for ten, bam in c.execute("SELECT ten, bam FROM tep") if not (so / "tep" / bam).is_file()]
        return f"thiếu {len(thieu)} tệp gốc" if thieu else None
    except sqlite3.Error:
        return "không mở được sổ"
    finally:
        if c:
            c.close()


def _bo_luat(nguon, dich, luc):
    """Bộ luật tải lên từ màn hình và danh sách vòng đi kèm sổ: thiếu thì sổ khôi phục xong cũng không mở được."""
    for p in sorted((nguon / "chuong-trinh").glob("*.json")):
        moi = dich / "chuong-trinh" / p.name
        moi.parent.mkdir(exist_ok=True)
        if moi.exists() and moi.read_bytes() != p.read_bytes():
            moi.rename(moi.with_name(f"{p.name}.truoc-{luc}"))
        shutil.copyfile(p, moi)

    def vong(goc):
        try:
            return json.loads((goc / "dang-mo.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    if cu := vong(nguon):
        nay = vong(dich) or {"dang": cu["dang"], "cac": []}
        nay["cac"] += [v for v in cu["cac"] if v["so"] not in {x["so"] for x in nay["cac"]}]
        (dich / "dang-mo.json").write_text(json.dumps(nay, ensure_ascii=False, indent=1), encoding="utf-8")


def khoi_phuc(nguon, dich=None, luc=None):
    """Trả [(tên sổ, tên của sổ cũ được giữ lại hoặc None)]. Kiểm hết rồi mới chép."""
    nguon, dich = Path(nguon), Path(dich or duong_dan.DU_LIEU)
    if not nguon.is_dir():
        raise SystemExit(f"Không thấy thư mục {nguon}.")
    if not (ds := cac_so(nguon)):
        raise SystemExit(f"{nguon} không có sổ nào. Chọn thư mục mà bên trong có các thư mục sổ, ví dụ demo hoặc vong-1, mỗi sổ có tệp so.db.")
    if nguon.resolve() == dich.resolve():
        raise SystemExit("Đây chính là thư mục Medaka đang dùng, không phải bản sao lưu.")
    if hong := [f"{p.name}: {x}" for p in ds if (x := _nguyen_ven(p))]:
        raise SystemExit("Bản sao lưu này không đủ nên chưa khôi phục gì. " + "; ".join(hong) + ".")
    dich.mkdir(parents=True, exist_ok=True)
    luc, ra = luc or datetime.now().strftime("%m%d-%H%M%S"), []
    for p in ds:
        cu, moi, tam = None, dich / p.name, dich / f"{p.name}.dang-chep"
        shutil.rmtree(tam, ignore_errors=True)
        shutil.copytree(p, tam)
        if moi.exists():
            cu = f"{p.name[:21]}-truoc-{luc}"
            try:
                moi.rename(dich / cu)
            except OSError as e:
                shutil.rmtree(tam, ignore_errors=True)
                raise SystemExit(f"Sổ {p.name} đang được mở. Tắt Medaka rồi chạy lại.") from e
        tam.rename(moi)
        ra.append((p.name, cu))
    _bo_luat(nguon, dich, luc)
    return ra


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for ten, cu in khoi_phuc(sys.argv[1]):
        print(f"Đã khôi phục sổ {ten}." + (f" Sổ đang có trước đó được giữ lại với tên {cu}." if cu else ""))
    print("Mở lại Medaka để xem.")
