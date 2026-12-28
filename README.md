# Medaka

Medaka giúp ban tổ chức cuộc thi hoặc quỹ tài trợ soát hồ sơ dự thi: tìm chỗ thiếu, chỗ các tệp ghi khác nhau, chuẩn bị tài liệu cho giám khảo, gộp điểm, soạn thư nháp và theo dõi dự án sau khi được chọn. Mỗi cảnh báo đều chỉ ra tệp và trang gốc.

Medaka không tự loại hồ sơ, không tự chấm điểm, không gửi thư và không chuyển tiền. Người quyết mọi việc đó.

![Màn hình Xem lỗi của hồ sơ B04: slide ghi 12 tuần, thuyết minh ghi 10 tuần, hai trang gốc mở cạnh danh sách cảnh báo](anh/man-hinh/9-giao-dien-moi.png)

**Đây là bản thử.** Chưa có tài khoản và mật khẩu: ai mở được máy này đều vào được Medaka. Chưa nên dùng với đội thi thật. Phần nào đã chạy, phần nào chưa: [trang-thai.md](trang-thai.md).

## Dữ liệu đi đâu

- Hồ sơ, điểm và quyết định nằm trên máy bạn. Tắt Medaka thì dữ liệu vẫn còn.
- Medaka chỉ mở ở `127.0.0.1`, máy khác trong mạng không vào được.
- **Có khóa AI thì nội dung hồ sơ bạn nộp được gửi tới hãng của khóa đó để AI đọc,** cả câu bạn hỏi ở Phòng hồ sơ. Email và số điện thoại được che trước, trừ trang chỉ có ảnh.
- Với khóa Gemini miễn phí, Google có thể dùng nội dung đó để cải thiện sản phẩm. Hồ sơ thật chỉ nên dùng khóa trả phí.
- Không điền khóa thì Medaka không gửi hồ sơ cho AI. Riêng trang biểu mẫu của n8n có tải phông chữ và biểu tượng từ mạng.

## Chọn cách chạy

