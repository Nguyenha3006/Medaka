// Đi trọn luồng trong n8n thật, qua đúng các biểu mẫu n8n đưa ra. Người bấm do bài thử đóng thay trên màn hình Medaka.
// Mở trước bằng: python run_with_n8n.py <sổ thử>. Rồi chạy: node test_live.mjs [mã hồ sơ giả lập B02, B03 hoặc B04, mặc định B04].
// Mở ở cổng khác thì đặt MEDAKA_MAN và MEDAKA_N8N, ví dụ MEDAKA_MAN=http://127.0.0.1:8030.
// Đi ba lượt: hồ sơ qua vòng bổ sung, qua hết các bước tới lúc được chọn, rồi báo cáo của chính dự án đó. Bài thử có ghi vào sổ đang mở, đừng dùng với sổ thật.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const N8N = process.env.MEDAKA_N8N ?? 'http://127.0.0.1:5678', MAN = process.env.MEDAKA_MAN ?? 'http://127.0.0.1:8020', MA = process.argv[2] ?? 'B04', N = 'Người thử';
const day = path.join(import.meta.dirname, '../mau/moi/ho-so', MA), GIA = path.join(import.meta.dirname, '../branches/7-tracking/sample-reports', MA), bat = Date.now(), giay = () => ((Date.now() - bat) / 1000).toFixed(0) + 's';
// Medaka đòi đăng nhập: đặt MEDAKA_TK và MEDAKA_MK là tài khoản chủ vòng của sổ thử. Không ghi hai thứ này vào tệp nào.
let banh = '';
if (process.env.MEDAKA_TK) {
  const r = await fetch(MAN + '/api/tai-khoan/vao', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ dang_nhap: process.env.MEDAKA_TK, mat_khau: process.env.MEDAKA_MK }) });
  assert.equal(r.status, 200, 'đăng nhập Medaka ' + await r.clone().text());
  banh = r.headers.getSetCookie().map(c => c.split(';')[0]).join('; ');
}
const get = async d => (await fetch(MAN + d, { headers: { cookie: banh } })).json();
const post = async (d, x) => { const r = await fetch(MAN + d, { method: 'POST', headers: { 'content-type': 'application/json', cookie: banh }, body: JSON.stringify(x) }); assert.equal(r.status, 200, d + ' ' + await r.clone().text()); return r.json(); };

/** Gửi một biểu mẫu, chờ tới biểu mẫu kế tiếp. Trả đường dẫn, hoặc null khi luồng đã xong. */
async function gui(url, o) {
  const d = new FormData();
  for (const [k, v] of o) v instanceof File ? d.append(k, v, v.name) : d.append(k, v);
  const r = await fetch(url, { method: 'POST', body: d }), chu = await r.text();
  assert.equal(r.status, 200, chu.slice(0, 300));
  let cho; try { cho = JSON.parse(chu).formWaitingUrl; } catch {}
  cho ??= url;
  const u = new URL(cho), hoi = new URL(cho); hoi.pathname += '/n8n-execution-status';
  for (let i = 0; i < 480; i++) {
    await new Promise(x => setTimeout(x, 500));
    const tt = (await (await fetch(hoi)).text()).trim();
    if (tt === 'form-waiting') return u.href;
    if (tt === 'success') return null;
    assert(!['error', 'canceled', 'crashed'].includes(tt), 'n8n báo ' + tt);
  }
  throw new Error('n8n chờ quá lâu');
}
const doc = async url => { const t = await (await fetch(url)).text(); return { ten: t.match(/<h1[^>]*>\s*([^<]*?)\s*<\/h1>/)?.[1].replaceAll('&#x27;', "'"), t }; };
const tep = (o, d, loc = () => true) => fs.readdirSync(d).filter(t => /\.(pdf|pptx|xlsx)$/.test(t) && loc(t)).map(t => [o, new File([fs.readFileSync(path.join(d, t))], t)]);
const xemHet = async (ma, huong, them = {}) => { let h = await get('/api/ho-so/' + ma); for (const c of h.canh_bao) h = await post('/api/danh-gia', { ho_so: ma, phien_ban: h.phien_ban, nguoi: N, canh_bao: c.id, ket_qua: 'hoi_doi' });
  const doc_lai = h.canh_bao.flatMap(c => c.doc_lai);
  await post('/api/quyet-dinh', { ho_so: ma, phien_ban: h.phien_ban, dau: h.dau, nguoi: N, huong, ly_do: 'chạy thử', ...(huong === 'yeu_cau_bo_sung' ? { thu_may: h.thu, thu_duyet: h.thu } : {}), ...them });
  return `${h.canh_bao.length} cảnh báo, AI đọc lại ${doc_lai.length} số, rõ ${doc_lai.filter(d => d.noi_ve).length}`; };
