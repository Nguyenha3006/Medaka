// Chạy thật mã JS trong các nút Code và gọi API thật; n8n, AI và người duyệt được giả lập.
// Dùng: node thu_luong.mjs (cần API đang chạy ở cổng 8016, hoặc đặt MEDAKA_API)
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const day = import.meta.dirname, API = process.env.MEDAKA_API ?? 'http://127.0.0.1:8016';
const luong = JSON.parse(fs.readFileSync(path.join(day, 'medaka.json'), 'utf8'));
const nut = Object.fromEntries(luong.nodes.map(n => [n.name, n]));
for (const [a, loai] of Object.entries(luong.connections)) {
  assert(nut[a]);
  for (const c of Object.values(loai).flat(2)) assert(nut[c.node], c.node);
}
for (const m of JSON.stringify(luong).matchAll(/\$\('([^']+)'\)/g)) assert(nut[m[1]], m[1]);

const Ham = Object.getPrototypeOf(async function () {}).constructor;
async function chay(ma, ai, quyet) {
  const ra = {}, d = path.join(day, '../mau/ho-so', ma), tep = fs.readdirSync(d);
  ra['Nhan ho so'] = { json: { 'Application code': ma }, binary: Object.fromEntries(tep.map((t, i) => ['Files_' + i, { fileName: t }])) };
  const code = async (ten, vao) => (ra[ten] = (await new Ham('$input', '$', nut[ten].parameters.jsCode).call(
    { helpers: { getBinaryDataBuffer: async (_, k) => fs.readFileSync(path.join(d, ra['Nhan ho so'].binary[k].fileName)) } },
    { first: () => vao }, n => ({ first: () => ra[n] })))[0]);
  const goi = async (ten, vao) => {
    const r = await fetch(nut[ten].parameters.url.replace('http://127.0.0.1:8016', API), { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(vao.json) });
    assert.equal(r.status, 200, await r.clone().text());
    return (ra[ten] = { json: await r.json() });
  };
  const doc = await goi('Doc tep', await code('Goi tep', ra['Nhan ho so']));
  const phieu = await code('Soan phieu', await goi('Soat', await code('Ghep so', { json: ai ?? { so: null, loi: 'thử AI hỏng' } })));
  ra['Nguoi duyet'] = { json: { Decision: quyet, Notes: '' } };
  return { phieu: phieu.json, cuoi: (await code('Ban nhap', { json: { text: 'Draft' } })).json };
}
const loai = p => p.phieu.phat_hien.map(x => x.loai + ':' + x.chi_tieu);
const a2 = await chay('A02', null, 'Ask the team to clarify');
assert.deepEqual(loai(a2).sort(), ['dieu_kien:so_thanh_vien', 'mau_thuan:team_size', 'tong_sai:budget']);
assert(a2.phieu.phieu.includes('AI CHƯA đọc') && a2.cuoi.trang_thai.includes('không tự gửi'));
const a9 = await chay('A09', { so: [{ chi_tieu: 'team_size', gia_tri: 5, thoi_diem: null, loai: 'thực tế', tep: 'proposal.pdf', vi_tri: 'trang 2', trich: 'The five of us met at a university club.', cach_doc: 'AI' }],
  truong: [{ truong: 'classrooms', gia_tri: 12, tep: 'proposal.pdf', trang: 1, trich_nguyen_van: 'câu không khớp', trang_thai: 'can_nguoi_xem' }] }, 'Send to judges');
assert(loai(a9).includes('mau_thuan:team_size') && a9.phieu.phieu.includes('Đã có AI đọc') && a9.phieu.phieu.includes('câu không khớp'));
const a4 = await chay('A04', null, 'Ask the team to clarify');
assert(loai(a4).includes('chu_an:hidden_text'));
console.log('Luồng khớp API: 3 hồ sơ chạy tới bước cuối');
