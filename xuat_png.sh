#!/bin/sh
# Xuất ban-ve.svg thành ban-ve.png bằng Chrome hoặc Edge. Chạy trong thư mục medaka: sh xuat_png.sh
B=$(ls "/c/Program Files/Google/Chrome/Application/chrome.exe" "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" 2>/dev/null | head -1)
D=$(mktemp -d); cp ban-ve.svg "$D/a.svg"
"$B" --headless=new --disable-gpu --user-data-dir="$(cygpath -w "$D/p")" --hide-scrollbars --window-size=1640,1410 --screenshot="$(cygpath -w "$D/a.png")" "file:///$(cygpath -m "$D/a.svg")" 2>&1 | tail -1
cp "$D/a.png" ban-ve.png
