"""Sinh medaka.json để nhập vào n8n. Chạy: python build_workflow.py

n8n chỉ nối các bước và chờ người. Có hai cửa vào: hồ sơ dự thi và báo cáo của dự án đã được chọn, cả hai đi qua nhánh 1, 2, 3 rồi tới người xem lỗi.
Nhánh 2 và 3 đều chỉ cần kết quả nhánh 1. n8n gọi lần lượt từng nhánh trong một lượt chạy, nút Gop chờ đủ cả hai rồi mới đi tiếp.
 Mọi quyết định được ghi trên màn hình Medaka, n8n hỏi sổ xem bước đó xong chưa rồi mới đi tiếp.
Các nút AI viết nháp, AI đọc báo cáo và "3 hoi lai 1" hỏng thì luồng vẫn đi tiếp, vì phần của mã không cần chúng.
"""
import json
from pathlib import Path

API = "http://127.0.0.1:8016"  # nhánh 1, 2, 3 (branches/orchestrator/workflow_api.py)
MAN = "http://127.0.0.1:8020"  # màn hình và nhánh 4 tới 7 (server/app.py), cùng một sổ với API. Đường dẫn cho người bấm thì lấy dia_chi Medaka trả về, vì cổng ngoài máy có thể khác
GUI = {"buttonLabel": "Gửi"}

DOC_TEP = """const vao = $input.first();
const tep = [];
for (const [khoa, b] of Object.entries(vao.binary ?? {})) {
  const nd = await this.helpers.getBinaryDataBuffer(0, khoa);
  if (b.fileName && nd.length) tep.push({ ten: b.fileName, b64: nd.toString('base64') });
}
"""
GOI_TEP = DOC_TEP + """if (!tep.length) throw new Error('Chưa có tệp nào');
return [{ json: { ma: String(vao.json['Mã hồ sơ']).trim(), tep } }];"""
GOI_BAO_CAO = DOC_TEP + """if (!tep.length) throw new Error('Chưa có tệp nào');
const o = k => String(vao.json[k] ?? '').trim();
return [{ json: { du_an: o('Mã hồ sơ của dự án'), ky: o('Kỳ báo cáo'), nguoi: o('Người nộp'), ngay_xet: o('Xét tới ngày').slice(0, 10), du_lieu_thu: o('Loại dữ liệu') !== 'Báo cáo thật', tep } }];"""
# Không có tệp nào: người xem lỗi đã đổi hướng, hoặc chỉ bấm nhầm. Khi đó hỏi lại sổ.
GOI_BO_SUNG = DOC_TEP + """return [{ json: { co: tep.length > 0, ma: $('Soan phieu').first().json.ho_so, tep, giu_tep_cu: vao.json['Cách nộp'] !== 'Nộp lại cả bộ, bỏ hết tệp cũ' } }];"""

SOAN_PHIEU = """const h = $input.first().json;
const sach = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const phieu = '<p>Hồ sơ ' + sach(h.ho_so) + ', phiên bản ' + h.phien_ban + '.' + (h.ai_loi ? ' AI chưa đọc được, chỉ mới soát bằng luật.' : '') + '</p>' +
  (h.canh_bao.length ? '<p>' + h.canh_bao.length + ' cảnh báo cần xem:</p><ul>' + h.canh_bao.map(c => '<li><b>' + sach(c.ten) + '</b>: ' + sach(c.tom_tat) + '</li>').join('') + '</ul>' : '<p>Máy không thấy lỗi nào.</p>');
return [{ json: { ho_so: h.ho_so, phien_ban: h.phien_ban, dia_chi: h.dia_chi, du_an: h.du_an ? h.du_an.ma : h.ho_so, phieu, canh_bao: h.canh_bao } }];"""

