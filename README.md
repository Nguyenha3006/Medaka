# Medaka

Medaka helps the people who run competitions and grant programmes check applications. It finds what is missing and where the files of one application disagree, prepares the judges, combines their scores, drafts the letters, and follows the selected projects until the last payment. Every alert points to the file and page it came from.

Medaka never rejects an application, gives a score, sends a letter or moves money. People make those decisions.

![Review screen: the slides say 1,240 pupils and the proposal says 860, with both source pages open beside the list of alerts](images/review.png)

**This is a prototype. Do not use it with real applicants yet.** It runs on one computer and has never been used in a real round. Its accuracy has only been measured on made-up applications ([results](#what-works-today)). An AI agent that took no part in the coding was asked only to look for faults. Its first report listed 28. On rechecking the fixes it found 21 closed, 7 partly closed and 8 new faults, two of them serious. Two more rechecks on 29 December found five serious and eight medium faults in all, which were fixed the same day. The last four fixes were tested with that agent's own cases, but the agent has not looked at them again. This is not a review by people, and no outside security audit has been done.

Contents: [How it works](#how-it-works), [What works today](#what-works-today), [Where your data goes](#where-your-data-goes), [Install and run](#install-and-run), [Try the sample applications](#try-the-sample-applications), [Add an AI key](#add-an-ai-key), [Receive applications automatically](#receive-applications-automatically), [Open a new round](#open-a-new-round), [Back up and restore](#back-up-and-restore), [Write a rulebook by hand](#write-a-rulebook-by-hand), [Common problems](#common-problems), [For developers](#for-developers), [Licence](#licence).

## How it works

![Ten steps: intake, check, find issues, review, prepare, assign, combine scores, decide, notify and track](images/workflow.png)

One orchestrator runs seven branches in a fixed order. The branches share one evidence ledger that only grows: a correction is a new record and the old one stays.

- **AI reads and drafts. Code compares and calculates.** Eligibility, sums, dates and scores are never left to AI.
- **A line counts as evidence only if its exact quote is found in the file.**
- **When two figures clash, Medaka shows both** and asks the team. It never picks one.
- **Each programme has its own rulebook.** The organiser approves it before the round opens, and it stays locked until the round ends.

![Architecture: four ways in, a rulebook, an orchestrator, seven branches, an evidence ledger and one door to AI](images/architecture.png)

The full design, with the research behind it, is in [system-design.md](system-design.md).

## What works today

| Part | Status |
|---|---|
| Collect applications from a web page, a mailbox, a folder or an upload | Works. The mailbox was tested with a stand-in mail server |
| Check completeness, format, eligibility and conflicts of interest | Works |
| Find missing, repeated and clashing data | Works. Figures far from the rest of the round are marked once at least five applications give that figure |
| One-page brief and evaluation pack | Works. Every number is checked against the ledger |
| Assign judges | Works. One confirmation covers the whole round; people with a possible link to a team are never suggested |
| Combine scores and flag large gaps | Works. Judges score on screen or in Excel |
| Letters and to-do lists | Works. Letters can be approved in English, Hong Kong Traditional Chinese or Vietnamese |
| Progress reports, milestones and payments | Works. Amounts, dates and invoice numbers on receipts are compared with the claim. Receipts that are only a picture go to a person |
| Images, scans and video | Partly. Images, scans and subtitle files (`.srt`, `.vtt`) are read. The picture in a video is not watched |
| Accounts, passwords and roles | Works. Six roles; the ledger records the signed-in person |

Measured on five made-up applications with 129 fields and 15 planted contradictions, using Gemini 3.5 Flash-Lite:

| | First run, rules locked | Same files after fixes |
|---|---|---|
| Fields read correctly | 121 of 129 | 127 of 129 |
| Planted contradictions found | 14 of 15 | 15 of 15 |
| Alerts outside the answer key | 27 | 7 |

The second column is an upper limit, because the rules were fixed after seeing these files.

**Real applications: not proven yet.** Before AI reading was added, an early version that used rules only was run on four real past competition applications. It found 0 of 32 issues. That is why AI now reads every file. The answer key for that test was drafted with AI help and has not been checked by a second person. The version with AI has not been measured on real applications, and no real application is in this repository.

## Where your data goes

- Applications, scores and decisions stay on your computer. They are still there after you close Medaka.
- Medaka only opens on `127.0.0.1`. Other computers on the network cannot reach it.
- **With an AI key, the text of the applications you submit is sent to that AI provider,** and so are the questions you ask in the Application room. Emails, phone numbers, ID card numbers and people's names are replaced with labels such as `[person_1]` first, and put back when the answer returns. The masking works from surname lists, titles and member lists, so some names still slip through. In a blind test on 29 December 2026, written by an AI agent that had not seen the code, 13 of 75 names were still readable, 4 of them among the 47 full names. Names inside pictures are not masked. Pages that are only an image are sent unmasked. To see what would be sent for a file, run `python branches/ai/mask_names.py <file>`.
- With a free Gemini key, Google may use that content to improve its products. Use a paid key for real applications.
- **Open in Gmail** puts the approved letter and the team's email address into a new message in your own Gmail. Nothing leaves your computer until you choose it, and the team gets nothing until you press Send there.
- Without a key, Medaka sends no application to any AI. The n8n form page does load fonts and icons from the internet.

## Install and run

| | Docker | `start.bat` on Windows |
|---|---|---|
| Install first | [Docker Desktop](https://www.docker.com/products/docker-desktop/) | [Python](https://www.python.org/downloads/) 3.12. Version 3.10 also runs, but its image library has published security holes |
| Disk space | About 3.5 GB | About 300 MB |
| Five sample applications, all steps | Yes | Yes |
| Automatic intake from the web page, mailbox and folder | Yes | Yes |
| Slide pictures for new applications, old Office files (`.doc`, `.ppt`, `.xls`) | Yes | Needs [LibreOffice](https://www.libreoffice.org/download/) |
| n8n flow that reminds you of each step | Yes | [Install n8n as well](#use-n8n-without-docker) |

Use `start.bat` for a quick look. Use Docker to get every part.

Type every command on this page in PowerShell, in the `medaka` folder. Get the source code first:

```powershell
git clone https://github.com/Nguyenha3006/Medaka medaka
cd medaka
```

### Option 1: Docker

Open Docker Desktop, wait until it says it is running, then type:

```powershell
docker compose up --build -d
```

The first run downloads a lot and can take 15 minutes or more on a slow connection. If it stops halfway, run the same command again; finished parts are kept. Then open:

| Address | What it is for |
|---|---|
| http://127.0.0.1:8020/?lang=en | Medaka, for the organiser |
| http://127.0.0.1:8040 | Application page, for applicants |
| http://127.0.0.1:5678/form/medaka-intake | Submit an application through n8n |
| http://127.0.0.1:5678/form/medaka-report | Submit a project report through n8n |

The two n8n forms start later than Medaka, usually by half a minute, and by more than a minute the first time.

To stop, keeping all data:

```powershell
docker compose down
```

Start again with `docker compose up -d`. Do not add `-v` when stopping: `docker compose down -v` deletes every application and decision.

### Option 2: `start.bat`

1. Install Python and tick "Add python.exe to PATH".
2. Double-click `start.bat`. The first run needs the internet and takes a few minutes to install libraries into `.venv`.
3. The browser opens http://127.0.0.1:8020. If that port is busy, Medaka uses 8021. The application page is at http://127.0.0.1:8040. The black window shows both addresses.

To stop, close the black window or press Ctrl+C in it. The setup messages are in English; once Medaka is running, messages in that window are in Vietnamese.

## Try the sample applications

Medaka starts with five made-up applications, B01 to B05. The screens open in Vietnamese. The **VI / EN / 繁** button at the top right switches to English or Hong Kong Traditional Chinese, and http://127.0.0.1:8020/?lang=en opens in English directly. The names below are those of the English screens.

1. On first opening, create the round owner's account with a password of at least 10 characters. To add other people, open **Accounts**, choose a role and give them the one-time code shown. They choose their own password. See [Accounts and roles](#accounts-and-roles).
2. **Round setup:** read the rulebook and choose "Approve rulebook". The application page accepts nothing before this. On the "Judges" tab, choose "Use sample judges".
3. **Review:** open B04. For each alert, look at the source page, then choose "Real issue", "Ask the team" or "False alarm". An alert with figures also has "Not the team's figure", for when the machine picked up someone else's number. When all are answered, go to the "Decide" tab, choose "Pass", give a reason and choose "Record decision". If a clear issue is still open, Medaka asks why you are letting it pass.
4. **Next steps:** choose B04 at the top right, then go through:
   - Step 5: read and approve the evaluation pack.
   - Step 6: choose at least three judges, or go back to **Overview** and confirm the suggestions for the whole round at once. A judge who declared a link to the team cannot be assigned. A judge the machine suspects needs a written reason. A declaration counts as "no link" only when Medaka can read the whole sentence as a clear no; anything else goes to a person.
   - Step 7: judges with an account score on their own screen, and Medaka combines the scores when the last one is in. A judge who ticks "I have a connection with this team" is not counted, and only the organiser can reopen that sheet. That declaration stays when the team sends a new version. A score table from Excel never replaces on-screen scores unless you confirm it, and it cannot bring back the scores of a judge who declared a connection. You can also choose "Use the sample scores", or download a blank score sheet and enter your own.
   - Steps 8 and 9: record the panel's decision, then choose the language of the letter, read it and approve it. A copy in the language of your screen is shown below it for checking. Medaka does not send it: choose **Open in Gmail**, check the message and send it yourself, then mark it as sent. You can also copy the letter into any other mail program.
   - Step 10: submit a progress report with the files in `branches/7-tracking/sample-reports/B04`. The report becomes a new application named `B04-BC1`. Open it in **Review**, answer the alerts and record a decision; step 10 then shows figures.
5. **Application room:** choose B04, then "Start". Three assistants read aloud and walk through each page. They stop at every figure that does not match until you choose "Go on". Ask questions in the panel on the right.
6. **Practice scoring:** choose "Organiser", then "Use the built-in sample". Switch to "Judge", pick a name, read the sample and score it. Only after submitting do you see the reference score, your gap on each criterion and the page behind it.
7. **Payments:** an application marked "Selected" in step 8 appears here. Enter the total, choose "Split from template", adjust amounts and dates, then choose "Approve schedule". After that, choose "Approve payment" for the first payment and "Record as paid" with the voucher number.
8. **Submissions:** three sample emails arrive once the rulebook is approved. `HK018` is on time, so it goes straight into the ledger. `HK019` is 2 hours 13 minutes late and one email has no application number, so both wait for you: choose "Review and decide", give a reason, then accept or decline.
9. **Submit as an applicant:** open http://127.0.0.1:8040, drop in the two files from `mau/moi/ho-so/B02` and submit. A few seconds later the application appears in Submissions as `WEB-001`. Without an AI key, `B01` to `B05` and `HK018` use saved AI answers, and any other file gets code checks only. Submitting a sample again adds a repeated-email alert, which is correct.
10. **Whole round:** compare applications side by side by number, with no ranking. You can print a round report and download an Excel table here.

### Accounts and roles

| Role | Can do |
|---|---|
| Round owner | Everything, including the rulebook and accounts |
| Reviewer | Review alerts, decide "Pass" or "Ask the team", approve the pack and assign judges |
| Panel | Record the panel's decision and approve letters |
| Judge | Open only assigned applications, score them and see only their own scores |
| Payments | Set the payment schedule and approve or hold payments |
| View only | Read, change nothing |

- The name in the ledger comes from the signed-in account, not from what the browser sends.
- Five wrong passwords lock that name for 15 minutes on every unknown browser. A browser that has signed in to the account before has its own allowance, so a stranger who keeps guessing cannot lock you out. On a browser you have never used, wait 15 minutes or issue a new code. A session ends after 12 idle hours or 7 days.
- Passwords are stored only as salted scrypt hashes in `du-lieu/tai-khoan.db`.
- If the round owner forgets the password, run `python server/accounts.py cap-lai <login name>` on this computer. It prints a one-time code.
- n8n uses a machine key in `du-lieu/khoa-may.txt`. It can read progress and ask for AI drafts, but cannot approve anything.
- Someone with full access to this computer can still open the database files directly.

### Languages

The screens are translated in the browser from a built-in dictionary, with no AI call. Text written by AI is written in all three languages in one call. Code compares every number with the Vietnamese sentence and drops a translation whose numbers differ. The applicants' own words, notes typed by people and downloaded Excel files stay in their original language.

### Application room

It opens only for applications that a person has marked "Pass". The scenes are built from the ledger without AI. The assistants only say what the application says and on which page. They decline questions about scores, quality or other teams.

- **Without an AI key,** Medaka searches the ledger and the text of the application and returns the matching line with its file and page. Nothing is sent out. The question must use words close to those in the application, in the same language.
- **With an AI key,** your question and the text of that application go to the provider you chose, with names, emails and phone numbers masked. An answer without a matching quote, with a wrong number or with praise is dropped. If AI fails, Medaka falls back to the search above.
- **Where the files disagree,** the answer always gives both figures and both pages.
- **People see only their own questions,** so judges can score independently.
- **The voice** is the one built into Windows. If there is none for the chosen language, only the text is shown.

### Practice scoring

Judges try a sample before scoring real applications. No AI is used; the machine only subtracts two numbers.

- **People set the reference score.** Each one needs a reason, and may carry a page and quote. A judge can object to it, and the organiser sees the note.
- **The built-in sample is made up,** with reference scores set by the maker of Medaka. For a real round, use a PDF from an earlier season, with the team's consent and names removed. Medaka refuses files from the current round.
- **Each judge scores once,** because the reference is shown afterwards. Changing the sample resets everyone.
- **"Require practice before real scores are accepted"** is on by default. Step 7 then waits until the assigned judges have practised.
- **A large gap** uses the same limit as real scoring. Medaka does not adjust real scores, remove judges or mention gaps in letters.
- Judges can open only their own practice result. The organiser sees everyone's.

### Payments

Each payment is tied to a report. No AI is used; dates and amounts are calculated by code.

- **A person sets the schedule.** If the rulebook has no payment steps, Medaka suggests a general template of 10, 45 and 45 percent and says so. Nothing counts until a person approves it.
- **Reminders** for reports that are due, overdue or waiting for review appear at the top of the list. Reminder letters are drafted for a person to edit, approve and send.
- **The next payment waits** until the previous one is approved and its report is accepted. A written reason does not bypass a missing report. Holding a payment needs a reason.
- **Medaka does not move money.** "Record as paid" only stores the date and voucher number of the bank transfer.
- Corrections keep the old version in the log with the name and time.
- Only the round owner and people with the Payments role can approve or hold a payment.
- **Receipts are compared with the claim.** Medaka flags an amount that is not on the receipt, matches only one line instead of the total, or is in another currency. It also flags a date more than 31 days away, several rows that add up to more than one receipt, and a receipt used twice, also across projects: the same file, or the same seller and invoice number even when the amount was changed. Two shops that both have an invoice number 45 are not a match. Amounts written only in words are read in Vietnamese and Chinese, not in English. A person decides what each alert means.

### Let AI draft

In Next steps, step 5 has a button for an AI summary and step 9 has one for rewriting the letter. They appear only while the document is not approved. The template version always works without them. Without a key, `B01` to `B05` can use saved answers, and the screen says so. The saved letter fits only if every alert was marked Real issue or Ask the team, no issue was added and the panel left no feedback.

Two tasks still use the old screen at http://127.0.0.1:8020/quy-trinh: asking AI to read a progress report (needs a key) and downloading the tracking template. Both screens share one ledger.

## Add an AI key

Medaka can call 12 places. **You need only one key.**

1. Copy `.env.example` to `.env`:

   ```powershell
   copy .env.example .env
   ```

2. Put the key on the line of your provider:

   | Provider | Key line | `MEDAKA_AI=` | Get a key at |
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
   | SCNet | `SCNET_API_KEY` | `scnet` | https://www.scnet.ai, under MaaS, API Key |
   | Ollama, on your own computer | no key; fill in `OLLAMA_MODEL` | `ollama` | https://ollama.com/download |
   | Any other place that works like the OpenAI API | `RIENG_API_KEY`, `RIENG_BASE_URL`, `RIENG_MODEL` | `rieng` | your provider |

3. With one key, `MEDAKA_AI` can stay empty. With several keys you must name one; Medaka does not choose for you.
4. Test the key. This sends one "Hello", no application, and never prints the key:

   ```powershell
   .venv\Scripts\python.exe branches\ai\call_ai.py
   ```

5. Reopen Medaka. With Docker, run `docker compose up --build -d` again.

Before you choose:

- **Keys live only in `.env`,** which is never uploaded to GitHub. There is no key box on the web page, so a key never passes through the browser. Do not send `.env` to anyone.
- **Applications go only to the provider you chose.** The screens and the application page show its name. With Ollama, applications do not leave the computer.
- If the provider fails, Medaka reports the error. It never sends the application to another company.
- Choose the provider before you open for applications. Changing it later makes what applicants read on the page untrue.
- The model must be able to read images. Change the model with the `..._MODEL` lines in `.env`, or per task in `config/ai-models.json`.
- ChatGPT Plus does not include an API key. SCNet keys that start with `sk-tp-` do not work here.
- Google does not offer Gemini keys in Hong Kong ([available regions](https://aistudio.google.com/docs/available-regions?hl=en)).
- The default Claude model keeps content for 30 days.
- All measured results come from Gemini. The other providers were tested with stand-in answers only.

The saved AI answers for the samples are in `mau/demo/ai-answers.json`. They were written by Gemini and are used only when there is no key. If you change the AI instructions or the samples, save them again with `.venv\Scripts\python.exe mau\save_ai_answers.py`. That needs a Gemini key, sends five made-up applications to Google and takes about six minutes with a free key.

## Receive applications automatically

You prepare two things in Round setup: the **rulebook** and the **list of judges**. Once the rulebook is approved, applications arrive by themselves in three ways and appear in **Submissions**:

| Way in | What the applicant does | What you do |
|---|---|---|
| Application page | Enters an email, drops files, gets a receipt with a number and a time | Share the link |
| Mailbox | Sends an email with attachments | Fill in the account in `.env` once |
| `hop-nhan` folder | Nothing | Save emails (`.eml`) or archives (`.zip`) into the folder shown in Submissions |

**On time or late** is decided by code, not by AI. The deadline is the date in the rulebook plus a closing time and time zone. If the rulebook has no time, Medaka uses 23:59, and you see and approve that in Round setup. The last minute still counts as on time.

| Sorted as | What happens next |
|---|---|
| On time and clear | Goes into the ledger and is checked |
| Late | Files are kept, not checked and not sent to AI. A person accepts or declines, with a reason |
| Needs a person | No application number, a broken file, a number used by someone else, a decision already made, or an uncertain sending time |

A new submission before the deadline replaces the earlier one. After the deadline, the earlier one stays and the new one waits for a person. During an extra round, the extra deadline applies. To resubmit on the page, applicants need the code on their receipt, so nobody else can overwrite their files.

**Connect a mailbox.** Fill in the `MEDAKA_THU_…` lines in `.env` and reopen Medaka. For Gmail use an [app password](https://myaccount.google.com/apppasswords), not your normal password. Medaka reads emails with attachments once a minute. It does not delete, send or mark anything as read. A separate mailbox for the round is best.

**Let applicants in from outside.** The application page opens only on the computer that runs Medaka. To accept applications over the internet, put Medaka on the organiser's server and expose only port 8040 through HTTPS. **Do not expose port 8020:** the organiser's screens have passwords, but they have only been tested on one computer, without HTTPS.

If an AI key is set, on-time applications are sent to that provider as soon as they enter the ledger. The application page tells applicants this before they agree.

## Open a new round

Each round has its own ledger. Earlier rounds stay as they are.

1. In **Round setup**, choose "Download Excel template". It is filled in with the current rulebook; edit it to match your rules. Templates follow the screen language: English, Traditional Chinese or Vietnamese. Medaka reads back all three.
   - For a start-up fund, choose "Start-up fund template", which already has three payments (sheet `Payments`) and two reports (sheet `Report periods`). It is an invented example, not the rules of any fund.
   - For a Hong Kong university fund, choose "HKUST template" or "CUHK template". They were drafted from the public TSSSU rules, and neither university has reviewed them. Cells the rules do not cover are left blank for you to fill in.
2. Choose "Upload rulebook". If something is wrong, the screen names the sheet and row. If it is right, it shows what the machine understood so you can compare it with your rules.
3. Choose "Open a new round with this rulebook". Medaka restarts in a few seconds.
4. Read the rulebook again and approve it, load the judges from Excel, then share the application page.

To go back, choose "Switch to this round" in the same place. If you started with `start.bat --n8n`, close and reopen Medaka yourself.

You can also use `.env`: `MEDAKA_CHUONG_TRINH` is the programme code and `MEDAKA_TEN_SO` is the ledger name. A ledger name that starts with `demo` contains the samples; any other name starts empty. A round chosen on screen takes priority over `.env`.

## Back up and restore

Each backup is a separate folder beside `medaka`, named with the date and time.

**Back up with `start.bat`.** Close the Medaka window, then type:

```powershell
Copy-Item -Recurse du-lieu "../medaka-sao-luu-$(Get-Date -Format yyyyMMdd-HHmm)"
```

**Back up with Docker:**

```powershell
docker compose stop
docker compose cp medaka:/du-lieu "../medaka-sao-luu-$(Get-Date -Format yyyyMMdd-HHmm)"
docker compose start
```

**Restore.** Replace `20270115-0930` with the date and time of your backup. With `start.bat`, close the Medaka window, then type:

```powershell
.venv\Scripts\python.exe server\restore.py ..\medaka-sao-luu-20270115-0930
```

With Docker:

```powershell
docker compose down
docker compose run --rm --no-deps -v "../medaka-sao-luu-20270115-0930:/sao-luu:ro" medaka python server/restore.py /sao-luu
docker compose up -d
```

The current ledger is not deleted. It is renamed, for example to `vong-1-truoc-0115-093000`. To see it again, put that name in `MEDAKA_TEN_SO`. Rulebooks uploaded on screen are restored too.

## Write a rulebook by hand

The Excel template in [Open a new round](#open-a-new-round) is the easiest way. This section is for people who want every option. A finished `.json` file can also be uploaded with the same button; you can then skip steps 3 and 4.

Each programme is one rule file, so a new programme needs no code change. Included are `hk-agents` (Hong Kong AI Agents Challenge) and two invented examples, `sample-fund` and `startup-fund`; the second has payments.

**Step 1. Copy the sample.** The file name is the programme code: lower-case letters without accents, digits and hyphens.

```powershell
copy config\programmes\sample-fund.json config\programmes\my-fund.json
```

**Step 2. Edit it to match your rules.** Every rule needs `nguon`: the section of your rules it comes from.

| Field | What to write |
|---|---|
| `id`, `ten` | The code, same as the file name, and the programme name |
| `ke_thua` | Keep `"nen"` |
| `cai_dat` | Can be `{}`. If your rules already answer something listed under "Ask early", write it here so Medaka stops asking: `nop_tre` (late files), `diem_san` (minimum score) or `khieu_nai` (appeals) |
| `dieu_kien` | Eligibility rules. See the table below |
| `phan_bat_buoc` | Sections the slides must have. `cach_goi` lists the titles teams use for them |
| `slide_khac` | Other common slide titles, so Medaka does not flag them as unknown |
| `nhan_video` | Words teams write next to the demo video link |
| `tieu_chi` | Scoring criteria. The `diem` values must add up to exactly 100 |
| `moc` | Dates, written like `2027-03-31` |
| `muc` › `nhan-ho-so` | Closing time `gio_nop`, time zone `mui_gio`, and `moc_nop`, the name of the date that is the deadline. Without it, Medaka looks for a date named "hạn nộp" |
| `muc` › `van-hanh` | Number and length of extra rounds, and whether AI may read image pages |
| `muc` › `cham-diem` | Minimum number of judges and the gap that needs discussion. `cach_gop` only accepts `"trung bình"` (average). Keep `hieu_chinh_irt` as `false` |
| `muc` › `thong-bao` | Whether teams that are not selected get feedback, and the reply deadlines |
| `muc` › `tieu-chi` | Which evidence goes beside which criterion, in the same number and order as `tieu_chi` |
| `muc` › `lich-tien` | Optional. Currency, amount per project, payments and report periods. Copy it from `startup-fund.json` |

Medaka checks three eligibility fields by itself. You can add others under any name, but every application will then carry an alert asking a person to check.

| `truong` | Meaning | Example |
|---|---|---|
| `so_thanh_vien` | Number of team members | `"so_sanh": "<=", "gia_tri": 4` |
| `co_de_an_ppt` | Has `.pptx` slides | `"so_sanh": "==", "gia_tri": true` |
| `co_video_demo` | Has a demo video link | `"so_sanh": "==", "gia_tri": true` |

`so_sanh` accepts only `<=`, `>=`, `<`, `>`, `==` and `!=`. The `noi_dung` text of a rule is what the team reads in the letter, so change it whenever you change `gia_tri`.

<details>
<summary>The 17 evidence names for <code>muc</code> › <code>tieu-chi</code>; all must be placed</summary>

| Name | Meaning | Name | Meaning |
|---|---|---|---|
| `pain_points` | Problem | `pilot_weeks` | Weeks of pilot |
| `technical_solution` | Solution | `accuracy` | Accuracy |
| `expected_outcomes` | Expected outcomes | `price_per_month` | Price per month |
| `demo_video` | Demo video | `monthly_revenue` | Monthly revenue |
| `budget` | Budget table | `annual_revenue` | Annual revenue |
| `active_users` | Active users | `total_budget` | Total budget |
| `registered_users` | Registered users | `launch_date` | Launch month |
| `classrooms` | Classes using it | `so_thanh_vien` | Number of members |
| `partner_schools` | Partner schools | | |

</details>

**Step 3. Choose the programme and a new ledger name** in `.env`. The ledger name must not start with `demo`.

```
MEDAKA_CHUONG_TRINH=my-fund
MEDAKA_TEN_SO=fund-2027
```

**Step 4. Check the file.** The command tells you what is wrong and where.

With `start.bat`, after running it at least once:

```powershell
.venv\Scripts\python.exe branches\orchestrator\programmes.py my-fund
```

With Docker, rebuild first so the new file is included:

```powershell
docker compose up --build -d
docker compose exec medaka python branches/orchestrator/programmes.py my-fund
```

If it is right, it prints `Chương trình my-fund dùng được` ("this programme can be used") with the number of rules, sections, criteria and dates it found. Compare these with your rules.

**Step 5. Reopen Medaka,** go to Round setup, read the rulebook again and approve it. Rules cannot change in the middle of a round.

### Excel score sheet

In step 7 of **Next steps**, choose "Download a blank score sheet". It follows the screen language. You can also make your own, with sheet and column names in one language only:

| | English | Traditional Chinese | Vietnamese |
|---|---|---|---|
| Sheet with one row per judge | `Scores` | `評分` | `Điểm` |
| Its columns | `Application`, `Judge`, `Related to the team` (`Yes` or `No`), one column per criterion with the exact name in the rulebook, `Total`, then `Comment: <criterion>` | `申請`, `評審`, `與隊伍有關係` (`是` or `否`), criteria, `總分`, `評語：<criterion>` | `Hồ sơ`, `Giám khảo`, `Có quan hệ` (`có` or `không`), criteria, `Tổng`, `Nhận xét: <criterion>` |
| Second row | `Maximum` | `滿分` | `Tối đa` |
| Sheet with the averages | `Summary`: `Application`, `Average` | `總表`: `申請`, `平均分` | `Tổng hợp`: `Hồ sơ`, `Trung bình` |

Every assigned judge needs one row per application. Medaka adds everything up again and does not combine scores while a sum is wrong or a cell is empty.

## Common problems

| What you see | Why, and what to do |
|---|---|
| `Python 3.10 or later was not found` | Python is missing, too old, or "Add python.exe to PATH" was not ticked. Install it again, then run `start.bat` |
| `Installation is not finished` | Usually the connection dropped. Run `start.bat` again; it continues |
| `start.bat` opens on 8021 instead of 8020 | Port 8020 is busy, often because an earlier Medaka window is still open. It works normally |
| Docker says `port is already allocated`, `ports are not available` or `Only one usage of each socket address` | The port is busy, perhaps because `start.bat` is open. Close it, or remove the `#` before `MEDAKA_CONG`, `MEDAKA_CONG_NOP` and `MEDAKA_CONG_N8N` in `.env` and run again. The addresses change accordingly |
| A page says Medaka could not open | The page gives the reason, usually a wrong ledger or programme name in `.env`. Fix it, then run `docker compose up --build -d` |
| Docker says `unhealthy` | Medaka did not start. See the log command below the table |
| Docker cannot reach `docker daemon` or `dockerDesktopLinuxEngine` | Docker Desktop is not running yet |
| The n8n form does not open but Medaka does | n8n starts later. Wait about a minute and reload |
| n8n shows `Problem loading form` or `Problem submitting response`, or Medaka says the rulebook is not approved | Approve the rulebook in Round setup, then submit again |
| "The rulebook differs from the version approved for this round" | Someone edited the rule file during the round. Put the file back, or open a new ledger |
| `Sổ demo chỉ có hồ sơ mẫu của chương trình hk-agents` (the demo ledger only has samples of `hk-agents`) | You changed the programme but the ledger is still `demo`. Set another `MEDAKA_TEN_SO` |
| "This computer has no AI key" | No key in `.env`, or Medaka was not reopened after adding it. Only the samples have saved AI answers |
| "AI has not read this application" | No key, a wrong key, no quota left or the provider is busy. The alerts come only from rule checks, so some may be missing |
| The key is wrong or deleted | It was copied incompletely, placed on the wrong line or is switched off. Test it again as in [Add an AI key](#add-an-ai-key) |
| No quota or credit left | Check limits and billing on the provider's site. For a free Gemini key, wait a few minutes, or until the next day if the daily limit is used up |
| Several keys in `.env` but AI is off | Name one provider in `MEDAKA_AI=` |
| The old screens appear | The folder `web/dist` is missing. Download the source again, or [rebuild the interface](#change-the-interface) |
| A slide shows text but no picture | Wait a moment after submitting. If the page says LibreOffice is missing, install it and reopen Medaka, or use Docker |
| Slide pictures differ a little from PowerPoint | Medaka draws them with LibreOffice and substitute fonts. The text and numbers that are checked come straight from the original file |
| "LibreOffice is needed to read this file type" | It is an old Office file or a Word file that could not be converted. Install LibreOffice and submit again, use Docker, or ask the team for a PDF |
| The application page says it is not open yet | The rulebook is not approved, or its file changed after approval. Go to Round setup |
| "The mail server refused the sign-in or access" | Wrong account, or a normal password instead of an app password. Fix `.env` and reopen Medaka |
| An email saved in `hop-nhan` does not appear | It must end in `.eml` or `.zip` and be in the folder shown in Submissions. If Outlook saves `.msg`, choose another format or submit the attachments directly |
| `sai cú pháp ở dòng …` (syntax error on line …) when adding a programme | A comma or bracket is missing on that line or the one above |
| "The rulebook could not be read, so the screen is paused" | Someone broke the programme file. Applications are safe. Fix the place shown, then reload |
| "The programme file still has parts to fix" | Fix each place listed. The command in [step 4](#write-a-rulebook-by-hand) shows the same list |

To see the latest errors with Docker:

```powershell
docker compose logs medaka api n8n --tail 50
```

## For developers

### Use n8n without Docker

You need [Node.js](https://nodejs.org/) 24 or later and about 1.8 GB of space. Run `start.bat` once, then install n8n into a folder named `medaka-n8n` beside `medaka`. It takes about seven minutes, and many `npm warn deprecated` lines are normal:

```powershell
mkdir ..\medaka-n8n
npm install --prefix ..\medaka-n8n n8n@2.50.20
```

Then open all three parts together:

```powershell
.\start.bat --n8n
```

The addresses are the same as with Docker. The first start can take about three minutes. Ports 8020, 8016 and 5678 must be free. n8n keeps its data in `medaka-n8n\du-lieu`, separate from any other n8n you use.

### Change the interface

The interface source is kept in a separate repository, `medaka-ui-2`, which is **private for now**. You do not need it to run Medaka: the built interface is already here, in `web/dist`. To read or change the source, open an issue here and ask for access.

With access, install [Node.js](https://nodejs.org/) 22 or later, put `medaka-ui-2` beside `medaka` and build:

```powershell
cd ../medaka-ui-2
npm install
npm run gop
```

`npm run gop` still uses the old folder names: it writes to `giao-dien/ban-dung` and `may-chu/tu-dien` inside `medaka`. Move the results into `web/dist` and `server/dictionaries`. In those files, change `chay.bat` to `start.bat` and `quy-khoi-nghiep` to `startup-fund`. After changing text, run `npm run kiem` to list sentences without an English or Hong Kong translation, then add them in `src/dich/`. With `start.bat`, reload the page. With Docker, run `docker compose up --build -d` again.

### Folders

File and folder names are in English. A few keep their original Vietnamese names because the locked files, saved ledgers or answer keys refer to them: `loi` (core), `khuon` (rule templates), `mau` (samples), `du-lieu` (data), `hop-nhan` (inbox) and the files inside the sample applications. Code comments and the names inside the code are also in Vietnamese.

| Folder | What is inside |
|---|---|
| `web/` | Screens. `dist` is the built interface; `public` holds the application page and the older screens |
| `server/` | The server behind the screens |
| `loi/`, `khuon/` | Reading and comparing applications, and the built-in rulebooks. Locked for measurement, please do not edit |
| `branches/` | The seven branches. `orchestrator` and `ai` cover intake, checking and finding issues; `4-` to `7-` are the later steps |
| `config/` | AI models, operating limits, added programmes, Chinese vocabulary and the general payment template |
| `mau/` | Made-up applications and saved AI answers |
| `blind-test/` | Measures accuracy on applications written by other people |
| `n8n/` | The n8n flow |
| `test/` | Automated tests |
| `du-lieu/` | Ledgers and team files, created when Medaka runs and never uploaded to git |

### Run the tests

Run `start.bat` once to create `.venv`. There are 829 tests in three folders. They take about 10 minutes, use no AI key and do not touch your ledger.

```powershell
.venv\Scripts\python.exe -m pip install -r test\requirements.txt
foreach ($d in "khuon", "loi", "test") { Push-Location $d; ..\.venv\Scripts\python.exe -W ignore -m unittest; Pop-Location }
```

The three runs should report 8, 93 and 728 tests. To run one file, go into its folder and add its name, for example `cd test` and then `..\.venv\Scripts\python.exe -W ignore -m unittest test_packaging`.

## Licence

You may read this code and run it to evaluate Medaka. Other uses need permission. See [LICENSE](LICENSE). The libraries Medaka installs keep their own licences.
