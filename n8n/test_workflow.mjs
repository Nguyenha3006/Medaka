// Đi theo đúng các đường nối trong medaka.json, chạy thật mã JS và biểu thức của từng nút, gọi API thật. n8n và người bấm là giả lập, AI tắt.
// Dùng: node test_workflow.mjs, đặt MEDAKA_API và MEDAKA_MAN trỏ tới hai máy chủ thử dùng chung một sổ trống; máy chủ API để trống GEMINI_API_KEY.
// Đừng trỏ vào máy chủ đang dùng thật: bài thử có ghi vào sổ.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const day = import.meta.dirname, API = process.env.MEDAKA_API, MAN = process.env.MEDAKA_MAN;
const luong = JSON.parse(fs.readFileSync(path.join(day, 'medaka.json'), 'utf8'));
const nut = Object.fromEntries(luong.nodes.map(n => [n.name, n]));
assert.equal(new Set(luong.nodes.map(n => n.id)).size, luong.nodes.length);
const toi = new Set();
for (const [a, loai] of Object.entries(luong.connections)) {
  assert(nut[a], a);
  for (const c of loai.main.flat()) { assert(nut[c.node], c.node); toi.add(c.node); }
}
for (const n of luong.nodes) assert(n.type.endsWith('formTrigger') || toi.has(n.name), n.name + ' không nối vào đâu');
for (const m of JSON.stringify(luong).matchAll(/\$\('([^']+)'\)/g)) assert(nut[m[1]], m[1]);
for (const n of luong.nodes) assert(!/\/api\/(duyet|hoi-dong|quyet|danh-gia|nap|viec|phan-cong|giam-khao)|\/quyet-dinh/.test(JSON.stringify(n.parameters)), n.name + ': n8n không được tự ghi quyết định');

let hongAI = [];
const Ham = Object.getPrototypeOf(async function () {}).constructor;
const post = async (duong, d, cho = 200) => { const r = await fetch(MAN + duong, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(d) }); assert.equal(r.status, cho, duong + ' ' + await r.clone().text()); return r.json(); };
const get = async duong => (await fetch(MAN + duong)).json();

const THU_MUC = path.join(day, '../mau'), docTep = d => fs.readdirSync(d).filter(t => /\.(pdf|pptx|xlsx)$/.test(t)).map(t => ({ fileName: t, nd: fs.readFileSync(path.join(d, t)) }));
const dinh = tep => Object.fromEntries(tep.map((t, i) => ['Files_' + i, t]));

/** Đi từ một biểu mẫu nộp tới hết luồng, chạy nút theo đúng thứ tự n8n: nhánh nối trước chạy trước, nút Gop chờ đủ hai cửa vào.
 *  nguoi(tên nút chờ, lần thứ mấy, mô tả) làm việc của người; trả false thì bỏ luồng ở đó, trả {json, binary} thì đó là biểu mẫu người gửi. */
