"use strict";
const $ = id => document.getElementById(id);
/* Mọi chữ từ hồ sơ đều đi qua textContent, không bao giờ thành HTML. */
function E(the, tt = {}, ...con) {
  const e = document.createElement(the);
  for (const [k, v] of Object.entries(tt)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "lop") e.className = v; else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...con.filter(x => x != null && x !== false));
  return e;
}
const nhan = (lop, chu) => E("span", {lop: "nhan " + lop}, chu);
const luc = s => new Date(s).toLocaleString("vi-VN", {hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric"});

async function goi(duong, than) {
  let r;
  try { r = await fetch(duong, than && {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(than)}); }
  catch { throw new Error("Không kết nối được máy chủ trên máy này. Chạy lại may_chu.py rồi thử lại."); }
  const d = await r.json().catch(() => null);
  if (!r.ok) throw Object.assign(new Error(typeof d?.detail === "string" ? d.detail : "Yêu cầu chưa hợp lệ. Kiểm tra lại các ô đã điền."), {daDoi: Boolean(d?.da_doi), canDoc: d?.can_doc, viSao: d?.vi_sao || {}});
  return d;
}
const TT = {may_chua_xong: "Máy chưa kiểm xong", chua_xem: "Chưa xem", cho_quyet: "Chờ quyết định", can_quyet_lai: "Có thay đổi, cần quyết lại", dat: "Đạt",
  yeu_cau_bo_sung: "Chờ đội bổ sung", qua_han: "Quá hạn", khong_dat: "Không đạt", khong_dat_hoac_qua_han: "Không đạt hoặc quá hạn", bao_cao_sau_xet_chon: "Báo cáo sau xét chọn"};
const trangThai = (tt, xem, tong) => nhan(tt, tt === "dang_xem" ? `Đang xem ${xem}/${tong}` : TT[tt] || tt);

/* --- Dùng chung cho Mở vòng và Quy trình --- */
const phan = (ten, tt, ...con) => E("section", {lop: "to phan"}, E("header", {}, E("h2", {}, ten), tt), ...con);
const ngay = s => s.split("-").reverse().map(Number).join("/");
const tenNguoi = () => { const t = $("nguoi").value.trim(); if (!t) { $("nguoi").focus(); throw new Error("Điền tên bạn ở góc trên bên phải trước khi ghi sổ."); } return t; };
/* Đã điền tên ở giao diện mới thì không bắt điền lại. */
const tenDaCo = () => { try { return sessionStorage.getItem("nguoi") || localStorage.getItem("medaka_ten_nguoi") || ""; } catch { return ""; } };
function nhoTen() { $("nguoi").value = tenDaCo(); $("nguoi").addEventListener("input", e => sessionStorage.setItem("nguoi", e.target.value)); }
/* Trang vừa vẽ lại thì nút khác có thể nằm đúng dưới con trỏ. Lần bấm thứ hai của một cú bấm đôi không được rơi vào đó. */
let CHAN_TOI = 0;
document.addEventListener("click", e => { if (performance.now() < CHAN_TOI) { e.preventDefault(); e.stopPropagation(); } }, true);
/* Có người vừa ghi khác đi sau khi trang này được mở: phần đó phải được đọc trước. Nút ghi khóa tới khi người bấm nói là đã đọc, nên nhấn Enter hay bấm hai lần không ghi đè được. */
const CHO_DOC = new Map();
const hopDoc = (chu, mo, tt = {}) => { const o = E("div", {lop: "canh", role: "alert", style: "margin:0", ...tt}, E("p", {style: "margin:0 0 8px"}, "Chưa ghi. " + chu), E("button", {type: "button", onclick: e => { if (e.detail > 1) return; o.remove(); mo(); }}, "Đã đọc, cho ghi lại")); return o; };
/* Câu nào không phải của thư mẫu thì người duyệt đọc lại một lần rồi xác nhận, hoặc sửa thư. Câu máy ngờ đứng trước, kèm lý do. */
const hopNghi = (cau, tiep, viSao = {}) => { const ngo = cau.filter(x => viSao[x]), con = cau.filter(x => !viSao[x]), ds = xs => E("ul", {}, ...xs.map(x => E("li", {}, `“${x}”`, viSao[x] && E("p", {lop: "ghi-chu", style: "margin:0"}, viSao[x]))));
  return E("div", {lop: "canh", role: "alert", style: "margin:0 0 12px;color:var(--chu)"}, E("p", {style: "margin:0"}, E("b", {}, "Chưa ghi. "), "Thư không được lộ điểm, thứ hạng, ý giám khảo, lý do nội bộ hay chuyện đội khác. Đọc lại rồi xác nhận, hoặc sửa thư."),
    ngo.length > 0 && E("p", {style: "margin:8px 0 0"}, "Máy thấy đáng ngờ:"), ngo.length > 0 && ds(ngo), con.length > 0 && E("p", {style: "margin:8px 0 0"}, ngo.length ? "Các câu khác không có trong thư mẫu, máy không tự kiểm hết được:" : "Các câu này không có trong thư mẫu, máy không tự kiểm hết được:"), con.length > 0 && ds(con),
    E("button", {type: "button", onclick: e => { if (e.detail > 1) return; tiep(); }}, "Đã đọc, không câu nào lộ gì")); };
/* Nút ghi sổ: khóa trong lúc gửi, lỗi hiện ngay cạnh nút, xong thì vẽ lại cả trang. Lần bấm thứ hai của một cú bấm đôi không tính.
   noi: mã hồ sơ mà nút này thuộc về. dangO: mã hồ sơ trang đang mở, có thể đã khác khi máy chủ trả lời. */
const khoaDoc = (noi, khoa) => noi + "|" + khoa;
const taoNutGhi = (veLai, noi = "", dangO = () => noi) => (chu, viec, lop = "chinh", khoa = chu) => {
  const k = khoaDoc(noi, khoa), cho = CHO_DOC.get(k), loi = E("p", {lop: "loi", role: "alert", style: "margin:0"});
  const chay = async daDoc => {
    loi.textContent = ""; nut.disabled = true;
    try { await viec(daDoc); await veLai(); CHAN_TOI = performance.now() + 700; }
    catch (e) {
      if (e.canDoc) { loi.replaceChildren(hopNghi(e.canDoc, () => chay([...daDoc, ...e.canDoc]), e.viSao)); nut.disabled = false; CHAN_TOI = performance.now() + 700; return; }
      if (!e.daDoi) { loi.textContent = e.message; nut.disabled = false; return; }
      CHO_DOC.set(k, e.message);
      try { await veLai(); } catch { loi.textContent = e.message; }
      CHAN_TOI = performance.now() + 700;
      // Người dùng đã sang hồ sơ khác: nói rõ là hồ sơ nào chưa ghi. Khóa vẫn giữ, mở lại hồ sơ đó thì thấy.
      if (dangO() !== noi) { $("chinh").prepend(E("p", {lop: "canh", role: "alert"}, `Chưa ghi ở ${noi}. ${e.message}`)); return; }
      // Bước này không còn trên trang nữa thì vẫn phải nói là chưa ghi.
      if (![...document.querySelectorAll("[data-cho]")].some(o => o.dataset.cho === k)) { CHO_DOC.delete(k); $("chinh").prepend(E("p", {lop: "canh", role: "alert"}, "Chưa ghi. " + e.message)); }
    }
  };
  const nut = E("button", {type: "button", lop, disabled: Boolean(cho), onclick: e => { if (e.detail <= 1) chay([]); }}, chu);
  return E("div", {lop: "hang"}, cho && hopDoc(cho, () => { CHO_DOC.delete(k); nut.disabled = false; }, {"data-cho": k}), nut, loi);
};
async function docB64(tep) {
  const u = new Uint8Array(await tep.arrayBuffer()); let s = "";
  for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192));
  return btoa(s);
}