const viec = {
  'xem cảnh báo': () => xemHet(MA, 'dat', { ly_do_cho_qua: 'chạy thử' }),
  'duyệt bộ tài liệu': async () => { const b = await get('/api/bo/' + MA); await post('/api/duyet-bo', { ho_so: MA, phien_ban: b.phien_ban, nguoi: N, bam: b.bam }); return b.tom_tat ? `AI tóm tắt ${b.tom_tat.so_cau} câu` : 'không có tóm tắt AI'; },
  'phân công giám khảo': async () => { const p = await get('/api/phan-cong/' + MA), c = p.giam_khao.filter(g => !g.lien_quan.length).slice(0, 3); await post('/api/phan-cong', { ho_so: MA, phien_ban: p.phien_ban, bam: p.bam, nguoi: N, chon: Object.fromEntries(c.map(g => [g.khoa, null])) });
    return `máy nhắc ${p.giam_khao.filter(g => g.lien_quan.length).length} người có thể liên quan`; },
  'nạp điểm giám khảo': () => post('/api/nap-diem-thu', { ho_so: MA, nguoi: N }),
  'quyết định của hội đồng': async () => { const t = await get('/api/thong-bao/' + MA); return post('/api/hoi-dong', { ho_so: MA, phien_ban: t.phien_ban, nguoi: 'Chủ tịch thử', ket_qua: 'duoc_chon', ly_do: 'chạy thử', nguoi_phu_trach: N, phan_hoi: '', du_lieu_thu: true, can_cu_da_xem: t.can_cu, quyet_da_xem: t.hoi_dong?.id ?? null }); },
  'duyệt thư': async () => { const t = await get('/api/thong-bao/' + MA), s = await post('/api/duyet-thu', { ho_so: MA, hoi_dong: t.hoi_dong.id, thu_may: t.thu.may, noi_dung: t.thu.may, nguoi: N });
    await post('/api/viec', { viec: s.viec.find(v => v.ma_viec === 'gui_thu').id, nguoi: N, xong: true }); return t.thu.ai ? 'thư AI viết lại' : 'thư theo mẫu'; },
};
const XONG = [['field-0', 'Đã làm xong trên màn hình Medaka']], di = [];
/** Một biểu mẫu chờ: bấm xong khi chưa làm gì thì n8n phải giữ lại, làm xong rồi mới cho qua. */
async function buoc(url, ten, lam, dau = false) {
  let f = await doc(url);
  assert(f.ten?.includes(ten), `đang ở "${f.ten}", đáng lẽ ở "${ten}"`);
  assert(f.t.includes(MAN + '/') && !f.t.includes('Chưa xong.') && !f.t.includes('undefined'));
  if (process.env.ANH) fs.appendFileSync(process.env.ANH, url + '\n');
  if (!dau) { url = await gui(url, XONG); f = await doc(url); assert(f.ten?.includes(ten) && f.t.includes('Chưa xong.'), `n8n không giữ lại ở "${ten}"`); }
  const kq = await lam();
  console.log(giay(), ten, typeof kq === 'string' ? '- ' + kq : ''); di.push(ten);
  return gui(url, XONG);
}

const l = await get('/api/luat');
if (l.trang_thai !== 'da_duyet') await post('/api/duyet-luat', { bam: l.bam, nguoi: 'Trưởng ban thử' });
await post('/api/giam-khao-thu', { nguoi: N });

// Lượt 1: nộp thiếu một tệp, người xem lỗi yêu cầu bổ sung, đội gửi tệp còn thiếu, luồng quay về nhánh 1.
let url = await gui(N8N + '/form/medaka-intake', [['field-0', MA], ...tep('field-1', day, t => t.endsWith('.pptx'))]);
url = await buoc(url, 'xem cảnh báo', () => xemHet(MA, 'yeu_cau_bo_sung'), true);
let f = await doc(url);
assert(f.ten.includes('chờ đội bổ sung') && f.t.includes('trước hết ngày'), f.ten);
url = await gui(url, [['field-1', 'Chỉ các tệp mới, giữ tệp cũ khác tên']]);
assert((await doc(url)).ten.includes('chờ đội bổ sung'), 'quên chọn tệp thì phải chờ tiếp');
url = await gui(url, [...tep('field-0', day, t => !t.endsWith('.pptx')), ['field-1', 'Chỉ các tệp mới, giữ tệp cũ khác tên']]);
const h = await get('/api/ho-so/' + MA);
assert.deepEqual([h.phien_ban, h.tep.length], [2, tep('x', day).length]);
console.log(giay(), 'bổ sung - phiên bản 2, đủ', h.tep.length, 'tệp');

// Lượt 2: đi hết các bước người làm.
for (const [ten, lam] of Object.entries(viec)) url = await buoc(url, ten, lam);
assert.equal(url, null, 'luồng chưa kết thúc');

// Lượt 3: báo cáo sau xét chọn vào cửa riêng, quay lại nhánh 1, 2, 3 và người xem lỗi rồi mới tính ở nhánh 7.
url = await gui(N8N + '/form/medaka-report', [['field-0', MA], ['field-1', 'quý 2/2027'], ['field-2', N], ['field-3', '2027-09-15'], ['field-4', 'Dữ liệu thử'], ...tep('field-5', GIA)]);
url = await buoc(url, 'xem cảnh báo', () => xemHet(MA + '-BC1', 'bao_cao_sau_xet_chon'), true);
assert.equal(url, null, 'luồng báo cáo chưa kết thúc');
const d = (await get('/api/theo-doi/' + MA));
assert.deepEqual([d.nap.bao_cao.ma, d.nap.ngay_xet, d.nap.du_lieu_thu], [MA + '-BC1', '2027-09-15', true]);
const x = (await get('/api/tong')).find(h => h.ho_so === MA);
console.log(`n8n thật đi hết ${di.length} bước người làm, ${giay()}. Nhánh 7: ${d.ket_qua.canh_bao.length} mục, AI ${d.ket_qua.ai?.loi ? 'chưa đọc được: ' + d.ket_qua.ai.loi : d.ket_qua.ai ? 'đã đọc báo cáo' : 'chưa đọc'}. Màn hình tổng: ${x.ai}: ${x.viec}`);