async function chay(ma, vao, nguoi, cua0 = 'Nhan ho so') {
  const ra = {}, dem = {}, di = [], gop = {}, hang = [[cua0, vao, 0]];
  const $ = n => ({ first: () => ra[n] });
  const tinh = (chu, json) => {
    if (!chu.startsWith('=')) return chu;
    const f = e => new Function('$json', '$', 'return (' + e + ')')(json, $), m = chu.slice(1).match(/^\{\{((?:(?!\}\}).)*)\}\}$/s);
    return m ? f(m[1]) : chu.slice(1).replace(/\{\{(.*?)\}\}/gs, (_, e) => f(e));
  };
  let x;
  for (let buoc = 0; hang.length; buoc++) {
    assert(buoc < 150, 'luồng quay vòng: ' + di.slice(-6));
    let ten; const [t, v, vaoCua] = hang.shift(); ten = t; x = v;
    const n = nut[ten], p = n.parameters, loai = n.type.split('.').pop();
    if (loai === 'merge') { (gop[ten] ??= {})[vaoCua] = x; if (Object.keys(gop[ten]).length < 2) continue; x = gop[ten][p.useDataOfInput - 1]; delete gop[ten]; }
    di.push(ten);
    let cua = 0;
    if (loai === 'code') {
      const nhi = x.binary;
      x = (await new Ham('$input', '$', p.jsCode).call({ helpers: { getBinaryDataBuffer: async (_, k) => nhi[k].nd } }, { first: () => x }, $))[0];
    } else if (loai === 'httpRequest') {
      const r = await fetch(tinh(p.url, x.json).replace('http://127.0.0.1:8016', API).replace('http://127.0.0.1:8020', MAN), p.method === 'POST' ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: tinh(p.jsonBody, x.json) } : {});
      if (n.onError === 'continueRegularOutput') { assert(ten.startsWith('AI ') || ten === '3 hoi lai 1'); if (r.status !== 200) hongAI.push(ten); } else assert.equal(r.status, 200, ten + ' ' + await r.clone().text());
      x = { json: p.options.response ? { data: await r.text() } : await r.json() };
    } else if (loai === 'wait') {
      dem[ten] = (dem[ten] ?? 0) + 1;
      const moTa = tinh(p.formDescription, x.json);
      assert(moTa.includes(`8020${/Cho (Xem loi|Bo sung)/.test(ten) ? '/' : '/quy-trinh'}#${ma}"`) && !moTa.includes('undefined'), moTa);
      const gui = await nguoi(ten, dem[ten], moTa);
      if (gui === false) return { di, ra, cuoi: x.json };
      x = gui?.json ? gui : { json: { 'Tình trạng': 'Đã làm xong trên màn hình Medaka' } };
    } else if (loai === 'switch') {
      cua = tinh(p.output, x.json); assert(Number.isInteger(cua) && cua >= 0 && cua < p.numberOutputs);
    }
    ra[ten] = x;
    // n8n chạy hết nhánh thứ nhất rồi mới sang nhánh thứ hai, nên các nút kế tiếp được xếp lên đầu hàng.
    hang.unshift(...(luong.connections[ten]?.main[cua] ?? []).map(c => [c.node, x, c.index]));
  }
  assert.equal(Object.keys(gop).length, 0, 'nút Gop còn chờ');
  return { di, ra, cuoi: x.json };
}
const nopTu = (ma, thuMuc) => ({ json: { 'Mã hồ sơ': ma }, binary: dinh(docTep(path.join(THU_MUC, thuMuc, ma))) });

const N = 'Người thử';
const xemHet = async (ma, huong, them = {}) => {
  let h = await get('/api/ho-so/' + ma);
  for (const c of h.canh_bao) h = await post('/api/danh-gia', { ho_so: ma, phien_ban: h.phien_ban, nguoi: N, canh_bao: c.id, ket_qua: 'hoi_doi' });
  return post('/api/quyet-dinh', { ho_so: ma, phien_ban: h.phien_ban, dau: h.dau, nguoi: N, huong, ly_do: 'chạy thử', ...them });
};
const hoiDong = async (ma, ket_qua, phan_hoi = '') => {
  const t = await get('/api/thong-bao/' + ma);
  return post('/api/hoi-dong', { ho_so: ma, phien_ban: 1, nguoi: 'Chủ tịch thử', ket_qua, ly_do: 'chạy thử', nguoi_phu_trach: N, phan_hoi, du_lieu_thu: true, can_cu_da_xem: t.can_cu, quyet_da_xem: t.hoi_dong?.id ?? null });
};
const duyetThu = async ma => {
  const t = await get('/api/thong-bao/' + ma), thu = { ho_so: ma, hoi_dong: t.hoi_dong.id, thu_may: t.thu.may, noi_dung: t.thu.may, nguoi: N };
  // Câu do hội đồng tự viết thì Medaka bắt người duyệt đọc lại. Bài thử làm như người: xem câu được nêu rồi xác nhận.
  const hoi = await fetch(MAN + '/api/duyet-thu', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(thu) }), dau = await hoi.json();
  if (hoi.status !== 200) assert(hoi.status === 409 && dau.can_doc?.length, JSON.stringify(dau));
  const s = hoi.status === 200 ? dau : await post('/api/duyet-thu', { ...thu, da_doc: dau.can_doc });
  return s.viec;
};
const xongViec = v => post('/api/viec', { viec: v.id, nguoi: N, xong: true });

const xem = (ma, huong, them) => () => xemHet(ma, huong, them);
const sau = (a, ...b) => b.every((t, i) => { a = a.slice(a.indexOf(t) + 1); return a.length || i === b.length - 1; });

// 0. Bộ luật chưa duyệt thì không hồ sơ nào vào được.
await assert.rejects(chay('B04', nopTu('B04', 'moi/ho-so'), () => false), /Bộ luật chưa được duyệt/);
await post('/api/duyet-luat', { bam: (await get('/api/luat')).bam, nguoi: 'Trưởng ban thử' });
await post('/api/giam-khao-thu', { nguoi: N });

