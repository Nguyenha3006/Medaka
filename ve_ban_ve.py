"""Vẽ ban-ve.svg. Chạy: python ve_ban_ve.py, rồi sh xuat_png.sh để có ảnh PNG."""
import xml.etree.ElementTree as ET
from pathlib import Path

RONG, CAO = 1640, 1410
M = {"may": ("#E1F5EE", "#0F6E56", "#085041"), "nguoi": ("#FAEEDA", "#BA7517", "#633806"),
     "chung": ("#ECE7FA", "#5B3F9E", "#35215F"), "ngoai": ("#FFFFFF", "#A8A69F", "#33322F")}
MUC, XAM = "#33322F", "#8A8880"
o = []


def nhan_nho(x, y, t, loai):
    """Nhãn tròn ghi ai làm. x: giữa nhãn."""
    _, s, c = M[loai]
    r = 8.2 * len(t) + 18
    o.append(f'<rect x="{x-r/2}" y="{y}" width="{r}" height="21" rx="10.5" fill="#FFFFFF" stroke="{s}"/>')
    o.append(f'<text x="{x}" y="{y+15}" class="n" fill="{c}">{t}</text>')


def hop(x, y, w, h, loai, tua, *dong, nhan=None):
    f, s, c = M[loai]
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{f}" stroke="{s}" stroke-width="1.5"/>')
    t = y + (h - (28 if nhan else 0) - 22 - 20 * len(dong)) / 2 + 17
    o.append(f'<text x="{x+w/2}" y="{t}" class="b" fill="{c}">{tua}</text>')
    for i, d in enumerate(dong):
        o.append(f'<text x="{x+w/2}" y="{t+22+20*i}" class="s" fill="{c}">{d}</text>')
    if nhan:
        nhan_nho(x + w / 2, t + 20 * len(dong) + 10, nhan, loai)


def chang(y, h, ten_chang):
    o.append(f'<rect x="240" y="{y}" width="1320" height="{h}" rx="14" fill="#F8F7FB" stroke="#DDD8EA"/>')
    o.append(f'<text x="264" y="{y+31}" class="b" style="text-anchor:start" fill="{M["chung"][1]}">{ten_chang}</text>')


def net_ve(d):
    """Đường không có đầu mũi tên."""
    o.append(f'<path d="{d}" fill="none" stroke="{MUC}" stroke-width="2"/>')


def ten(d, hai=False, net=False):
    mau, day, dau = (XAM, 1.5, "n") if net else (MUC, 2, "m")
    them = (' stroke-dasharray="5 4"' if net else "") + (' marker-start="url(#n)"' if hai else "")
    o.append(f'<path d="{d}" fill="none" stroke="{mau}" stroke-width="{day}" marker-end="url(#{dau})"{them}/>')


def chu(x, y, t, k="s", neo="start"):
    o.append(f'<text x="{x}" y="{y}" class="{k}" style="text-anchor:{neo}" fill="{MUC}">{t}</text>')


# Tên và hai lớp dùng chung ở trên
chu(40, 47, "Medaka: từ lúc nhận hồ sơ tới đợt tiền cuối", "t")
chu(1600, 47, "7 nhánh: máy chỉ bằng chứng, người quyết", "s", "end")
hop(40, 72, 1560, 56, "chung", "Điều phối", "Giao việc cho từng nhánh, dừng ở chỗ cần người duyệt, đếm hạn. Màn hình tiếng Việt, Anh và Hong Kong; chạy cùng n8n cũng được")
hop(40, 142, 1560, 78, "chung", "Bộ luật chương trình",
    "Giấy tờ, điều kiện, rubric, trọng số, ngưỡng lệch, hạn, số lần bổ sung, lịch báo cáo và đợt tiền. Mỗi cuộc thi hay quỹ một bộ, điền bằng Excel",
    "Ban tổ chức duyệt trước khi mở vòng, không đổi giữa vòng. Cả ba chặng dưới đây đều theo bộ luật này")
ten("M900 222V246", net=True)

