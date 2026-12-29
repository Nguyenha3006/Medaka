#!/bin/sh
# Chạy trong Docker: lần đầu nhập và bật luồng Medaka, những lần sau giữ nguyên luồng bạn đã sửa trong n8n.
# Muốn nhập lại luồng gốc: docker compose exec n8n rm /home/node/.n8n/da-nhap-medaka-khoa && docker compose restart n8n
# Luồng gọi Medaka bằng khóa máy ở /khoa/khoa-may.txt, điền vào lúc nhập.
set -e
DAU=/home/node/.n8n/da-nhap-medaka-khoa
if [ ! -f "$DAU" ]; then
  (umask 077; sed "s/__KHOA_MAY__/$(cat /khoa/khoa-may.txt)/g" /luong/medaka.json > /tmp/medaka.json)
  n8n import:workflow --input=/tmp/medaka.json
  rm -f /tmp/medaka.json
  n8n publish:workflow --id=medakaLuongChinh
  touch "$DAU"
fi
exec n8n start