// 1. B04 đi hết các bước. Lần đầu ở mỗi bước, người bấm "xong" khi chưa làm gì: luồng phải quay lại chờ.
const giao = async ma => { const p = await get('/api/phan-cong/' + ma); return post('/api/phan-cong', { ho_so: ma, phien_ban: p.phien_ban, bam: p.bam, nguoi: N, chon: Object.fromEntries(p.giam_khao.filter(g => !g.lien_quan.length).slice(0, 3).map(g => [g.khoa, null])) }); };
const viec = {
  'Cho Xem loi': xem('B04', 'dat', { ly_do_cho_qua: 'chạy thử' }),
  'Cho Duyet bo': async () => { const b = await get('/api/bo/B04'); await post('/api/duyet-bo', { ho_so: 'B04', phien_ban: 1, nguoi: N, bam: b.bam }); },
  'Cho Phan cong': () => giao('B04'),
  'Cho Giam khao': () => post('/api/nap-diem-thu', { ho_so: 'B04', nguoi: N }),
  'Cho Hoi dong': () => hoiDong('B04', 'duoc_chon'),
  'Cho Duyet thu': async () => xongViec((await duyetThu('B04')).find(v => v.ma_viec === 'gui_thu')),
};
const b4 = await chay('B04', nopTu('B04', 'moi/ho-so'), async (ten, lan, moTa) => {
  if (lan === 2) { assert(moTa.includes('Chưa xong.'), ten); await viec[ten](); }
  assert(lan < 3, ten + ' không chịu đi tiếp');
});
for (const n of [1, 2, 3, 4, 5, 6, 7]) assert(b4.di.some(t => t.startsWith('Nhanh ' + n)), 'thiếu nhánh ' + n);
assert(sau(b4.di, 'Nhanh 1 thu nhan', 'Nhanh 2 kiem tra', 'Gop', 'Lay phieu') && b4.di.indexOf('Gop') > b4.di.indexOf('3 hoi lai 1') && b4.di.filter(t => t === 'Gop').length === 1, 'Gop phải chờ cả nhánh 2 và lượt 3 hỏi 1');
assert(b4.ra['Soan phieu'].json.phieu.includes('AI chưa đọc'));
assert(b4.di.at(-1) === 'Ket thuc' && b4.cuoi.viec.includes('Chờ báo cáo đầu tiên'), JSON.stringify(b4.cuoi));
assert.deepEqual(hongAI, ['AI viet tom tat', 'AI viet thu'], 'AI tắt thì hai nút viết nháp hỏng mà luồng vẫn phải đi tiếp');

// 2. Báo cáo của dự án được chọn: vào cửa riêng, đi lại nhánh 1, 2, 3 và người xem lỗi, rồi mới sang nhánh 7 và báo cáo quản lý.
const baoCao = (ma, tep) => ({ json: { 'Mã hồ sơ của dự án': ma, 'Kỳ báo cáo': 'quý 2/2027', 'Người nộp': N, 'Xét tới ngày': '2027-09-15', 'Loại dữ liệu': 'Dữ liệu thử' }, binary: dinh(tep) });
const GIA = path.join(day, '../branches/7-tracking/sample-reports/B04');
hongAI = [];
const bc = await chay('B04-BC1', baoCao('B04', docTep(GIA)), async (ten, lan) => { assert.equal(ten, 'Cho Xem loi'); await xemHet('B04-BC1', 'bao_cao_sau_xet_chon'); }, 'Nhan bao cao');
assert(sau(bc.di, 'Nop bao cao', 'Nhanh 1 thu nhan', 'Nhanh 2 kiem tra', 'Nhanh 3 tim loi', 'Cho Xem loi', 'Nhanh 7 theo doi', 'Bao cao quan ly') && !bc.di.some(t => /^Nhanh [456]/.test(t)), bc.di.join(' > '));
assert(bc.ra['Nhanh 7 theo doi'].json.ket_qua.canh_bao.length >= 4 && bc.ra['Bao cao quan ly'].json.data.includes('B04') && bc.cuoi.viec.includes('B04'));
await assert.rejects(chay('B01', baoCao('B01', docTep(GIA)), () => false, 'Nhan bao cao'), /Nop bao cao/);