| | Docker | `chay.bat` trên Windows |
|---|---|---|
| Cần cài trước | [Docker Desktop](https://www.docker.com/products/docker-desktop/) | [Python](https://www.python.org/downloads/) 3.12. Bản 3.10 vẫn chạy, nhưng thư viện mở ảnh của nó còn lỗ hổng đã công bố |
| Chỗ trống trên đĩa | Khoảng 3,5 GB | Khoảng 300 MB |
| Xem 5 hồ sơ mẫu, đi hết các bước | Có | Có |
| Tự nhận hồ sơ từ trang nộp, hộp thư, thư mục | Có | Có |
| Hiện ảnh trang slide của hồ sơ mới, đọc tệp Office cũ (`.doc`, `.ppt`, `.xls`) | Có | Cần cài thêm [LibreOffice](https://www.libreoffice.org/download/) |
| Luồng n8n nhắc việc từng bước | Có | [Cài thêm n8n](#dùng-n8n-khi-không-có-docker) |

Muốn xem thử cho nhanh thì dùng `chay.bat`. Muốn đủ mọi phần thì dùng Docker.

## Cài và chạy

Mọi lệnh trong trang này gõ trong PowerShell, ở thư mục `medaka`. Tải mã nguồn về trước:

```powershell
git clone -b ban-sach https://github.com/Nguyenha3006/Medaka medaka
cd medaka
```

### Cách 1: Docker

Mở Docker Desktop, chờ báo đang chạy, rồi gõ trong thư mục `medaka`:

```powershell
docker compose up --build -d
```

Lần đầu phải tải nhiều, mạng chậm có thể mất 15 phút trở lên. Đứt giữa chừng thì chạy lại lệnh trên, máy giữ phần đã xong. Khi xong thì mở:

| Địa chỉ | Để làm gì |
|---|---|
| http://127.0.0.1:8020 | Medaka, dành cho ban tổ chức |
| http://127.0.0.1:8040 | Trang nộp hồ sơ, dành cho thí sinh |
| http://127.0.0.1:5678/form/medaka-intake | Nộp hồ sơ qua luồng n8n |
| http://127.0.0.1:5678/form/medaka-report | Nộp báo cáo dự án qua luồng n8n |

Hai biểu mẫu n8n lên chậm hơn Medaka, thường khoảng nửa phút, lần đầu có thể hơn một phút.

Tắt, dữ liệu vẫn còn:

```powershell
docker compose down
```

Mở lại thì gõ `docker compose up -d`. Đừng thêm `-v` vào lệnh tắt: `docker compose down -v` xóa hết hồ sơ và quyết định.

### Cách 2: `chay.bat`

1. Cài Python, nhớ đánh dấu "Add python.exe to PATH".
2. Bấm đúp `chay.bat`. Lần đầu cần mạng và mất vài phút để cài thư viện vào thư mục `.venv`.
3. Trình duyệt tự mở http://127.0.0.1:8020. Cổng đó đang bận thì Medaka dùng 8021. Trang nộp cho thí sinh ở http://127.0.0.1:8040. Cửa sổ đen ghi đúng cả hai địa chỉ.

Tắt: đóng cửa sổ đen, hoặc bấm Ctrl+C trong đó.

## Thử với hồ sơ mẫu

Lần đầu mở có sẵn 5 hồ sơ giả lập, B01 tới B05. Nút **VI / EN / 繁** ở góc trên bên phải đổi cả giao diện sang tiếng Anh hoặc tiếng Trung phồn thể kiểu Hong Kong. Mở thẳng một thứ tiếng: http://127.0.0.1:8020/?lang=en hoặc http://127.0.0.1:8020/?lang=zh.

1. Bấm **Đăng nhập** và điền tên. Không có tài khoản hay mật khẩu, tên chỉ để ghi vào sổ ai đã duyệt gì.
2. **Mở vòng:** đọc bộ luật rồi bấm "Duyệt bộ luật". Trang nộp chỉ nhận bài sau bước này. Sang thẻ "Giám khảo", bấm "Dùng giám khảo giả lập".
3. **Xem lỗi:** mở B04. Với từng cảnh báo, xem trang gốc rồi chọn "Đúng là lỗi", "Hỏi đội" hoặc "Báo nhầm". Cảnh báo có con số thì thêm nút "Không phải số của đội", dùng khi máy lấy nhầm số của nơi khác. Xem hết thì sang thẻ "Quyết định", chọn "Đạt", ghi lý do rồi bấm "Ghi quyết định". Còn lỗi rõ chưa giải quyết thì Medaka hỏi thêm vì sao vẫn cho qua.
4. **Đi tiếp:** chọn B04 ở ô góc trên bên phải, rồi làm lần lượt:
   - Bước 5: đọc và duyệt bộ tài liệu cho giám khảo.
   - Bước 6: chọn ít nhất 3 giám khảo. Ai đã tự khai có quan hệ với đội thì không giao được. Ai máy ngờ là có liên quan thì phải ghi lý do mới giao được.
   - Bước 7: bấm "Dùng điểm giả lập có sẵn". Muốn tự nhập điểm thì tải bảng chấm trống ngay ở bước này.
   - Bước 8 và 9: ghi quyết định của hội đồng, đọc và duyệt thư. Medaka không gửi thư, bạn tự chép đi gửi.
   - Bước 10: nộp báo cáo tiến độ, dùng các tệp trong `nhanh/7-theo-doi/du-lieu-gia/B04`. Báo cáo thành một hồ sơ mới tên `B04-BC1`. Mở nó ở **Xem lỗi**, xem cảnh báo và ghi quyết định xong thì bước 10 mới có số.
5. **Phòng hồ sơ:** chọn B04 rồi bấm "Bắt đầu". Ba trợ lý đọc to và dẫn qua từng trang, dừng ở mỗi chỗ số chưa khớp cho tới khi bạn bấm "Xem tiếp". Hỏi ở khung bên phải.
6. **Lớp tập chấm:** bấm "Ban tổ chức", rồi "Dùng bài mẫu có sẵn". Sang "Giám khảo tập", chọn một tên, đọc bài mẫu và chấm. Nộp xong mới thấy điểm chuẩn, mình lệch bao nhiêu ở từng tiêu chí và trang làm căn cứ.
7. **Đợt tiền:** hồ sơ được hội đồng ghi "Được chọn" ở bước 8 thì hiện ở đây. Điền tổng tiền, bấm "Chia theo mẫu", sửa số tiền và ngày rồi bấm "Duyệt lịch". Sau đó bấm "Duyệt chi" cho Đợt 1, rồi "Ghi đã chuyển" kèm số chứng từ.
8. **Bài nộp:** duyệt bộ luật xong là có sẵn ba email mẫu tự vào đây. `HK018` đúng hạn nên máy đưa thẳng vào sổ và kiểm. `HK019` tới trễ 2 giờ 13 phút, và một thư không ghi mã hồ sơ, nên hai bài này chờ bạn quyết: bấm "Xem và quyết", ghi lý do, rồi nhận hoặc không nhận.
9. **Nộp như thí sinh:** ở màn hình Bài nộp bấm "Mở thử", hoặc mở http://127.0.0.1:8040. Kéo hai tệp trong `mau/moi/ho-so/B02` vào rồi nộp. Vài giây sau hồ sơ tự hiện ở Bài nộp với mã `WEB-001`. Chưa có khóa AI thì tệp mẫu `B01` tới `B05` và email mẫu `HK018` dùng câu AI đã lưu sẵn, tệp khác chỉ có phần máy kiểm. Nộp lại hồ sơ mẫu thì có thêm cảnh báo trùng email, đó là máy làm đúng.
10. **Cả vòng:** so các hồ sơ cạnh nhau theo mã, không xếp hạng. Ở đây có báo cáo vòng để in, bảng Excel để tải, và số trang, số cảnh báo máy đã làm.

**Ba thứ tiếng:** giao diện dịch bằng từ điển soạn sẵn ngay trong trình duyệt, không gọi AI và không gửi gì thêm ra ngoài. Riêng câu do AI viết (giải thích chỗ lệch, tóm tắt, thư) thì AI viết luôn cả ba thứ tiếng trong cùng một lần gọi. Máy so từng con số với câu tiếng Việt; bản dịch nào lệch số hoặc sai chữ thì bỏ, chỗ đó hiện câu tiếng Việt. Lời của hồ sơ, lời người viết thêm và tệp Excel tải về giữ nguyên ngôn ngữ gốc. Thư có thêm bản dịch để đọc ở dưới; bản được duyệt vẫn là thư tiếng Việt ở trên.

**Phòng hồ sơ** chỉ mở cho hồ sơ đã được người quyết "Đạt". Các cảnh dựng từ sổ, không gọi AI. Trợ lý chỉ nói hồ sơ ghi gì, ở trang nào; hỏi điểm, hỏi hay dở hay hỏi so với đội khác thì trợ lý từ chối.

- **Hỏi khi chưa có khóa AI:** máy tìm trong sổ và trong chữ của hồ sơ, trả về đúng câu kèm tệp và số trang. Không gửi gì ra ngoài. Câu hỏi phải gần với chữ trong hồ sơ và cùng thứ tiếng.
- **Hỏi khi có khóa AI:** câu hỏi và chữ của hồ sơ đó gửi tới hãng AI bạn chọn, tên thành viên, email và số điện thoại được che trước. Câu nào AI viết mà không có câu gốc trên trang, sai số hoặc có lời khen chê thì bị bỏ. AI lỗi thì máy tự tìm như khi không có khóa.
- **Chỗ hồ sơ ghi khác nhau:** câu trả lời luôn kèm đủ hai số và hai trang, không chọn giúp.
- **Mỗi người chỉ thấy câu mình hỏi,** để giám khảo chấm độc lập. Tên trên màn hình là tên tự điền, chưa có mật khẩu.
- **Giọng đọc** là giọng có sẵn trong Windows, chạy trên máy. Máy không có giọng của thứ tiếng đang chọn thì trợ lý chỉ hiện chữ.

**Lớp tập chấm** cho giám khảo chấm thử một hồ sơ mẫu trước khi chấm thật. Không gọi AI, máy chỉ trừ hai con số.

- **Chuẩn do người đặt.** Mỗi điểm chuẩn phải có lý do, có thể kèm trang và câu làm căn cứ. Giám khảo thấy chuẩn không hợp lý thì ghi lại cho ban tổ chức.
- **Bài có sẵn là hồ sơ giả lập,** điểm chuẩn do người làm Medaka đặt để dùng thử. Vòng thật nên bấm "Dùng hồ sơ của bạn": tệp PDF của mùa trước, đã được đội đồng ý và đã bỏ tên người. Máy không nhận tệp của hồ sơ đang xét trong vòng.
- **Mỗi giám khảo chấm một lần,** vì nộp xong là đã thấy chuẩn. Đổi bài mẫu thì mọi người tập lại.
- **"Phải tập xong mới nhận điểm thật"** bật sẵn khi mở lớp. Khi bật, bảng điểm có giám khảo chưa tập xong thì bước 7 chưa gộp. Tắt đi thì bước 6 chỉ ghi ai chưa tập.
- **Lệch nhiều** là hơn mức "cần bàn" trong bộ luật, giống lúc gộp điểm thật. Medaka không sửa điểm thật theo độ lệch, không loại giám khảo nào và không đưa độ lệch vào thư hay báo cáo.
- **Nhiều người cùng lệch một phía** ở một tiêu chí thì bảng của ban tổ chức nhắc xem lại mô tả tiêu chí hoặc điểm chuẩn.
- Chưa có mật khẩu, nên màn hình chỉ nhắc đừng mở bài của người khác, không chặn được.

**Đợt tiền** gắn lịch báo cáo với từng lần chi, cho các dự án đã được chọn. Không gọi AI, hạn và số tiền do mã tính.

- **Người lập lịch.** Bộ luật có ghi đợt tiền thì máy điền sẵn theo đó; không ghi thì gợi ý mẫu chung ba đợt 10, 45, 45 phần trăm và nói rõ là mẫu chung. Lịch chỉ có hiệu lực khi người duyệt.
- **Nhắc hạn.** Báo cáo sắp tới hạn, quá hạn hay đang chờ quỹ xem thì hiện ngay ở đầu danh sách. Thư nhắc máy soạn sẵn, người sửa và duyệt rồi tự chép đi gửi.
- **Tiền luôn chờ người.** Đợt trước đã duyệt và báo cáo đã nhận xong thì đợt sau mới tới lượt duyệt, máy không tự duyệt. Còn thiếu báo cáo thì không duyệt được, ghi lý do cũng không qua. Giữ lại phải ghi lý do.
- **Medaka không chuyển tiền.** "Ghi đã chuyển" chỉ là ghi lại ngày và số chứng từ của lần chuyển ở ngân hàng.
- **Sổ của quỹ khác bảng của đội** về một đợt đã nhận thì màn hình để cả hai số cạnh nhau, không chọn giúp.
- Sửa lịch, bỏ một lần ghi nhầm đều giữ bản cũ trong nhật ký, kèm tên người và giờ.
- Chưa có mật khẩu, nên ai mở được Medaka cũng ghi được "Duyệt chi" với tên tự điền. Quỹ thật cần có đăng nhập trước khi dùng phần này.

**Nhờ AI viết:** ở màn hình Đi tiếp, bước 5 có nút AI viết tóm tắt, bước 9 có nút AI viết lại thư. Hai nút chỉ có khi bản đó chưa được duyệt, không bấm thì bản soạn theo mẫu vẫn dùng được. Chưa có khóa AI thì `B01` tới `B05` vẫn viết được bằng câu đã lưu, có ghi rõ là đã lưu. Riêng thư chỉ khớp khi mọi cảnh báo được đánh dấu Đúng là lỗi hoặc Hỏi đội, bạn không thêm lỗi nào và hội đồng không ghi phản hồi. Không khớp thì nút báo thiếu khóa.

Còn hai việc phải làm ở màn hình cũ http://127.0.0.1:8020/quy-trinh: nhờ AI đọc báo cáo tiến độ (cần khóa) và tải mẫu bảng theo dõi. Hai màn hình dùng chung một sổ.

## Điền khóa AI

Medaka gọi được 12 nơi. **Bạn chỉ cần một khóa.**

1. Chép `.env.example` thành `.env`:

   ```powershell
   copy .env.example .env
   ```

2. Điền khóa vào đúng dòng của hãng bạn dùng:

   | Hãng | Dòng điền khóa | `MEDAKA_AI=` | Lấy khóa ở |
   |---|---|---|---|
   | Google Gemini | `GEMINI_API_KEY` | `gemini` | https://aistudio.google.com/apikey |
   | OpenAI (ChatGPT) | `OPENAI_API_KEY` | `openai` | https://platform.openai.com/api-keys |
   | Anthropic (Claude) | `ANTHROPIC_API_KEY` | `anthropic` | https://platform.claude.com/settings/keys |
   | DeepSeek | `DEEPSEEK_API_KEY` | `deepseek` | https://platform.deepseek.com/api_keys |
   | Alibaba Cloud (Qwen) | `QWEN_API_KEY` | `qwen` | https://modelstudio.console.alibabacloud.com |
   | Moonshot (Kimi) | `KIMI_API_KEY` | `kimi` | https://platform.kimi.ai/console/api-keys |
   | Z.ai (GLM) | `GLM_API_KEY` | `glm` | https://z.ai/manage-apikey/apikey-list |
   | xAI (Grok) | `GROK_API_KEY` | `grok` | https://console.x.ai |
   | OpenRouter | `OPENROUTER_API_KEY` | `openrouter` | https://openrouter.ai/keys |
   | SCNet | `SCNET_API_KEY` | `scnet` | https://www.scnet.ai, mục MaaS, API Key |
   | Ollama, chạy ngay trên máy bạn | không cần khóa, điền `OLLAMA_MODEL` | `ollama` | https://ollama.com/download |
   | Nơi khác cùng kiểu gọi với OpenAI | `RIENG_API_KEY`, `RIENG_BASE_URL`, `RIENG_MODEL` | `rieng` | nơi bạn thuê |

3. Điền một khóa thì để trống `MEDAKA_AI` cũng được. Điền nhiều khóa thì phải ghi rõ, Medaka không tự chọn giúp.
4. Thử khóa. Lệnh này chỉ gửi một câu "Hello", không gửi hồ sơ, không in khóa ra:

   ```powershell
   .venv\Scripts\python.exe nhanh\ai\goi_ai.py
   ```

5. Mở lại Medaka. Với Docker thì chạy lại `docker compose up --build -d`.

Cần biết trước khi chọn:

- **Khóa chỉ nằm trong `.env`** và không lên GitHub. Medaka không có ô nhập khóa trên trang web, vì chưa có đăng nhập. Đừng gửi tệp `.env` cho ai.
- **Hồ sơ gửi đi đâu:** tới đúng hãng bạn chọn. Email và số điện thoại được che trước, trừ trang chỉ có ảnh. Các màn hình và trang nộp tự ghi tên hãng đó. Chọn Ollama thì hồ sơ không rời máy.
- Hãng đang chọn bị lỗi thì Medaka báo lỗi, không tự gửi hồ sơ sang hãng khác.
- Chọn hãng trước khi mở nhận hồ sơ. Thí sinh nộp rồi mới đổi thì điều họ đã đọc lúc nộp không còn đúng.
- Mô hình phải đọc được ảnh, vì có trang hồ sơ chỉ là ảnh. Đổi mô hình ở dòng `..._MODEL` trong `.env`, hoặc cho từng việc trong `cau-hinh/mo-hinh.json`.
- Gói ChatGPT Plus không kèm khóa API. Khóa SCNet loại `sk-tp-` không dùng được ở đây.
- Google không mở khóa Gemini ở Hong Kong ([danh sách nơi được dùng](https://aistudio.google.com/docs/available-regions?hl=en)).
- Mô hình Claude mặc định giữ nội dung 30 ngày.
- Các con số đo trong tài liệu đều là của Gemini. Những nơi khác mới thử bằng câu trả lời giả, chưa đo đọc đúng tới đâu.

Câu AI lưu sẵn cho hồ sơ mẫu nằm ở `mau/demo/tra-loi-ai.json`, do Gemini viết và chỉ dùng khi chưa có khóa. Sửa lời dặn AI hoặc hồ sơ mẫu thì lưu lại bằng `.venv\Scripts\python.exe mau\ghi_tra_loi.py`. Lệnh này cần khóa Gemini, gửi 5 hồ sơ giả lập tới Google và mất khoảng 6 phút với khóa miễn phí.

## Nhận hồ sơ tự động

Bạn chỉ chuẩn bị hai thứ: **bộ luật** và **danh sách giám khảo**, cả hai ở màn hình Mở vòng. Duyệt bộ luật xong thì hồ sơ tự vào, không phải tải lên từng bộ. Có ba đường vào, tất cả hiện chung ở màn hình **Bài nộp**:

| Đường vào | Thí sinh làm gì | Bạn làm gì |
|---|---|---|
| Trang nộp | Điền email, thả tệp, nhận biên nhận có mã hồ sơ và giờ nộp | Gửi link cho thí sinh |
| Hộp thư | Gửi email có tệp đính kèm | Điền tài khoản vào `.env` một lần |
| Thư mục `hop-nhan` | Không cần làm gì | Lưu email (`.eml`) hoặc tệp nén (`.zip`) vào thư mục ghi ở màn hình Bài nộp |

**Đúng hạn hay trễ hạn** do mã tính, không phải AI. Hạn là ngày ghi ở bộ luật cộng với giờ chốt và múi giờ. Bộ luật không ghi giờ thì Medaka lấy 23:59, bạn thấy và duyệt số này ở Mở vòng. Trong phút cuối vẫn là đúng hạn.

| Máy xếp | Việc tiếp theo |
|---|---|
| Đúng hạn và rõ ràng | Máy tự đưa vào sổ rồi kiểm |
| Trễ hạn | Giữ nguyên tệp, chưa kiểm, chưa gửi AI. Người nhận hoặc không nhận, phải ghi lý do |
| Cần người xem | Thiếu mã hồ sơ, tệp hỏng, mã đã có người khác dùng, hồ sơ đã có quyết định, hoặc giờ gửi chưa chắc chắn |

Nộp lại trước hạn thì bản mới thay bản cũ. Nộp lại sau hạn thì bản cũ được giữ, bản mới chờ người quyết. Đang trong thời gian bổ sung thì máy dùng hạn bổ sung. Muốn nộp lại ở trang nộp, thí sinh phải có mã nộp lại ghi trên biên nhận, để người khác không đè được hồ sơ của họ.

**Nối hộp thư.** Điền các dòng `MEDAKA_THU_…` trong `.env` rồi mở lại Medaka. Với Gmail thì dùng [mật khẩu ứng dụng](https://myaccount.google.com/apppasswords), không dùng mật khẩu thường. Medaka chỉ đọc thư có tệp đính kèm, mỗi phút một lần, không xóa, không gửi, không đánh dấu đã xem. Nên lập một hộp thư riêng cho cuộc thi.

**Cho thí sinh ở ngoài vào.** Trang nộp hiện chỉ mở được trên máy đang chạy Medaka. Muốn thí sinh nộp qua mạng thì phải đặt Medaka lên máy chủ của ban tổ chức và chỉ đưa cổng 8040 ra ngoài qua HTTPS. **Đừng mở cổng 8020 ra ngoài:** màn hình của ban tổ chức chưa có mật khẩu.

Đã điền khóa AI thì hồ sơ đúng hạn được gửi tới hãng AI bạn chọn ngay khi vào sổ. Trang nộp ghi rõ điều này cho thí sinh trước khi họ đồng ý.

## Mở vòng mới

Mỗi vòng có một sổ riêng, vòng cũ vẫn còn nguyên.

1. Vào **Mở vòng**, bấm "Tải mẫu Excel". Mẫu điền sẵn bộ luật đang chạy, bạn sửa lại theo thể lệ của mình. Làm quỹ khởi nghiệp thì bấm "Mẫu quỹ khởi nghiệp": có sẵn ba đợt tiền ở thẻ `Đợt tiền` và hai kỳ báo cáo ở thẻ `Kỳ báo cáo`. Đây là mẫu tự đặt, không phải thể lệ của quỹ nào.
2. Bấm "Tải bộ luật lên". Sai chỗ nào thì màn hình ghi rõ thẻ nào, hàng nào. Đúng thì hiện những gì máy hiểu để bạn so với thể lệ.
3. Bấm "Mở vòng mới với bộ luật này". Medaka tự tắt rồi mở lại trong vài giây.
4. Đọc lại bộ luật rồi duyệt, nạp danh sách giám khảo từ Excel ("Tải bảng mẫu" ở thẻ Giám khảo), rồi gửi link trang nộp cho thí sinh.

Muốn quay lại vòng trước thì bấm "Chuyển sang vòng này" ở cùng chỗ đó. Mở bằng `chay.bat --n8n` thì phải tự tắt rồi mở lại Medaka.

Vẫn đặt được trong `.env` như trước: `MEDAKA_CHUONG_TRINH` là mã chương trình, `MEDAKA_TEN_SO` là tên sổ. Tên sổ bắt đầu bằng `demo` thì có sẵn hồ sơ mẫu, tên khác thì trống. Vòng chọn ở màn hình được ưu tiên hơn `.env`; chuyển về vòng gốc thì `.env` lại có tác dụng.

## Sao lưu và khôi phục

Mỗi lần sao lưu là một thư mục riêng nằm cạnh `medaka`, tên có ngày giờ, nên bản sau không đè lên bản trước.

**Sao lưu với `chay.bat`.** Đóng cửa sổ Medaka rồi gõ:

```powershell
Copy-Item -Recurse du-lieu "../medaka-sao-luu-$(Get-Date -Format yyyyMMdd-HHmm)"
```

**Sao lưu với Docker:**

```powershell
docker compose stop
docker compose cp medaka:/du-lieu "../medaka-sao-luu-$(Get-Date -Format yyyyMMdd-HHmm)"
docker compose start
```

**Khôi phục.** Thay `20270115-0930` bằng ngày giờ của bản muốn lấy lại. Với `chay.bat`, đóng cửa sổ Medaka rồi gõ:

```powershell
.venv\Scripts\python.exe may-chu\khoi_phuc.py ..\medaka-sao-luu-20270115-0930
```

Với Docker:

```powershell
docker compose down
docker compose run --rm --no-deps -v "../medaka-sao-luu-20270115-0930:/sao-luu:ro" medaka python may-chu/khoi_phuc.py /sao-luu
docker compose up -d
```

Sổ đang có không bị xóa. Nó được đổi tên thành dạng `vong-1-truoc-0115-093000`, muốn xem lại thì ghi tên đó vào `MEDAKA_TEN_SO`. Bộ luật tải lên từ màn hình cũng được đưa về theo.

## Thêm chương trình mới

Cách dễ nhất là dùng mẫu Excel ở [Mở vòng mới](#mở-vòng-mới). Phần dưới đây dành cho ai muốn tự viết tệp luật, để có đủ mọi tùy chọn. Tệp `.json` viết xong cũng tải lên được ở cùng nút đó, khi ấy bỏ qua bước 3 và 4.

Mỗi cuộc thi hoặc quỹ là một tệp luật. Thêm chương trình thì thêm một tệp, không phải sửa mã. Đang có sẵn `hk-agents` (Hong Kong AI Agents Challenge), `quy-mau` và `quy-khoi-nghiep` (hai quỹ tự đặt để làm mẫu, cái sau có đợt tiền).

**Bước 1. Chép tệp mẫu.** Tên tệp chính là mã chương trình, chỉ gồm chữ thường không dấu, số và dấu gạch.

```powershell
copy cau-hinh\chuong-trinh\quy-mau.json cau-hinh\chuong-trinh\quy-truong-toi.json
```

**Bước 2. Sửa theo thể lệ của bạn.** Mở bằng Notepad hoặc VS Code. Điều nào cũng phải ghi `nguon`: lấy từ mục nào của thể lệ.

| Mục | Ghi gì |
|---|---|
| `id`, `ten` | Mã, trùng tên tệp, và tên chương trình |
| `ke_thua` | Giữ nguyên `"nen"` |
| `cai_dat` | Để `{}` cũng được. Thể lệ đã trả lời một câu trong ô "Cần hỏi sớm" thì ghi ở đây để máy thôi hỏi: `nop_tre`, `diem_san` hoặc `khieu_nai`, ví dụ `"diem_san": {"gia_tri": "Không có", "nguon": "điều 6"}` |
| `dieu_kien` | Điều kiện dự thi. Xem bảng dưới |
| `phan_bat_buoc` | Các phần phải có trong slide. `cach_goi` là những cách đội hay đặt tiêu đề cho phần đó |
| `slide_khac` | Tiêu đề slide khác mà đội hay có, như "Đội ngũ". Máy thấy thì không nhắc là phần lạ |
| `nhan_video` | Những chữ đội hay viết cạnh link video demo |
| `tieu_chi` | Tiêu chí chấm. Tổng `diem` phải đúng 100 |
| `moc` | Các mốc, ngày viết dạng `2027-03-31` |
| `muc` › `nhan-ho-so` | Giờ chốt `gio_nop`, múi giờ `mui_gio`. Tên mốc là hạn nộp ghi ở `moc_nop`; không ghi thì máy tìm mốc có chữ "hạn nộp" |
| `muc` › `van-hanh` | Số lần và số ngày cho bổ sung, có cho AI đọc trang ảnh không |
| `muc` › `cham-diem` | Số giám khảo ít nhất, lệch bao nhiêu thì phải bàn lại. `cach_gop` hiện chỉ có `"trung bình"`. `hieu_chinh_irt` để `false`, phần này chưa dùng |
| `muc` › `thong-bao` | Có gửi phản hồi cho đội không được chọn không, hạn xác nhận và hỏi lại |
| `muc` › `tieu-chi` | Xếp bằng chứng cạnh tiêu chí nào. Số dòng và thứ tự phải giống `tieu_chi` |
| `muc` › `lich-tien` | Không bắt buộc. Loại tiền, tổng tiền mỗi dự án, các đợt tiền và kỳ báo cáo. Chép từ `quy-khoi-nghiep.json` rồi sửa |

Máy tự kiểm được ba điều kiện. Điều kiện khác vẫn thêm được, `truong` đặt tên gì cũng được, ví dụ `co_giay_xac_nhan`, nhưng hồ sơ nào cũng sẽ có một cảnh báo để người tự kiểm.

| `truong` | Nghĩa | Ví dụ |
|---|---|---|
| `so_thanh_vien` | Số người trong đội | `"so_sanh": "<=", "gia_tri": 4` |
| `co_de_an_ppt` | Có slide `.pptx` | `"so_sanh": "==", "gia_tri": true` |
| `co_video_demo` | Có link video demo | `"so_sanh": "==", "gia_tri": true` |

`so_sanh` chỉ nhận `<=`, `>=`, `<`, `>`, `==`, `!=`.

`noi_dung` của điều kiện là câu đội sẽ đọc trong thư, nên đổi `gia_tri` thì sửa cả câu này cho khớp. Tên phần trong `phan_bat_buoc` cũng vào thư.

<details>
<summary>Các tên dùng trong <code>muc</code> › <code>tieu-chi</code>, phải xếp đủ cả 17</summary>

| Tên | Nghĩa | Tên | Nghĩa |
|---|---|---|---|
| `pain_points` | Vấn đề | `pilot_weeks` | Số tuần thử nghiệm |
| `technical_solution` | Cách làm | `accuracy` | Độ chính xác |
| `expected_outcomes` | Kết quả mong đợi | `price_per_month` | Giá mỗi tháng |
| `demo_video` | Video demo | `monthly_revenue` | Doanh thu một tháng |
| `budget` | Bảng kinh phí | `annual_revenue` | Doanh thu một năm |
| `active_users` | Số người đang dùng | `total_budget` | Tổng kinh phí |
| `registered_users` | Số người đăng ký | `launch_date` | Tháng ra mắt |
| `classrooms` | Số lớp đang dùng | `so_thanh_vien` | Số thành viên |
| `partner_schools` | Số trường hợp tác | | |

</details>

**Bước 3. Chọn chương trình và đặt tên sổ mới** trong `.env`. Chưa có tệp này thì tạo bằng `copy .env.example .env`. Tên sổ không được bắt đầu bằng `demo`.

```
MEDAKA_CHUONG_TRINH=quy-truong-toi
MEDAKA_TEN_SO=quy-2027
```

**Bước 4. Kiểm tệp.** Sai chỗ nào, lệnh này nói chỗ đó.

Với `chay.bat` (sau khi đã chạy nó ít nhất một lần):

```powershell
.venv\Scripts\python.exe nhanh\dieu-phoi\chuong_trinh.py quy-truong-toi
```

Với Docker, dựng lại để tệp mới vào trong rồi kiểm:

```powershell
docker compose up --build -d
docker compose exec medaka python nhanh/dieu-phoi/chuong_trinh.py quy-truong-toi
```

Đúng thì hiện "Chương trình quy-truong-toi dùng được", kèm số điều kiện, phần bắt buộc, tiêu chí và mốc máy đọc thấy. So mấy số này với thể lệ: thiếu thì có mục chưa ghi vào. Tệp còn chỗ sai thì trang Mở vòng cũng chưa cho duyệt.

**Bước 5. Mở lại Medaka,** vào Mở vòng, đọc lại bộ luật rồi bấm duyệt. Duyệt xong mới nhận hồ sơ. Đang giữa vòng thì không đổi luật được.

## Bảng điểm Excel

Ở bước 7 của **Đi tiếp**, bấm "Tải bảng chấm trống" để có bảng ghi sẵn tên các giám khảo của hồ sơ đó. Bảng tự làm cũng được, miễn đúng dạng này:

- Trang `Điểm`: các cột `Hồ sơ`, `Giám khảo`, `Có quan hệ` (ghi `có` hoặc `không`), mỗi tiêu chí một cột đúng tên trong bộ luật, `Tổng`, rồi `Nhận xét: <tên tiêu chí>`. Hàng thứ hai là `Tối đa`.
- Trang `Tổng hợp`: hai cột `Hồ sơ` và `Trung bình`.

Mỗi giám khảo được giao phải có một dòng cho hồ sơ. Medaka cộng lại từ đầu, chỗ nào trong bảng cộng sai hoặc còn trống thì báo và chưa gộp.

## Lỗi hay gặp

| Bạn thấy | Vì sao và làm gì |
|---|---|
| `Không tìm thấy Python 3.10 trở lên` | Chưa cài Python, bản quá cũ, hoặc lúc cài quên đánh dấu "Add python.exe to PATH". Cài lại rồi bấm lại `chay.bat` |
| `Chưa cài xong. Xem dòng lỗi ngay phía trên` | Thường là mất mạng giữa chừng. Bấm lại `chay.bat`, máy cài tiếp |
| `chay.bat` mở ở 8021 thay vì 8020 | Cổng 8020 đang bận, thường vì cửa sổ Medaka trước còn mở. Dùng được bình thường |
| Docker báo `port is already allocated`, `ports are not available` hoặc `Only one usage of each socket address` | Cổng đang bận, có thể vì `chay.bat` còn mở. Tắt chương trình đó, hoặc bỏ dấu `#` trước `MEDAKA_CONG`, `MEDAKA_CONG_NOP` và `MEDAKA_CONG_N8N` trong `.env` rồi chạy lại. Địa chỉ mở đổi theo, ví dụ http://127.0.0.1:8030 |
| Trang "Medaka chưa mở được" | Trang đó ghi lý do, thường là tên sổ hoặc chương trình trong `.env` chưa đúng. Sửa rồi gõ `docker compose up --build -d` |
| Docker báo `unhealthy` | Medaka chưa lên. Xem dòng lỗi bằng lệnh ở cuối bảng này |
| Docker báo không kết nối được `docker daemon` hoặc `dockerDesktopLinuxEngine` | Docker Desktop chưa bật hoặc chưa lên xong |
| Biểu mẫu n8n chưa mở được, Medaka thì đã lên | n8n lên sau. Chờ khoảng một phút rồi tải lại trang |
| Nộp qua n8n thấy `Problem loading form` hoặc `Problem submitting response` | Thường vì chưa duyệt bộ luật. Vào Mở vòng để duyệt, rồi nộp lại |
| `Bộ luật chưa được duyệt nên chưa nhận hồ sơ` | Như trên |
| `Bộ luật đã khác bản được duyệt cho vòng này` | Có người sửa tệp luật giữa vòng. Trả tệp về như cũ, hoặc mở sổ mới |
| `Sổ demo chỉ có hồ sơ mẫu của chương trình hk-agents` | Bạn đổi chương trình mà tên sổ vẫn là `demo`. Đặt `MEDAKA_TEN_SO` khác |
| `chưa có khóa AI` | Chưa điền khóa nào trong `.env`, hoặc điền rồi mà chưa mở lại Medaka. Chỉ 5 hồ sơ mẫu và email mẫu HK018 có câu AI lưu sẵn. Nút AI viết chỉ có câu lưu sẵn cho 5 hồ sơ mẫu |
| `AI chưa đọc được hồ sơ này` | Chưa có khóa AI, khóa sai, hết lượt hoặc hãng AI đang bận. Cảnh báo lúc này chỉ dựa trên luật nên có thể thiếu |
| Báo khóa sai hoặc đã bị xóa | Chép thiếu khóa, điền nhầm dòng, hoặc khóa đang tắt. Chạy lại lệnh thử khóa ở mục "Điền khóa AI" |
| Báo hết lượt hoặc hết tiền | Vào trang của hãng đó xem hạn mức và thanh toán |
| `.env` có nhiều khóa mà AI chưa bật | Ghi rõ `MEDAKA_AI=` là hãng nào |
| `Gemini hết hạn mức` | Khóa miễn phí hết lượt. Chờ vài phút, nếu hết lượt ngày thì chờ hôm sau |
| Mở ra vẫn thấy giao diện cũ | Thiếu thư mục `giao-dien/ban-dung`. Tải lại mã nguồn, hoặc [dựng lại giao diện](#sửa-giao-diện) |
| Slide chỉ hiện chữ, không hiện ảnh | Vừa nộp thì chờ một chút, ảnh tự hiện. Nếu trang báo máy chưa có LibreOffice thì cài rồi mở lại Medaka, hoặc dùng Docker |
| Ảnh slide khác chút so với khi mở bằng PowerPoint | Medaka vẽ lại slide bằng LibreOffice với phông thay thế, nên cỡ chữ và chỗ xuống dòng có thể khác. Chữ và số để kiểm vẫn lấy thẳng từ tệp gốc |
| `cần LibreOffice để đọc loại tệp này` | Tệp Office cũ hoặc tệp Word mà máy chưa đổi được. Cài LibreOffice rồi nộp lại, dùng Docker, hoặc nhờ đội gửi bản PDF |
| Trang nộp báo chưa mở nhận | Chưa duyệt bộ luật, hoặc tệp luật đã đổi sau khi duyệt. Vào Mở vòng |
| Màn hình Bài nộp báo máy chủ thư từ chối đăng nhập | Sai tài khoản, hoặc dùng mật khẩu thường thay vì mật khẩu ứng dụng. Sửa trong `.env` rồi mở lại Medaka |
| Lưu thư vào `hop-nhan` mà Bài nộp không hiện | Tệp phải có đuôi `.eml` hoặc `.zip` và nằm đúng thư mục ghi ở màn hình Bài nộp. Outlook lưu ra `.msg` thì chọn lại kiểu lưu, hoặc nộp thẳng các tệp đính kèm |
| `sai cú pháp ở dòng …` khi thêm chương trình | Thiếu dấu phẩy hoặc dấu ngoặc ở dòng đó hoặc dòng ngay trên |
| `Chưa đọc được bộ luật nên màn hình tạm dừng` | Có người sửa hỏng tệp chương trình. Hồ sơ vẫn còn trong sổ. Sửa chỗ được báo rồi tải lại trang |
| `Tệp chương trình còn chỗ phải sửa` ở trang Mở vòng | Sửa từng chỗ trang đó ghi. Lệnh ở [bước 4](#thêm-chương-trình-mới) cũng báo y như vậy |

Với Docker, xem dòng lỗi gần nhất bằng:

```powershell
docker compose logs medaka api n8n --tail 50
```

## Phần thêm

### Dùng n8n khi không có Docker

Cần [Node.js](https://nodejs.org/) 24 trở lên và khoảng 1,8 GB trống. Chạy `chay.bat` một lần trước, rồi cài n8n vào thư mục `medaka-n8n` nằm cạnh `medaka`. Lúc cài hiện nhiều dòng `npm warn deprecated` là bình thường, mất khoảng 7 phút:

```powershell
mkdir ..\medaka-n8n
npm install --prefix ..\medaka-n8n n8n@2.50.20
```

Sau đó mở cả ba phần cùng lúc:

```powershell
.\chay.bat --n8n
```

Các địa chỉ giống bản Docker. Lần đầu n8n có thể mất khoảng ba phút mới lên. Cách này cần cả ba cổng 8020, 8016 và 5678 còn trống. Dữ liệu của n8n nằm ở `medaka-n8n\du-lieu`, không lẫn với n8n bạn đang dùng cho việc khác.

### Sửa giao diện

Mã của giao diện nằm ở repo riêng [medaka-ui-2](https://github.com/Nguyenha3006/medaka-ui-2). Ở đây chỉ có bản đã dựng, trong `giao-dien/ban-dung`, nên chạy Medaka không cần Node.js.

Muốn sửa thì cài [Node.js](https://nodejs.org/) 22 trở lên, tải `medaka-ui-2` về cạnh thư mục `medaka` rồi dựng:

```powershell
git clone -b noi-may-chu https://github.com/Nguyenha3006/medaka-ui-2 ../medaka-ui-2
cd ../medaka-ui-2
npm install
npm run gop
```

Lệnh `npm run gop` dựng giao diện và chép vào `medaka`. Thêm hoặc sửa chữ trên màn hình thì chạy `npm run kiem` để biết câu nào chưa có bản tiếng Anh hoặc tiếng Hong Kong, rồi điền vào `src/dich/`. Dùng `chay.bat` thì tải lại trang là thấy. Dùng Docker thì chạy lại `docker compose up --build -d`.

### Thư mục

| Thư mục | Bên trong |
|---|---|
| `giao-dien/` | `ban-dung` là giao diện mới đã dựng, `public` là màn hình cũ |
| `may-chu/` | Máy chủ của màn hình |
| `loi/`, `khuon/` | Phần đọc và so hồ sơ, bộ luật có sẵn. Đã khóa để đo, đừng sửa |
| `nhanh/` | 7 nhánh: `dieu-phoi` và `ai` lo phần thu nhận, kiểm tra, tìm lỗi; `4-` tới `7-` là các bước sau |
| `cau-hinh/` | Mô hình AI, các mức vận hành, chương trình tự thêm, từ ngữ để đọc hồ sơ tiếng Trung (`tieng-trung.json`), mẫu lịch chung (`lich-tien.json`) |
| `mau/` | Hồ sơ giả lập |
| `n8n/` | Luồng n8n |
| `test/` | Bộ test |
| `du-lieu/` | Sổ và tệp của các đội, tự tạo khi chạy `chay.bat`, không đưa lên git |

### Chạy test

Chạy `chay.bat` một lần trước để có `.venv`. Cả bộ có hơn 600 bài, mất khoảng 10 phút, không dùng khóa AI và không đụng tới sổ của bạn.

```powershell
.venv\Scripts\python.exe -m pip install -r test\requirements.txt
cd test
..\.venv\Scripts\python.exe -W ignore -m unittest
```

Chạy một tệp cho nhanh: thêm tên tệp ở cuối, ví dụ `test_goi`.

Tài liệu khác: [thiết kế hệ thống](he-thong.md), [kết quả test và lỗi đã biết](bao-cao-test.md), [việc sau](viec-sau.md).
