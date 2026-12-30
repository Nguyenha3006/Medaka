"""Vòng đang mở: chương trình nào, ghi vào sổ nào.

Người chọn ở màn hình Mở vòng thì lựa chọn nằm ở du-lieu/dang-mo.json và thắng .env. Chưa chọn gì thì theo .env như trước.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
import paths as duong_dan  # noqa: E402
from ai_doc import doc_env  # noqa: E402

TEP, MAU_CUA = duong_dan.DU_LIEU / "dang-mo.json", "hk-agents"   # MAU_CUA: chương trình có sẵn hồ sơ mẫu


def goc():
    """Vòng ghi trong .env."""
    lay = lambda x: os.environ.get(x) or doc_env().get(x)  # noqa: E731
    ct = lay("MEDAKA_CHUONG_TRINH") or MAU_CUA
    return {"chuong_trinh": ct, "so": lay("MEDAKA_TEN_SO") or ("demo" if ct == MAU_CUA else ct)}


def _doc():
    try:
        d = json.loads(TEP.read_text(encoding="utf-8"))
        return d if all({"chuong_trinh", "so"} <= set(v) for v in (*([d["dang"]] if d["dang"] else []), *d["cac"])) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def dang_mo():
    return (_doc() or {"dang": None})["dang"] or goc()


def cac():
    """Mọi vòng từng mở từ màn hình, kèm vòng ghi trong .env."""
    ra = [goc()]
    return ra + [v for v in (_doc() or {"cac": []})["cac"] if v["so"] != ra[0]["so"]]


def chon(chuong_trinh, so):
    """Chọn lại vòng ghi trong .env thì không giữ lựa chọn nào, để sau này sửa .env vẫn có tác dụng."""
    v = {"chuong_trinh": chuong_trinh, "so": so}
    ds = [x for x in cac()[1:] if x["so"] != so] + ([v] if v != goc() else [])
    TEP.parent.mkdir(parents=True, exist_ok=True)
    tam = TEP.with_suffix(".tam")
    tam.write_text(json.dumps({"dang": v if v != goc() else None, "cac": ds}, ensure_ascii=False, indent=1), encoding="utf-8")
    tam.replace(TEP)