// 3. Đội phải bổ sung: thư ghi hạn, nộp lại chỉ một tệp thì tệp cũ được giữ, hồ sơ quay về nhánh 1 rồi tới người xem lỗi lần nữa.
const yeuCau = async () => { let h = await get('/api/ho-so/B02'); for (const c of h.canh_bao) h = await post('/api/danh-gia', { ho_so: 'B02', phien_ban: h.phien_ban, nguoi: N, canh_bao: c.id, ket_qua: 'hoi_doi' });
  assert(h.thu.includes('/20')); return post('/api/quyet-dinh', { ho_so: 'B02', phien_ban: h.phien_ban, dau: h.dau, nguoi: N, huong: 'yeu_cau_bo_sung', ly_do: 'chạy thử', thu_may: h.thu, thu_duyet: h.thu }); };
const b2 = await chay('B02', nopTu('B02', 'moi/ho-so'), async (ten, lan, moTa) => {
  if (ten === 'Cho Bo sung') {
    assert(moTa.includes('Đội nộp bổ sung trước hết ngày') && moTa.includes('lần 1/2'), moTa);
    if (lan === 1) return { json: { 'Cách nộp': 'Chỉ các tệp mới, giữ tệp cũ khác tên' } };   // bấm gửi mà quên tệp thì vẫn chờ
    return { json: { 'Cách nộp': 'Chỉ các tệp mới, giữ tệp cũ khác tên' }, binary: dinh(docTep(path.join(GIA, '../B02')).filter(t => t.fileName === 'bao-cao-quy-1.pdf')) };
  }
  if (lan === 2) return false;
  await yeuCau();
});
assert.deepEqual([b2.di.filter(t => t === 'Cho Bo sung').length, b2.di.filter(t => t === 'Nhanh 1 thu nhan').length, b2.ra['Soan phieu'].json.phien_ban], [2, 2, 2]);
assert.deepEqual((await get('/api/ho-so/B02')).tep.map(t => t.ten).sort(), ['bao-cao-quy-1.pdf', ...docTep(path.join(THU_MUC, 'moi/ho-so/B02')).map(t => t.fileName)].sort());

// 4. Quá hạn: bỏ qua chấm, người quyết xác nhận, gửi thư xong thì kết thúc.
const a10v = { 'Cho Xem loi': xem('A10', 'khong_dat_hoac_qua_han', { vi_sao: 'qua_han' }), 'Cho Khong dat': () => hoiDong('A10', 'qua_han', 'Hồ sơ nộp sau hạn.'),
  'Cho Duyet thu': async () => { for (const v of await duyetThu('A10')) await xongViec(v); } };
const a10 = await chay('A10', nopTu('A10', 'ho-so'), ten => a10v[ten]());
assert(!a10.di.some(t => /^Nhanh [457]|Duyet bo|Phan cong|Giam khao|Hoi dong/.test(t)) && a10.di.at(-1) === 'Ket thuc', a10.di.join(' > '));

// 5. Bản mới vào bằng cửa khác giữa chừng: luồng cũ dừng, không đi tiếp trên bản mới.
const a2 = await chay('A02', nopTu('A02', 'ho-so'), async () => {
  const tep = docTep(path.join(THU_MUC, 'ho-so/A02')).slice(0, 1).map(t => ({ ten: 'ban-moi-' + t.fileName, b64: t.nd.toString('base64') }));
  const r = await fetch(API + '/nop', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ma: 'A02', tep }) });
  assert.equal((await r.json()).phien_ban, 2);
});
assert(a2.di.at(-1) === 'Ket thuc' && a2.cuoi.viec.includes('phiên bản 2'), JSON.stringify(a2.cuoi));

// 6. Chữ ẩn và lời ra lệnh trong tệp chỉ là dữ liệu, có hiện trên phiếu nhưng không làm luồng đổi hướng.
const a4 = await chay('A04', nopTu('A04', 'ho-so'), (_, lan) => lan < 2 && undefined);
assert(a4.ra['Soan phieu'].json.canh_bao.some(p => p.loai === 'chu_an') && a4.di.at(-1) === 'Cho Xem loi');
console.log(`Luồng khớp API. B04 đi ${b4.di.length} nút qua đủ 7 nhánh; báo cáo B04 quay lại nhánh 1, 2, 3 rồi sang 7; B02 bổ sung một tệp, giữ tệp cũ; A10 dừng sớm; A02 dừng khi có bản mới; A04 chờ người.`);