LINK = """'<p><a href="' + $('Soan phieu').first().json.dia_chi + '%s#' + encodeURIComponent($('Soan phieu').first().json.ho_so) + '" target="_blank">Mở hồ sơ ' + $('Soan phieu').first().json.ho_so.replace(/[<>&"]/g, '') + ' trên Medaka</a></p>'"""
KET = """const h = $input.first().json, p = $('Soan phieu').first().json;
return [{ json: { ho_so: p.ho_so, dang_o: h.dang_o ?? 'theo_doi', ai: h.ai ?? '', viec: h.viec ?? (p.ho_so === p.du_an ? 'Chờ báo cáo đầu tiên của dự án, nộp ở /form/medaka-report' : 'Đã đưa vào phần theo dõi của ' + p.du_an) } }];"""
# Bước người làm: nút -> (bước trong sổ, vị trí, tiêu đề biểu mẫu, việc cần làm)
NGUOI = {
    "Xem loi": ("xem_loi", (2420, 0), "Medaka: xem cảnh báo", "Xem từng cảnh báo trên màn hình Medaka, rồi chọn hướng xử lý."),
    "Duyet bo": ("chuan_bi", (3740, 0), "Medaka: duyệt bộ tài liệu cho giám khảo", "Đọc bản giới thiệu 1 trang và bộ tài liệu chấm, rồi duyệt."),
    "Phan cong": ("phan_cong", (4400, 0), "Medaka: phân công giám khảo", "Xem chỗ máy nhắc có thể xung đột lợi ích, rồi chọn giám khảo trên màn hình Medaka."),
    "Giam khao": ("diem", (5060, 0), "Medaka: nạp điểm giám khảo", "Giám khảo điền bảng chấm. Nạp bảng đó lên màn hình Medaka."),
    "Hoi dong": ("hoi_dong", (5940, 0), "Medaka: quyết định của hội đồng", "Hội đồng ghi quyết định, tên và lý do trên màn hình Medaka."),
    "Khong dat": ("khong_dat", (5940, 440), "Medaka: xác nhận hồ sơ dừng ở đây", "Người quyết xác nhận hồ sơ không đạt hoặc quá hạn, ghi lý do và phản hồi gửi đội."),
    "Duyet thu": ("thu", (7040, 0), "Medaka: duyệt thư báo kết quả", "Sửa và duyệt thư, tự gửi bằng hộp thư của bạn, rồi đánh dấu đã gửi."),
}

KHOA = {"sendHeaders": True, "headerParameters": {"parameters": [{"name": "X-Medaka-May", "value": "__KHOA_MAY__"}]}}   # khóa thật được điền lúc nhập luồng vào n8n, không nằm trong tệp này


def nut(ten, loai, ban, x, y, tham_so, **them):
    if loai.endswith(".httpRequest"):
        tham_so = {**tham_so, **KHOA}
    return {"id": ten.lower().replace(" ", "-"), "name": ten, "type": loai, "typeVersion": ban, "position": [x, y], "parameters": tham_so, **them}


def http(ten, duong, x, y=0, cho=60000, **them):
    return nut(ten, "n8n-nodes-base.httpRequest", 4.2, x, y, {"method": "POST", "url": API + duong, "sendBody": True,
               "specifyBody": "json", "jsonBody": "={{ JSON.stringify($json) }}", "options": {"timeout": cho}}, **them)


def lay(ten, duong, x, y=0):
    return nut(ten, "n8n-nodes-base.httpRequest", 4.2, x, y, {"method": "GET", "url": "=" + MAN + duong, "options": {"timeout": 60000}})


def viet(ten, duong, x, y=0, cua="ho_so"):
    """Nhờ AI viết nháp hoặc đọc. Hỏng thì đi tiếp, vì phần của mã luôn có sẵn."""
    than = "={{ JSON.stringify({ ho_so: $('Soan phieu').first().json.%s, nguoi: 'n8n' }) }}" % cua
    return nut(ten, "n8n-nodes-base.httpRequest", 4.2, x, y, {"method": "POST", "url": MAN + duong, "sendBody": True, "specifyBody": "json", "jsonBody": than, "options": {"timeout": 240000}}, onError="continueRegularOutput")


def ma(ten, js, x, y=0):
    return nut(ten, "n8n-nodes-base.code", 2, x, y, {"jsCode": js})


CHUA = "Đã làm xong trên màn hình Medaka"


def bieu_mau(ten, x, y, tieu_de, mo_ta, o, ma_web):
    return nut(ten, "n8n-nodes-base.wait", 1.1, x, y, {"resume": "form", "formTitle": tieu_de, "formDescription": mo_ta, "formFields": {"values": o}, "options": GUI}, webhookId=ma_web)


def chon(ten, *cac):
    return {"fieldLabel": ten, "fieldType": "dropdown", "requiredField": True, "fieldOptions": {"values": [{"option": c} for c in cac]}}


def nguoi(ten, buoc, cho, tieu_de, viec):
    """Ba nút: biểu mẫu chờ có đường dẫn sang màn hình Medaka, hỏi sổ xem đã xong chưa, rồi rẽ."""
    (x, y), dau = cho, ten == "Xem loi"
    truoc, link = "($json.phieu ?? '') + " if dau else "", LINK % ("/" if dau else "/quy-trinh")
    con = "($json.di === 'cho' ? '<p><b>Chưa xong.</b> Đang chờ ' + $json.ai.replace(/[<>&]/g, '') + ': ' + $json.viec.replace(/[<>&]/g, '') + '</p>' : '') + "
    return [
        bieu_mau(f"Cho {ten}", x, y, tieu_de, f"={{{{ {con}'<p>{viec}</p>' + {link} + {truoc}'' }}}}", [chon("Tình trạng", CHUA)], "medaka-" + buoc.replace("_", "-")),
        lay(f"Hoi {ten}", "/api/qua-buoc/{{ encodeURIComponent($('Soan phieu').first().json.ho_so) }}/" + buoc + "?phien_ban={{ $('Soan phieu').first().json.phien_ban }}", x + 220, y),
        nut(f"Re {ten}", "n8n-nodes-base.switch", 3.2, x + 440, y, {"mode": "expression", "numberOutputs": len(DI), "output": "={{ $json.re }}"}),
    ]


