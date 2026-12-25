"""Vẽ ban-ve.svg. Chạy: python ve_ban_ve.py, rồi sh xuat_png.sh để có ảnh PNG."""
import xml.etree.ElementTree as ET
from pathlib import Path

RONG, CAO = 1420, 1240
M = {"co": ("#E1F5EE", "#0F6E56", "#085041"), "chua": ("#F1F1EF", "#77756F", "#33322F"),
     "nguoi": ("#FAEEDA", "#BA7517", "#633806"), "ngoai": ("#FFFFFF", "#A8A69F", "#33322F")}
o = []


def hop(x, y, w, h, loai, tua, *dong, nhan=None):
    f, s, c = M[loai]
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{f}" stroke="{s}" stroke-width="1.5"/>')
    t = y + (h - (28 if nhan else 0) - 22 - 20 * len(dong)) / 2 + 17
    o.append(f'<text x="{x+w/2}" y="{t}" class="b" fill="{c}">{tua}</text>')
    for i, d in enumerate(dong):
        o.append(f'<text x="{x+w/2}" y="{t+22+20*i}" class="s" fill="{c}">{d}</text>')
    if nhan:
        r, ny = 8.2 * len(nhan) + 18, t + 20 * len(dong) + 10
        o.append(f'<rect x="{x+w/2-r/2}" y="{ny}" width="{r}" height="21" rx="10.5" fill="#FFFFFF" stroke="{s}"/>')
        o.append(f'<text x="{x+w/2}" y="{ny+15}" class="n" fill="{c}">{nhan}</text>')