# Sổ chung bên trái, nối với cả ba chặng
chang(250, 310, "Nhận và kiểm")
chang(606, 294, "Chấm và quyết")
chang(946, 196, "Báo và theo dõi")
f, s, c = M["chung"]
o.append(f'<rect x="40" y="250" width="160" height="892" rx="10" fill="{f}" stroke="{s}" stroke-width="1.5"/>')
y = 346
for k, khoi in enumerate((("Sổ hồ sơ chung",), ("Tệp, bằng chứng,", "lỗi tìm thấy, câu hỏi,", "điểm, quyết định,", "đợt tiền"), ("Mục nào cũng", "kèm nguồn"),
                          ("Chỉ thêm,", "không sửa đè,", "ghi giờ và tên người"), ("Các nhánh hỏi nhau", "qua sổ này"), ("Không nhánh nào", "sửa được điểm", "giám khảo"),
                          ("Nằm trên máy của", "ban tổ chức"))):
    for d in khoi:
        o.append(f'<text x="120" y="{y}" class="{"b" if k == 0 else "s"}" fill="{c}">{d}</text>')
        y += 21
    y += 62
for y in (405, 753, 1060):
    ten(f"M204 {y}H236", True, True)

# Chặng 1
hop(264, 346, 200, 88, "ngoai", "Hồ sơ mới", "Trang nộp, hộp thư,", "thư mục")
hop(264, 448, 200, 88, "ngoai", "Báo cáo từng kỳ", "Dự án đã được chọn", "gửi về")
hop(504, 338, 176, 104, "may", "Xếp theo hạn", "Đúng hạn thì tự vào,", "trễ thì chờ người", nhan="Code")
hop(716, 366, 176, 140, "may", "1. Thu nhận", "Đọc chữ và ảnh,", "chép bằng chứng", "kèm số trang", nhan="AI + code")
o.append(f'<rect x="928" y="334" width="212" height="214" rx="12" fill="none" stroke="{XAM}" stroke-width="1.5" stroke-dasharray="6 5"/>')
hop(936, 342, 196, 84, "may", "2. Kiểm tra", "So với bộ luật", nhan="Code")
hop(936, 434, 196, 106, "may", "3. Tìm lỗi", "Thiếu, trùng, số lệch", "nhau, cộng lại tiền", nhan="AI + code")
hop(1176, 366, 176, 140, "nguoi", "Người xem lỗi", "Mở hai trang gốc", "cạnh nhau, chọn", "1 trong 4 hướng")
hop(1176, 258, 176, 58, "nguoi", "Yêu cầu bổ sung", "Người bấm gửi")
hop(1388, 366, 148, 140, "nguoi", "Không đạt", "hoặc quá hạn.", "Người quyết,", "ghi lý do")
ten("M464 390H500")
ten("M680 390H712")
ten("M464 480H712")
for a, b in ((892, 924), (1140, 1172), (1352, 1384)):
    ten(f"M{a} 436H{b}")
ten("M1264 366V320")
ten("M1176 287H804V362")
chu(818, 279, "Đội nộp lại, thành bản mới")

# Từ chặng 1 xuống chặng 2 (đạt) và chặng 3 (không đạt, báo cáo từng kỳ)
net_ve("M1536 436H1596V916H440")
o.append('<path d="M1580 906V925" stroke="#FFFFFF" stroke-width="10"/>')   # chừa khe ở chỗ hai đường cắt nhau
net_ve("M1298 507V583H1580V931H900")
net_ve("M1230 507V583H422")
ten("M440 916V990")
ten("M900 931V990")
ten("M422 583V650")
chu(1218, 577, "Đạt", "b2", "end")
chu(1312, 577, "Báo cáo từng kỳ", "b2")

# Chặng 2
X2 = [264 + 218 * i for i in range(6)]
hop(X2[0], 654, 182, 142, "may", "4. Chuẩn bị", "Bản 1 trang,", "bộ tài liệu chấm", nhan="AI + code")
hop(X2[1], 654, 182, 142, "nguoi", "Phân công", "Tránh người có", "liên quan tới đội", nhan="Code gợi ý")
hop(X2[2], 654, 182, 142, "nguoi", "Lớp tập chấm", "Chấm thử bài mẫu,", "xem lệch với chuẩn", nhan="Code tính lệch")
hop(X2[3], 654, 182, 142, "nguoi", "Giám khảo chấm", "Chấm độc lập", "theo rubric")
hop(X2[4], 654, 182, 142, "may", "5. Gộp điểm", "Soát bảng điểm, gộp", "theo trọng số, nêu", "chỗ chênh lớn", nhan="Code")
hop(X2[5], 654, 182, 142, "nguoi", "Hội đồng quyết", "Bàn chỗ lệch,", "ghi lý do")
hop(264, 826, 618, 58, "may", "Phòng hồ sơ", "Ba trợ lý dẫn qua từng trang gốc, trả lời kèm câu gốc")
nhan_nho(822, 845, "AI + code", "may")
for x in X2[:5]:
    ten(f"M{x+182} 725H{x+214}")