DI = ("tiep", "cho", "dung_som", "dung", "bo_sung", "bao_cao")  # cùng thứ tự với branches/orchestrator/progress.py
HO_SO, DU_AN = ("{{ encodeURIComponent($('Soan phieu').first().json.%s) }}" % x for x in ("ho_so", "du_an"))
TEP = {"fieldType": "file", "multipleFiles": True, "acceptFileTypes": ".pdf,.pptx,.xlsx,.docx,.doc,.odt,.rtf,.ppt,.odp,.xls,.ods,.csv,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp,.eml,.zip"}  # cùng danh sách với kenh.NHAN
MO_TA_BO_SUNG = ("={{ ($json.han ? '<p>Đội nộp bổ sung trước hết ngày ' + $json.han.split('-').reverse().map(Number).join('/') + '.</p>' : '') + '<p>' + $json.viec.replace(/[<>&]/g, '') + '.</p>"
                 "<p>Đội gửi lại thì chọn tệp ở đây, hồ sơ quay về nhánh 1. Muốn đổi hướng thì sửa quyết định trên màn hình, rồi gửi biểu mẫu này mà không chọn tệp.</p>' + " + LINK % (MAN + "/") + " }}")
NUT = [
    nut("Nhan ho so", "n8n-nodes-base.formTrigger", 2.2, 0, 0, {
        "formTitle": "Medaka: nhận hồ sơ", "formDescription": "Dành cho ban tổ chức. Bộ luật phải được duyệt trước ở màn hình Mở vòng. Nộp xong thì trang xem cảnh báo tự mở, thường mất dưới một phút.",
        "formFields": {"values": [{"fieldLabel": "Mã hồ sơ", "requiredField": True}, {"fieldLabel": "Tệp của đội", "requiredField": True, **TEP}]}, "options": GUI}, webhookId="medaka-intake"),
    ma("Goi tep", GOI_TEP, 220), http("Nop vao so", "/nop", 440),
    nut("Nhan bao cao", "n8n-nodes-base.formTrigger", 2.2, 0, 440, {
        "formTitle": "Medaka: nhận báo cáo dự án", "formDescription": "Chỉ dành cho dự án đã được chọn. Cần một bảng theo dõi .xlsx, báo cáo và chứng từ .pdf. Bảng trống tải ở phần Theo dõi dự án trên màn hình Quy trình.",
        "formFields": {"values": [{"fieldLabel": "Mã hồ sơ của dự án", "requiredField": True}, {"fieldLabel": "Kỳ báo cáo", "placeholder": "quý 1/2027", "requiredField": True}, {"fieldLabel": "Người nộp", "requiredField": True},
                                  {"fieldLabel": "Xét tới ngày", "fieldType": "date", "requiredField": True}, chon("Loại dữ liệu", "Dữ liệu thử", "Báo cáo thật"), {"fieldLabel": "Các tệp", "requiredField": True, **TEP}]}, "options": GUI}, webhookId="medaka-report"),
    ma("Goi bao cao", GOI_BAO_CAO, 220, 440), http("Nop bao cao", "/nop-bao-cao", 440, 440),
    http("Nhanh 1 thu nhan", "/nhanh/1", 880, cho=240000), http("Nhanh 2 kiem tra", "/nhanh/2", 1100, -110), http("Nhanh 3 tim loi", "/nhanh/3", 1100, 110),
    http("3 hoi lai 1", "/hoi-lai", 1320, 110, 240000, onError="continueRegularOutput"),
    nut("Gop", "n8n-nodes-base.merge", 3, 1540, 0, {"mode": "chooseBranch", "chooseBranchMode": "waitForAll", "output": "specifiedInput", "useDataOfInput": "1"}),
    lay("Lay phieu", "/api/ho-so/{{ encodeURIComponent($json.ho_so) }}", 1760), ma("Soan phieu", SOAN_PHIEU, 1980),
    *(n for ten, b in NGUOI.items() for n in nguoi(ten, *b)),
    # Vòng bổ sung: đội nộp lại thì quay về nhánh 1, không có tệp thì hỏi lại sổ.
    bieu_mau("Cho Bo sung", 2860, 660, "Medaka: chờ đội bổ sung", MO_TA_BO_SUNG, [{"fieldLabel": "Tệp đội nộp lại", "requiredField": False, **TEP}, chon("Cách nộp", "Chỉ các tệp mới, giữ tệp cũ khác tên", "Nộp lại cả bộ, bỏ hết tệp cũ")], "medaka-bo-sung"),
    ma("Goi bo sung", GOI_BO_SUNG, 2640, 660), nut("Co tep moi", "n8n-nodes-base.switch", 3.2, 2420, 660, {"mode": "expression", "numberOutputs": 2, "output": "={{ $json.co ? 0 : 1 }}"}),
    http("Nop bo sung", "/nop", 880, 660),
    lay("Nhanh 4 chuan bi", "/api/bo/" + HO_SO, 3300), viet("AI viet tom tat", "/api/ai/tom-tat", 3520),
    lay("Nhanh 5 gop diem", "/api/diem/" + HO_SO, 5720),
    lay("Nhanh 6 thong bao", "/api/thong-bao/" + HO_SO, 6600), viet("AI viet thu", "/api/ai/thu", 6820),
    lay("Nhanh 7 mo theo doi", "/api/theo-doi/" + DU_AN, 7700),
    lay("Nhanh 7 theo doi", "/api/theo-doi/" + DU_AN, 3300, 880), viet("AI doc bao cao", "/api/ai/bao-cao", 3520, 880, "du_an"),
    nut("Bao cao quan ly", "n8n-nodes-base.httpRequest", 4.2, 3740, 880, {"method": "GET", "url": MAN + "/bao-cao", "options": {"timeout": 60000, "response": {"response": {"responseFormat": "text"}}}}),
    ma("Ket thuc", KET, 7920, 880),
]


