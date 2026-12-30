#!/bin/bash
# Thử luồng bằng hai máy chủ tạm dùng chung một sổ trống, AI tắt hẳn, không dùng cả câu AI đã lưu sẵn. Chạy: bash test.sh. Không cần n8n.
cd "$(dirname "$0")"; export PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8
D=$(mktemp -d); W=$(cygpath -m "$D" 2>/dev/null || echo "$D"); mkdir "$D/so"
(cd ../branches/orchestrator; MEDAKA_SO="$W/so" PYTHONPATH=../../test exec python -W ignore -c "import isolate_env as moi_truong, call_ai as goi_ai, pathlib, uvicorn; goi_ai.DA_LUU = pathlib.Path('khong-co'); uvicorn.run('workflow_api:app', port=8019, log_level='error')") & A=$!
(cd ../server; PYTHONPATH=../test exec python -W ignore -c "import isolate_env as moi_truong, call_ai as goi_ai, pathlib, sys, uvicorn, app as may_chu; goi_ai.DA_LUU = pathlib.Path('khong-co'); uvicorn.run(may_chu.tao_app(sys.argv[1]), port=8029, log_level='error')" "$W/so") & B=$!
trap 'kill $A $B 2>/dev/null; wait 2>/dev/null; rm -rf "$D"' EXIT
for i in $(seq 40); do curl -s -o /dev/null http://127.0.0.1:8019/suc-khoe && curl -s -o /dev/null http://127.0.0.1:8029/api/tong && break; sleep .5; done
MEDAKA_API=http://127.0.0.1:8019 MEDAKA_MAN=http://127.0.0.1:8029 node test_workflow.mjs
