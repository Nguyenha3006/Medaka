"""Tạo email giả lập trong mau/demo/hop-nhan/ để thử nhận hồ sơ qua email. Đội, tên người và số liệu đều bịa.

Chạy: python mau/build_email_samples.py. Chạy lại thì tệp đổi mã băm, phải ghi lại câu trả lời AI đã lưu.
python mau/build_email_samples.py --them: chỉ dựng lại hai email phụ (một tới sau hạn, một thiếu mã hồ sơ) và giờ tới của cả ba, không đụng HK018.
Lỗi cài sẵn: slide ghi 4 người còn thuyết minh nêu 5 tên; 1.240 và 860 học sinh cùng tháng 11/2026; 12 và 10 tuần chạy thử;
bảng kinh phí cộng ra 520.000 còn dòng tổng ghi 480.000; có một người thân làm ở đơn vị tổ chức.
"""
import io
import json
import sys
import tempfile
import zipfile
from email.message import EmailMessage
from html import escape
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import paths as duong_dan  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

MA, DOI = "HK018", "ReadAloud HK"
SLIDE = [
    (DOI, ["Reading-aloud practice for Primary 1 to 3 pupils", "Simulated application for testing Medaka. Not a real team."]),
    ("Basic information", ["Project: ReadAloud HK", "A tablet app that listens to a child read and marks the words to practise again", "Team of 4 members", "Track: Education"]),
    ("Industry pain points", ["One teacher hears each pupil read for about 2 minutes a week", "Parents who do not read Chinese or English well cannot help at home", "Schools have no record of which words a pupil keeps missing"]),
    ("Technical solution", ["The child reads a page aloud and speech recognition marks each word", "A planner agent picks tomorrow's page from the words that were missed", "Accuracy: 92% of words marked the same as a teacher", "Recordings stay on the tablet"]),
    ("Traction", ["1,240 pupils read with us every week (November 2026)", "12-week pilot in 6 partner schools", "31 classrooms"]),
    ("Expected outcomes and value", ["Each pupil reads aloud 10 minutes a day", "Public launch in June 2027", "HK$38 per pupil per month"]),
    ("Budget", ["Total budget: HK$480,000", "Details are in budget.csv"]),
    ("Demo video", ["https://example.com/readaloud-demo", "A copy is attached to this email"]),
]
# Mỗi dòng: "# " là tiêu đề, "- " là mục, "|" là hàng của bảng, "---" là sang trang.
THUYET_MINH = """# ReadAloud HK: project proposal
Simulated application for testing Medaka. Not a real team.
# Basic information
ReadAloud HK gives every Primary 1 to 3 pupil someone to read to. The app listens, marks the words that need practice and shows the teacher a weekly list.
Team members
- Lau Wing Sum, project lead
- Cheng Ho Yin, speech engineer
- Priya Raman, app developer
- Mak Tsz Kiu, primary teacher
- Daniel Okafor, designer
# Industry pain points
In a class of 30, a teacher can hear each pupil read for about 2 minutes a week. Pupils whose parents do not read Chinese or English at home have no one to practise with. The gap shows by Primary 3.
# Technical solution
Speech recognition runs on the tablet and marks each word as read, skipped or misread. In our own test on 400 recordings, accuracy was 92% compared with a teacher. A planner agent then chooses the next page from the missed words, and the teacher can replace it.
Recordings are deleted after 7 days. No recording leaves the tablet.
---
# Traction
As of November 2026, 860 pupils use ReadAloud HK every week. The pilot ran for 10 weeks in 6 partner schools and 31 classrooms.
# Expected outcomes and value
We aim for 5,000 weekly pupils by December 2027. The public launch is planned for June 2027 at HK$38 per pupil per month.
# Budget
|Item|Amount (HK$)
|Speech model and testing|210,000
|App development|180,000
|Tablets for pilot schools|90,000
|Teacher training|40,000
|Total|480,000
# Declaration of interest
Mak Tsz Kiu's sister works at Cyberport, one of the organisers of this challenge."""
KINH_PHI = "Item,Amount (HK$)\r\nSpeech model and testing,210000\r\nApp development,180000\r\nTablets for pilot schools,90000\r\nTeacher training,40000\r\nTotal,480000\r\n"
THU = f"""Dear organisers,

Please find our proposal for {DOI} attached: slides, written proposal, budget and demo video.

Lau Wing Sum
{DOI}
"""