def noi(*ten):
    """Mỗi phần tử là một cửa ra: tên nút, hoặc danh sách nút cùng nhận."""
    return {"main": [[{"node": t, "type": "main", "index": 0} for t in ([c] if isinstance(c, str) else c)] for c in ten]}


def chuoi(*ten):
    return {a: noi(b) for a, b in zip(ten, ten[1:])}


NOI = chuoi("Nhan ho so", "Goi tep", "Nop vao so", "Nhanh 1 thu nhan") | chuoi("Nhan bao cao", "Goi bao cao", "Nop bao cao", "Nhanh 1 thu nhan")
NOI |= {"Nhanh 1 thu nhan": noi(["Nhanh 2 kiem tra", "Nhanh 3 tim loi"])} | chuoi("Nhanh 2 kiem tra", "Gop", "Lay phieu", "Soan phieu", "Cho Xem loi") | chuoi("Nhanh 3 tim loi", "3 hoi lai 1")
NOI["3 hoi lai 1"] = {"main": [[{"node": "Gop", "type": "main", "index": 1}]]}
for ten in NGUOI:
    NOI |= chuoi(f"Cho {ten}", f"Hoi {ten}", f"Re {ten}")
TIEP = {"Xem loi": "Nhanh 4 chuan bi", "Duyet bo": "Cho Phan cong", "Phan cong": "Cho Giam khao", "Giam khao": "Nhanh 5 gop diem", "Hoi dong": "Nhanh 6 thong bao", "Khong dat": "Nhanh 6 thong bao", "Duyet thu": "Nhanh 7 mo theo doi"}
for ten, sau in TIEP.items():
    # Rẽ theo thứ tự của DI. Hai hướng cuối chỉ có ở bước xem lỗi; ở bước khác mà gặp thì hỏi lại người.
    NOI[f"Re {ten}"] = noi(sau, f"Cho {ten}", "Cho Khong dat", "Ket thuc", *(("Cho Bo sung", "Nhanh 7 theo doi") if ten == "Xem loi" else (f"Cho {ten}",) * 2))
NOI |= chuoi("Cho Bo sung", "Goi bo sung", "Co tep moi") | {"Co tep moi": noi("Nop bo sung", "Hoi Xem loi")} | chuoi("Nop bo sung", "Nhanh 1 thu nhan")
NOI |= chuoi("Nhanh 4 chuan bi", "AI viet tom tat", "Cho Duyet bo") | chuoi("Nhanh 5 gop diem", "Cho Hoi dong") | chuoi("Nhanh 6 thong bao", "AI viet thu", "Cho Duyet thu")
NOI |= chuoi("Nhanh 7 mo theo doi", "Ket thuc") | chuoi("Nhanh 7 theo doi", "AI doc bao cao", "Bao cao quan ly", "Ket thuc")

if __name__ == "__main__":
    Path(__file__).with_name("medaka.json").write_bytes(json.dumps(
        {"id": "medakaLuongChinh", "name": "Medaka", "nodes": NUT, "connections": NOI, "settings": {"executionOrder": "v1"}, "active": False}, ensure_ascii=False, indent=2).encode())
