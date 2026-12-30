"""Mở API cho n8n (branches/orchestrator/workflow_api.py) trên cùng sổ với màn hình. Docker gọi tệp này; không dùng Docker thì n8n/run_with_n8n.py tự mở."""
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402,F401
import app as may_chu  # noqa: E402
import open_round as vong_mo  # noqa: E402
import uvicorn  # noqa: E402

def doi_vong_thi_tat():
    """Người chọn vòng khác ở màn hình thì tắt; Docker tự mở lại với bộ luật và sổ mới."""
    dau = vong_mo.dang_mo()
    while vong_mo.dang_mo() == dau:
        time.sleep(1)
    os._exit(0)


if __name__ == "__main__":
    threading.Thread(target=doi_vong_thi_tat, daemon=True).start()
    os.environ["MEDAKA_SO"] = str(may_chu.chuan_bi())   # sổ chưa mở được thì dừng ở đây, màn hình nói lý do
    uvicorn.run("workflow_api:app", host="127.0.0.1", port=int(os.environ.get("MEDAKA_CONG_API", 8016)), log_level="warning")