def slide(cac=SLIDE):
    p = Presentation()
    p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    for dau, y in cac:
        s = p.slides.add_slide(p.slide_layouts[6])
        for chu, tren, cao, co, dam in ((dau, 0.6, 1, 34, True), ("\n".join(y), 1.9, 4.8, 22, False)):
            o = s.shapes.add_textbox(Inches(0.9), Inches(tren), Inches(11.5), Inches(cao)).text_frame
            o.word_wrap = True
            for i, dong in enumerate(chu.split("\n")):
                d = o.paragraphs[0] if not i else o.add_paragraph()
                d.space_after = Pt(10)
                r = d.add_run()
                r.text, r.font.size, r.font.bold, r.font.name = dong, Pt(co), dam, "Arial"
    ra = io.BytesIO()
    p.save(ra)
    return ra.getvalue()


def word():
    """Tệp .docx tối thiểu: chỉ cần document.xml và styles.xml."""
    chu = lambda t: f'<w:r><w:t xml:space="preserve">{escape(t)}</w:t></w:r>'  # noqa: E731
    than = ""
    for loai, cac in groupby(THUYET_MINH.split("\n"), key=lambda d: d[:1] == "|"):
        if loai:
            than += "<w:tbl><w:tblPr/>" + "".join("<w:tr>" + "".join(f"<w:tc><w:tcPr/><w:p>{chu(o)}</w:p></w:tc>" for o in d[1:].split("|")) + "</w:tr>" for d in cac) + "</w:tbl>"
            continue
        for d in cac:
            than += ('<w:p><w:r><w:br w:type="page"/></w:r></w:p>' if d == "---" else f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>{chu(d[2:])}</w:p>' if d.startswith("# ")
                     else f'<w:p><w:pPr><w:ind w:left="360"/></w:pPr>{chu("• " + d[2:])}</w:p>' if d.startswith("- ") else f"<w:p>{chu(d)}</w:p>")
    ns, dau = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    goi, quan_he = "http://schemas.openxmlformats.org/package/2006/", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
    word_ml = "application/vnd.openxmlformats-officedocument.wordprocessingml."
    ra = io.BytesIO()
    with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as z:
        for ten, nd in (("[Content_Types].xml", f'<Types xmlns="{goi}content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                         f'<Override PartName="/word/document.xml" ContentType="{word_ml}document.main+xml"/><Override PartName="/word/styles.xml" ContentType="{word_ml}styles+xml"/></Types>'),
                        ("_rels/.rels", f'<Relationships xmlns="{goi}relationships"><Relationship Id="rId1" Type="{quan_he}officeDocument" Target="word/document.xml"/></Relationships>'),
                        ("word/_rels/document.xml.rels", f'<Relationships xmlns="{goi}relationships"><Relationship Id="rId1" Type="{quan_he}styles" Target="styles.xml"/></Relationships>'),
                        ("word/styles.xml", f'<w:styles {ns}><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style></w:styles>'),
                        ("word/document.xml", f"<w:document {ns}><w:body>{than}</w:body></w:document>")):
            z.writestr(zipfile.ZipInfo(ten, (2026, 12, 21, 0, 0, 0)), dau + nd)
    return ra.getvalue()


def logo():
    a = Image.new("RGB", (120, 40), "#6850a8")
    ImageDraw.Draw(a).text((12, 14), DOI, fill="white")
    ra = io.BytesIO()
    a.save(ra, "PNG")
    return ra.getvalue()


def tao():
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Date"] = f"{DOI} <team@readaloud.example>", "applications@organiser.example", f"[{MA}] - AI Agent Challenge Proposal Submission", "Mon, 21 Dec 2026 16:42:00 +0800"
    m.set_content(THU)
    for ten, nd, loai in (("deck.pptx", slide(), ("application", "vnd.openxmlformats-officedocument.presentationml.presentation")), ("proposal.docx", word(), ("application", "vnd.openxmlformats-officedocument.wordprocessingml.document")),
                          ("budget.csv", KINH_PHI.encode(), ("text", "csv")), ("demo.mp4", b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 200, ("video", "mp4"))):
        m.add_attachment(nd, maintype=loai[0], subtype=loai[1], filename=ten)
    m.add_attachment(logo(), maintype="image", subtype="png", filename="logo.png", disposition="inline")
    return m.as_bytes()


# (tên tệp, tiêu đề thư, tên đội, giờ gửi, giờ máy chủ thư nhận, các trang). HK019 tới sau hạn 3/1/2027 hai giờ 14 phút; thư kia không ghi mã.
GIA_LAP = "Simulated application for testing Medaka. Not a real team."
THEM = [
    ("HK019-harbour-stories.eml", "[HK019] - AI Agent Challenge Proposal Submission", "Harbour Stories", "Mon, 04 Jan 2027 02:12:40 +0800", "2027-01-04T02:13:05+08:00",
     [("Harbour Stories", ["Oral-history lessons built from recordings of older residents", GIA_LAP]), ("Basic information", ["Team of 3 members", "Track: Cultural creativity"]), ("Industry pain points", ["Schools want local history but have few recordings they can use in class"]),
      ("Technical solution", ["One agent transcribes an interview, another drafts a lesson, a teacher approves it"]), ("Expected outcomes and value", ["20 lessons in the first year"]), ("Demo video", ["https://example.com/harbour-demo"])]),
    ("paper-boats.eml", "Our proposal for the challenge", "Paper Boats", "Tue, 22 Dec 2026 10:05:11 +0800", "2026-12-22T10:05:36+08:00",
     [("Paper Boats", ["A story-writing partner for Primary 4 to 6 pupils", GIA_LAP]), ("Basic information", ["Team of 2 members", "Track: Education"]), ("Technical solution", ["The agent asks questions instead of writing for the child"])])]


def them():
    hop = duong_dan.DEMO / "hop-nhan"
    kem = lambda ten, luc: (hop / f".{ten}.nop.json").write_text(json.dumps({"nguon": "hop_thu", "luc": luc, "gio_tu": "may_chu_thu"}), encoding="utf-8")  # noqa: E731
    for ten, tieu_de, doi, gui, den, cac in THEM:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"], m["Date"] = f"{doi} <team@{ten.split('.')[0].lower()}.example>", "applications@organiser.example", tieu_de, gui
        m.set_content(f"Dear organisers,\n\nPlease find the {doi} proposal attached.\n\n{doi}\n")
        m.add_attachment(slide(cac), maintype="application", subtype="vnd.openxmlformats-officedocument.presentationml.presentation", filename="proposal.pptx")
        (hop / ten).write_bytes(m.as_bytes())
        kem(ten, den)
    kem(f"{MA}-readaloud.eml", "2026-12-21T16:42:31+08:00")


if __name__ == "__main__":
    if "--them" in sys.argv:
        them()
        sys.exit()
    import intake_channels as kenh
    from types import SimpleNamespace
    (duong_dan.DEMO / "hop-nhan").mkdir(exist_ok=True)
    nd = tao()
    (duong_dan.DEMO / "hop-nhan" / f"{MA}-readaloud.eml").write_bytes(nd)
    for p in (duong_dan.DEMO / "doi").glob("*"):   # bản đổi của lần trước
        p.unlink()
    with tempfile.TemporaryDirectory() as t:
        so = SimpleNamespace(thu_muc=Path(t), _luu_tep=lambda *_: None)
        tep, ct = kenh.mo(so, [("a.eml", nd)])
        (duong_dan.DEMO / "doi").mkdir(exist_ok=True)
        for p in (Path(t) / "doi").glob("*.pdf"):   # chỉ giữ bản cần LibreOffice; CSV và ảnh đổi được ở mọi máy
            (duong_dan.DEMO / "doi" / p.name).write_bytes(p.read_bytes())
    print([x[0] for x in tep], ct["bo_qua"], ct["thu"], sep="\n")