ten("M355 796V822")
ten("M882 855H1009V800")
net_ve("M1445 797V916")

# Chặng 3
X3 = [264 + 265 * i for i in range(5)]
hop(X3[0], 994, 212, 132, "may", "6. Thông báo", "Thư nháp có nguồn,", "việc cần làm", nhan="AI + code")
hop(X3[1], 994, 212, 132, "nguoi", "Người duyệt thư", "Đọc, sửa rồi tự gửi.", "Medaka không gửi")
hop(X3[2], 994, 212, 132, "may", "7. Theo dõi", "Lịch, nhắc hạn, đọc báo", "cáo, so với cam kết", nhan="AI + code")
hop(X3[3], 994, 212, 132, "nguoi", "Duyệt từng đợt tiền", "Đủ báo cáo mới tới lượt.", "Medaka không chuyển tiền")
hop(X3[4], 994, 212, 132, "ngoai", "Báo cáo quản lý", "Mỗi dự án một trang,", "nêu chỗ bất thường")
for x in X3[:4]:
    ten(f"M{x+212} 1060H{x+261}")
chu(767, 1049, "Được", "n", "middle")
chu(767, 1080, "chọn", "n", "middle")

# Nơi gọi AI
ten("M900 1146V1166", True, True)
hop(40, 1170, 1560, 80, "ngoai", "Nơi gọi AI: Gemini, ChatGPT, Claude, DeepSeek, Qwen… hoặc Ollama trên máy, mỗi lúc chọn một nơi",
    "Chỉ các ô ghi “AI + code” mới gọi. Email và số điện thoại được che trước khi gửi, trừ trang chỉ có ảnh. Chữ trong hồ sơ là dữ liệu, không phải lệnh",
    "AI chỉ đọc và viết nháp. Mã kiểm lại số và câu trích với hồ sơ gốc rồi mới dùng")

# Các nhánh giúp nhau, và chú thích
chu(40, 1290, "Các nhánh hỏi nhau, tối đa hai lượt, chưa rõ thì hỏi người", "b")
for i, (a, b) in enumerate((("3 hỏi 1", "Đọc lại slide 4, số này là 500 hay 50?"),
                            ("Hai số lệch", "Đề án ghi 4 người, slide ghi 5. Gắn cờ và hỏi đội, AI không tự chọn"),
                            ("Phân công hỏi 2", "Giám khảo này có liên quan tới đội không?"),
                            ("5 hỏi 3 và 4", "Hai giám khảo lệch điểm ở tiêu chí này. Bằng chứng là gì?"))):
    chu(40, 1318 + 25 * i, a, "b2")
    chu(170, 1318 + 25 * i, b)
for i, (k, t) in enumerate((("may", "Máy làm"), ("nguoi", "Người làm hoặc quyết"), ("chung", "Dùng chung cho mọi bước"), ("ngoai", "Bên ngoài: đầu vào, đầu ra, dịch vụ AI"))):
    f, s, _ = M[k]
    o.append(f'<rect x="820" y="{1277+28*i}" width="18" height="18" rx="4" fill="{f}" stroke="{s}" stroke-width="1.5"/>')
    chu(848, 1291 + 28 * i, t)
ten("M1210 1286H1260")
chu(1272, 1291, "Thứ tự chạy")
ten("M1210 1314H1260", net=True)
chu(1272, 1319, "Đọc hoặc ghi dữ liệu")
chu(1210, 1347, "Mới chạy thử trên hồ sơ giả lập")
chu(1210, 1375, "Video chỉ được giữ lại, máy chưa xem")

dau = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c in (("m", MUC), ("n", XAM)))
kieu = 'text{font-family:"Segoe UI",Arial,sans-serif;text-anchor:middle}.t{font-size:26px;font-weight:600}.b{font-size:17px;font-weight:600}.b2{font-size:15px;font-weight:600}.s{font-size:15px}.n{font-size:13px;font-weight:600}'
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + f'{RONG} {CAO}" width="{RONG}" height="{CAO}' + '" role="img"><title>Medaka: hệ thống 7 nhánh</title>'
       f'<defs>{dau}</defs><style>{kieu}</style><rect width="{RONG}" height="{CAO}" fill="#FFFFFF"/>' + "\n".join(o) + "</svg>")
ET.fromstring(svg)
Path(__file__).with_name("ban-ve.svg").write_text(svg, encoding="utf-8")