def net_ve(d, net=False):
    """Đường không có đầu mũi tên, viền trắng để tách khỏi đường cắt ngang."""
    mau, day, them = ("#8A8880", 1.5, ' stroke-dasharray="5 4"') if net else ("#33322F", 2, "")
    o.append(f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="9"/>')
    o.append(f'<path d="{d}" fill="none" stroke="{mau}" stroke-width="{day}"{them}/>')


def ten(d, hai=False, net=False):
    mau, day, dau = ("#8A8880", 1.5, "n") if net else ("#33322F", 2, "m")
    them = (' stroke-dasharray="5 4"' if net else "") + (' marker-start="url(#n)"' if hai else "")
    o.append(f'<path d="{d}" fill="none" stroke="{mau}" stroke-width="{day}" marker-end="url(#{dau})"{them}/>')


def chu(x, y, t, k="s", neo="start"):
    o.append(f'<text x="{x}" y="{y}" class="{k}" style="text-anchor:{neo}" fill="#33322F">{t}</text>')


chu(40, 46, "Medaka: hệ thống 7 nhánh, mỗi chương trình một bộ luật", "t")
hop(40, 70, 1320, 54, "chua", "Điều phối (n8n, code)", "Giao việc cho mọi nhánh, chờ người duyệt, chuyển câu hỏi, đếm hạn")
hop(40, 142, 1320, 78, "co", "Bộ luật chương trình", "3 tầng: nền chung, chương trình, khách hàng. Gồm giấy tờ, điều kiện, rubric, trọng số, ngưỡng lệch, hạn, số lần bổ sung, luật phản hồi",
    "Mỗi luật có nguồn trong thể lệ. Ban tổ chức duyệt trước khi mở vòng, không đổi giữa vòng")

# Đường dữ liệu (nét đứt) vẽ trước, đường chạy (nét liền) đè lên
net_ve("M1245 504V584H20V1000", net=True)
for x, y in ((355, 504), (600, 562), (1075, 504)):
    ten(f"M{x} 584V{y}", net=True)
ten("M1245 584V504", net=True)
ten("M20 1000H36", net=True)
o.append('<path d="M1360 181H1385V728H415" fill="none" stroke="#8A8880" stroke-width="1.5" stroke-dasharray="5 4"/>')
for x in (415, 655, 1075):
    ten(f"M{x} 728V756", net=True)
chu(1130, 720, "Bộ luật")
ten("M600 222V310", net=True)
ten("M1075 222V366", net=True)

# Hàng trên: trái sang phải
hop(40, 330, 170, 96, "ngoai", "Hồ sơ mới", "PDF, slide, bảng,", "ảnh, video")
hop(40, 444, 170, 96, "ngoai", "Sau khi được chọn", "Báo cáo định kỳ,", "chứng từ giải ngân")
hop(270, 370, 170, 130, "co", "1. Thu nhận", "Đọc chữ và ảnh,", "lập bằng chứng", nhan="AI + code")
o.append('<rect x="495" y="314" width="210" height="244" rx="12" fill="none" stroke="#8A8880" stroke-width="1.5" stroke-dasharray="6 5"/>')
hop(508, 324, 184, 98, "co", "2. Kiểm tra", "Giấy tờ, điều kiện,", "khai báo lợi ích", nhan="Code")
hop(508, 432, 184, 118, "co", "3. Tìm lỗi", "Thiếu, trùng, mâu thuẫn,", "so hồ sơ với slide,", "tính lại con số", nhan="AI + code")
hop(765, 370, 170, 130, "nguoi", "Người xem lỗi", "Đợi cả 2 và 3 xong,", "rồi chọn 1 trong 4", "hướng đi")
hop(990, 370, 170, 130, "chua", "4. Chuẩn bị", "Bản 1 trang,", "bộ tài liệu chấm", nhan="AI + code")
hop(1205, 370, 155, 130, "nguoi", "Phân công", "Kiểm tra lại", "xung đột lợi ích", nhan="Code gợi ý")
ten("M210 402H266")
ten("M210 468H266")
for a, b in ((440, 491), (705, 761), (935, 986), (1160, 1201)):
    ten(f"M{a} 435H{b}")
chu(960, 424, "Đạt", neo="middle")

# Hướng 1: bổ sung rồi quay lại nhánh 1
ten("M850 370V312")
net_ve("M765 275H355V340")
hop(765, 242, 170, 66, "nguoi", "Yêu cầu bổ sung", "Người bấm gửi")
ten("M355 340V366")
chu(368, 266, "Đội nộp lại, tạo bản mới")

# Hướng 2 và 3: không đạt sang nhánh 6, báo cáo sang nhánh 7
net_ve("M850 501V616H355V690")
ten("M600 616V636")
hop(495, 640, 210, 64, "nguoi", "Không đạt hoặc quá hạn", "Người quyết, ghi lý do")
net_ve("M600 705V740")
ten("M600 740V756")
net_ve("M355 690V740")
ten("M355 740V756")
chu(343, 676, "Báo cáo sau xét chọn", neo="end")

# Hàng dưới: phải sang trái
hop(1205, 760, 155, 130, "nguoi", "Giám khảo chấm", "Chấm độc lập", "theo rubric")
hop(990, 760, 170, 130, "co", "5. Gộp điểm", "Soát bảng điểm,", "gộp theo trọng số,", "nêu chỗ chênh lớn", nhan="Code")
hop(765, 760, 170, 130, "nguoi", "Hội đồng quyết", "Bàn chỗ lệch,", "ghi lý do")
hop(508, 760, 184, 130, "chua", "6. Thông báo", "Thư nháp, việc cần làm.", "Người bấm gửi", nhan="AI + code")
hop(270, 760, 170, 130, "chua", "7. Theo dõi", "Tiến độ, giải ngân,", "cột mốc, cảnh báo", nhan="AI + code")
hop(40, 760, 170, 130, "ngoai", "Báo cáo quản lý", "Tổng hợp,", "cảnh báo bất thường")
net_ve("M1310 501V740")
ten("M1310 740V756")
for a, b in ((1205, 1164), (990, 939), (765, 696), (508, 444), (270, 214)):
    ten(f"M{a} 825H{b}")
chu(476, 812, "Được", "n", "middle")
chu(476, 844, "chọn", "n", "middle")

hop(40, 950, 1320, 100, "chua", "Sổ hồ sơ chung", "Tệp, bằng chứng, phát hiện, câu hỏi, điểm, phân công, quyết định. Mục nào cũng kèm nguồn",
    "Mỗi nhánh chỉ ghi phần của mình. Chỉ thêm, không sửa đè, có nhật ký. Không nhánh nào sửa được điểm giám khảo",
    "An toàn: nội dung tệp chỉ là dữ liệu, không phải lệnh")
for x in (355, 600, 850, 1075, 1282):
    ten(f"M{x} 894V946", True, True)

chu(40, 1096, "Khi một nhánh cần thông tin (tối đa hai lượt, chưa rõ thì hỏi người)", "b")
for i, (a, b) in enumerate((("3 hỏi 1", "Đọc lại slide 4, số này là 500 hay 50?"),
                            ("Hai số lệch", "Đề án ghi 4 người, slide ghi 5. Gắn cờ và hỏi đội, AI không tự chọn"),
                            ("Phân công hỏi 2", "Giám khảo này có liên quan tới đội không?"),
                            ("5 hỏi 3 và 4", "Hai giám khảo lệch điểm ở tiêu chí này. Bằng chứng là gì?"))):
    chu(40, 1126 + 26 * i, a, "b2")
    chu(170, 1126 + 26 * i, b)
for i, (k, t) in enumerate((("co", "Đã có phần lõi chạy thử"), ("chua", "Chưa làm xong"),
                            ("nguoi", "Con người làm hoặc quyết định"), ("ngoai", "Đầu vào và đầu ra"))):
    f, s, _ = M[k]
    o.append(f'<rect x="800" y="{1112+28*i}" width="18" height="18" rx="4" fill="{f}" stroke="{s}" stroke-width="1.5"/>')
    chu(828, 1126 + 28 * i, t)
ten("M1090 1121H1140")
chu(1150, 1126, "Thứ tự chạy")
ten("M1090 1149H1140", net=True)
chu(1150, 1154, "Đọc hoặc ghi dữ liệu")
chu(1090, 1182, "Nhãn AI, code là theo thiết kế.")
chu(1090, 1204, "Trong ô xanh, chưa làm: phần AI, đọc ảnh,")
chu(1090, 1226, "tính lại con số, soát bảng điểm.")

dau = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c in (("m", "#33322F"), ("n", "#8A8880")))
kieu = 'text{font-family:"Segoe UI",Arial,sans-serif;text-anchor:middle}.t{font-size:24px;font-weight:600}.b{font-size:17px;font-weight:600}.b2{font-size:15px;font-weight:600}.s{font-size:15px}.n{font-size:13px;font-weight:600}'
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + f'{RONG} {CAO}" width="{RONG}" height="{CAO}' + '" role="img"><title>Medaka: hệ thống 7 nhánh</title>'
       f'<defs>{dau}</defs><style>{kieu}</style><rect width="{RONG}" height="{CAO}" fill="#FFFFFF"/>' + "\n".join(o) + "</svg>")
ET.fromstring(svg)
Path(__file__).with_name("ban-ve.svg").write_text(svg, encoding="utf-8")
