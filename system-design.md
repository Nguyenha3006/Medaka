# Medaka: system design, seven branches

Version 4, 25 December 2026, revised after testing.

![System diagram](system-diagram.png)

## 1. Principles

1. **One orchestrator, one shared ledger, one rulebook per programme.** The branches exchange information through the application ledger, so everything can be traced to its source. A new programme needs a new rulebook, not new code.
2. **AI reads and writes, code calculates and compares.** Branches 1, 3, 4, 6 and 7 use AI to understand text or write drafts. Conditions, number comparisons, scores and dates are handled by code.
3. **People keep the decisions.** Medaka does not reject applications, does not settle scores, does not send letters and does not release money.

There are two flows. They share the first three steps, then split at the step where a person reviews the issues:

- **New application:** 1 → (2 and 3 in parallel) → a person reviews the issues → 4 → assignment → judges score → 5 → the panel decides → 6 → 7 if selected.
- **Report after selection:** 1 → (2 and 3 in parallel) → a person reviews the issues → 7. It never goes back to the judges.

Code decides the document type on receipt, from the project code and the form that was submitted, not from the content of the file. The person reviewing the issues can correct it if it was wrong.

**Four routes at the review step** (the orchestrator waits for both 2 and 3 to finish):

| Route | When | Where it goes |
|---|---|---|
| Pass | New application that meets the conditions | Branch 4 |
| Ask for more | Something is missing or unclear, and there is still time and a turn left | A person sends the request, the team submits a new version, back to branch 1 |
| Not eligible or too late | Conditions not met, past the deadline, or no turns left | A person decides and records the reason, then branch 6 informs the team |
| Report after selection | The report or receipts have been reviewed | Branch 7 |

The number of turns and the time allowed for additions are in the rulebook. When turns or time run out, the system only reminds the person who decides. It does not reject anything itself.

| Step | Method | What AI does | What code does |
|---|---|---|---|
| Orchestrator | Code | | Order, deadlines, waiting for approval |
| 1 Intake | AI + code | Reads text and images, proposes evidence | Opens files, finds pages without text, checks that quotes are verbatim |
| 2 Check | Code | | Compares with the rulebook |
| 3 Find issues | AI + code | Re-reads doubtful places, points out calculations to check | Compares numbers across one team's files, recalculates, finds duplicates |
| 4 Prepare | AI + code | Drafts the one-page summary | Drops sentences without evidence |
| Assignment | Code suggests, a person decides | | Compares interest declarations and expertise |
| 5 Combine scores | Code | | Checks the score table, weights and score gaps |
| 6 Notify | AI + code | Drafts letters | Checks sources, stops judge names from leaking |
| 7 Track | AI + code | Reads progress reports | Deadlines, money, milestones |

This is the design. All seven branches have code and run, but they have only been measured on synthetic applications. Only the first version, which used rules alone, was tried on 4 real applications. The results are under Branch 3. AI can read pages that contain only images, but not video yet. For what runs for real and what does not, see “What works today” in the [README](README.md#what-works-today).

Why these choices:

- A study of 260 configurations found that multiple agents beat a single agent by up to 80.8% on work that can be split, but fell up to 70% behind on work that must be done in sequence. Architectures without a central check let errors spread more. [1]
- A shared blackboard design scored 13–57% higher than other approaches when searching for data across many large files. [2] Medaka only borrows the idea of the shared board. In that paper the agents pick up work themselves, while here the orchestrator assigns work in a fixed order so that it is easy to check.
- An analysis of more than 1,600 runs put the failures of multi-agent systems into three groups: system design, agents misunderstanding each other, and checking of results. [3] So each branch has its own input, output and checks.

## 2. Programme rulebook and application ledger

### Programme rulebook

It has 3 layers: common base, programme, customer. A lower layer can only tighten the rules, never loosen them. Every rule has a source in the published guidelines. The organiser approves the rules before the round opens, and they do not change during the round.

| Branch | What it reads from the rulebook |
|---|---|
| 2 Check | Required documents, formats, conditions, rules on declaring interests |
| Person reviewing issues | How many times a team may add information, and within how many days |
| 3 Find issues | Which sections an application must contain |
| 4 Prepare | Rubric, template of the one-page summary |
| 5 Combine scores | Weights, how to combine, minimum score, the gap that must be discussed again |
| 6 Notify | What teams may be told, time limit for appeals |
| 7 Track | Milestones, reporting schedule, conditions for releasing money |

This part already runs with the templates for HKUST, CUHK, ITC and the competition. Rules are entered by hand for now. Having AI read the guidelines and propose rules is not built.

### Permissions in the application ledger

| Who | May write | May not |
|---|---|---|
| 1 Intake | Files, evidence | Change an old version |
| 2, 3 | Findings, questions | Change evidence, choose which number is right |
| 4 Prepare | Summary | Read scores |
| Person reviewing issues | Route, reason | Change the original findings |
| Assignment | Assigned judges, result of the interest check | Assign someone who declared a relationship with the team; assign someone the system suspects is related without recording a reason |
| Judge | Their own scores and comments | See other judges' scores before submitting their own |
| 5 Combine scores | Combined result, errors in the score table, warnings | Change original scores, correct the organiser's score table |
| Panel | Decision, reason | |
| 6 Notify | Draft letters | Read judge names linked to scores, send letters |
| 7 Track | Progress, warnings, reminder letters | Approve schedules, approve payments, transfer money |
| Fund manager | Schedule, each payment approval, holds, transfers made | Approve while the previous payment is not approved or a report is missing; hold a payment without recording a reason |

The ledger only adds entries, never overwrites them, and logs who wrote what and when. The storage layer enforces the permissions. They do not depend on instructions in a prompt. When new evidence arrives, results based on the old evidence are marked "needs a re-run".

**Built** (`loi/so_cai.py`, SQLite) for branches 1, 2, 3 and the person reviewing issues:

| Table | Who writes | What it holds |
|---|---|---|
| `tep` (files) | Branch 1 | Every file of every version of an application, its SHA-256 hash, the extracted text |
| `bang_chung` (evidence) | Branch 1 | Field, value, file, page, quote, status, including "not found" rows |
| `phat_hien` (findings) | Branches 2, 3 | Branch 2: conditions and missing parts. Branch 3: the types of issue |
| `quyet_dinh` (decisions) | People | Who, when, one of the 4 routes, reason |
| `lan_chay` (runs) | Branches 1, 2, 3 | Time, model, prompt and rulebook version, error if any |
| `nguon_phat_hien` (finding sources) | Branches 2, 3 | Which finding rests on which evidence |

Limits: triggers cannot stop someone who opens the database file directly and removes the triggers or deletes the file. The name of the person who decided comes from the signed-in account (`server/accounts.py`, `server/access_guard.py`), not from a name sent by the browser. There are six roles: round owner, reviewer, panel, judge, fund holder, read only. It has not been tried on PostgreSQL. The tables for branches 4 to 7 are not in this core file; each of those branches keeps its own ledger under `branches/`.

### Safety

**File content is data, never instructions.** Hidden text is flagged and not sent to AI. The AI that reads applications has no permission to send letters, change scores or change the rulebook, so an instruction hidden in a file cannot trigger anything. Emails, phone numbers, ID numbers and personal names are replaced with labels before text goes to AI, and put back when the answer returns (`branches/ai/mask_names.py`). Names are found from surnames, titles and the member list, so an unusual name can still slip through. Pages that contain only images are sent as they are.

**AI providers (updated 28 December 2026):** 12 choices: Gemini, OpenAI, Anthropic, DeepSeek, Qwen, Kimi, GLM, Grok, OpenRouter, SCNet, Ollama on your own machine, or a private service with the same interface as OpenAI. One is used at a time, chosen with `MEDAKA_AI` in `.env`. If there are several keys and no choice, none is called. Keys are read only from `.env` and sent only to the address of that provider. If the chosen provider fails, Medaka reports the error and does not send the application to another one. The screens and the applicant portal name the provider that receives the data. Some providers promise JSON but not the right structure, so code checks the structure before using it.

## 3. How the branches help each other

| Branch that needs help | Who it asks | Example |
|---|---|---|
| 3 Find issues | 1 Intake | "Read slide 4 again: is this number 500 or 50?" |
| Assignment | 2 Check | "Is this judge connected to the team?" |
| 4 Prepare | 2 and 3 | Takes the open doubts and puts them in the one-page summary |
| 5 Combine scores | 3 and 4 | "Two judges differ a lot on this criterion. What is the related evidence?" |
| 6 Notify | 3 and 5 | Takes the weak points confirmed by the panel to write the feedback |
| 7 Track | 1 and 2 | Reads the progress report and compares it with the promises in the original application |

**Number of members:** AI takes the number only when a file states it clearly (`so_thanh_vien`) and copies each name (`danh_sach_thanh_vien`). Code counts the names. If they differ, branch 3 raises a flag. Branch 2 checks the rule against every number that could be right, and only asks when the results differ or when no file states a number.

**The same email in two teams:** when a team submits or edits an application, branch 3 checks the related team again and records a new run, so both teams carry the flag. If the other team already has a decision, its sheet says "re-checked after the decision".

**Tables in PDF:** each row of a ruled table becomes its own line and remembers which table it belongs to. A row without a date or currency takes it from the table header or, for the currency, from the sentence just above the table ("Unit: million VND"). If splitting the table loses text, reading falls back to the whole page. Code adds up a money table that has a total row at the end. It does not add up tables with cells that are not numbers or with subtotals. Tables without ruled lines are not recognised yet.

**Required sections and video:** the Vietnamese and English names of sections are in the rulebook (`khuon/`). A lower layer can add names but not remove them. Branch 2 says "missing" only when it recognises every other slide. If some slides have unfamiliar titles, it combines them into one question. A video link is accepted when it is written on the same line as its label, on the line below, or attached to text in a PPTX. When video is mentioned but no link is found, the system points to the page for a person to open and does not claim that the link is missing. Numbers that differ but sit on the same page may come from a comparison table or an example: they are still reported, but as a question for the team, not as a clear error.

**Chinese:** `loi/` finds numbers by spaces, so it cannot read text written without spaces, such as "共有4人". `branches/orchestrator/chinese_text.py` extends the functions of `loi/` when it loads, without changing `loi/`. Sentences without Chinese characters follow the original path. The terms are in `config/chinese-terms.json`. `branches/orchestrator/split_lines.py` splits sentences at 。 and rejoins sentences that a PDF broke across lines.

**Excel budgets:** `branches/orchestrator/read_budget.py` records the column and value of each cell on submission, finds the amount column, the total row, parent and child items, then adds them up again. The older table type (sheet `Budget`, row `Total`) is still calculated by `loi/`. If a table can be read in several ways and one of them adds up, nothing is reported.

**Headings that run into the next line:** a PDF does not say where a heading ends, so "Expected outcomes" right above a sentence about price made the system treat the price as a projection. `split_lines.py` recognises headings by font size and bold type. Prices and headcounts under such a heading still count as actual numbers. Other numbers count only when the sentence itself says they have been achieved.

**Money:** VND amounts that match their quote are compared in the same way as HKD. Two different currencies lead to a question. Nothing is converted automatically.

**When two numbers in an application differ**, no branch may choose the right one. Branch 3 raises a flag, branch 2 records "needs a question" for the condition that uses the number, and the reviewer sends the question to the team. Branches 2 and 3 run at the same time, so they do not ask each other. The orchestrator joins the results after both finish.

Limits: at most **two rounds** for each question. If it is still unclear, it goes to a person. Every branch has a time limit. If a branch fails, the record says "not checked", never "passed".

## 4. Each branch: evidence and method

### Branch 1. Intake
- **References:** OmniDocBench is a widely cited benchmark for reading documents. [4] The PaddleOCR team's table lists error scores: Docling 2.14 at 0.749, MinerU2.5 at 0.143, PaddleOCR-VL at 0.115 (lower is better). [5] The authors of PaddleOCR-VL published these numbers themselves, and the Docling version is old. PureDocBench shows that the best model reaches only 79.69/100, and real photos lower the score by 11.61 points on average. [6]
- **Choice:** keep the existing readers for PDF, PPTX and XLSX files that contain text. **Reading images is part of the first version:** a slide can be all images, and ordinary reading gets no text from it. The plan was to try PaddleOCR and Docling on the same 20 pages, then choose. Evidence taken from an image is marked "read from image" with its page number, because it is more error-prone than existing text. Before such a number is used to report an issue, a person must compare it with the original image. AI builds evidence from the text it reads, and quotes must be verbatim.
- **Input:** PDF, PPTX and XLSX files with text can be read. For pages with only images, AI reads the image; this can be turned off in `config/operations.json`. Video comes later, because speech has to be turned into text with timestamps. A file that cannot be read yet is marked "not read" and needs a person.
- **After selection:** periodic reports and payment receipts also go through branch 1, and branch 7 uses them.
- **Channels:** an applicant portal, a mailbox (read only) and the `hop-nhan` inbox folder. All three feed one queue. Code compares the arrival time with the deadline in the rulebook and sorts into three groups. On time: it enters the ledger and runs branches 1 to 3. Late or unclear: it stops, nothing is sent to AI, and a person accepts it or declines it with a reason. The system never rejects an entry itself. Arrival time is taken in order of trust: the portal's clock, the time the mail server received it, and only then the time written by the sender.

### Branch 2. Eligibility check
- **References:** in a trial on 959 real proposals in India, a system based on a language model kept only 45.82% of the proposals the panel had chosen, while a keyword method kept 78.95%. [7]
- **Choice:** rules in code, using the 3-layer template that already exists. AI may not reject an application. The only results are: pass, needs a person's decision, needs a question.
- **Conflicts of interest, twice:** step 2 only checks the team's declaration, because the list of judges may not exist yet. At assignment, the name, email, organisation and declaration of each judge are compared with the team. If a judge is replaced, the check runs again. We found no study that measured this on its own, so it only makes suggestions for a person to confirm.

### Branch 3. Find issues
- **References:** the best model in the FIND paper found 64% of the inconsistencies planted by experts. [8] For grant proposals, reading **section by section** was clearly better than reading everything at once. A "panel of AI roles" cost more and was no better than the basic method. That paper used only 6 proposals. [9]
- **Choice:** read section by section, write to the ledger, then compare with code. No AI panel. There are three passes:
  1. **Within one file:** the same measure is stated differently in two places.
  2. **Between the proposal and the slides of the same team:** matched by measure, unit and date. Example from the synthetic application B04: the proposal says the trial lasted 10 weeks, the slides say 12.
  3. **Recalculation:** AI points out the calculation and its quoted inputs, code calculates. This covers money totals, percentage totals, multi-year growth, price times quantity, and total duration.
- **Two result levels:** "clearly wrong" when the two places cannot both be true, "ask" when an explanation is still possible. Anything that needs outside research is marked "outside the application", and Medaka draws no conclusion.
- **Measured in Medaka:** the rules found 18/20 issues in applications we wrote ourselves, but read only 2/12 unusually worded sentences correctly. On 4 real applications, the rules found 0/32 places (the answer key was made by Claude, and no second person has confirmed it). That is why the AI reading step is required. On synthetic applications, rules plus AI found 20/20 issues and 12/12 unusual sentences. The version with AI has not been measured on real applications. The competition proposal and the README report the same results.

### Branch 4. Prepare for the panel
- **References:** in ALCE, on the ELI5 set, even the best model of the time lacked complete sources in 50% of cases. [10] For matching reviewers, TF-IDF on the full text did as well as deep learning methods, but every algorithm made quite a few mistakes. [11]
- **Choice:** a one-page summary with a fixed template, where every sentence must be tied to an evidence ID. Sentences without one are dropped. Judges are suggested with TF-IDF, and a person decides.
- **Application room (added 27 December 2026):** three assistants walk the judge through the original pages. Code builds the scenes from the ledger: it stops at every mismatch, puts the two pages side by side and circles the exact numbers. AI answers questions with the original sentence attached, code checks that the sentence is really on the page, and a second AI compares the two. An answer that fails is dropped. Without an AI key, code searches the ledger. It gives no scores, no opinions and no comparison between teams.

### Branch 5. Combine scores
- **References:** 43 reviewers who scored the same 25 NIH proposals showed low agreement. [12] Many-facet Rasch has been used to compare 10 AI models with human raters. [13]
- **Choice, first version:** the official score follows the published weights. For each application and criterion, Medaka calculates the **gap** between the highest and the lowest score, and adds the standard deviation when there are 3 or more judges. If the gap passes the limit in the rulebook, the application goes to the panel with the evidence.
- **Practice scoring (added 27 December 2026):** a judge scores a sample application and sees the reference scores, the difference for each criterion and the pages behind it only after submitting. People set the reference scores and give reasons. The system only subtracts two numbers, using the same limit as the combining step. The organiser chooses whether judges must practise before their real scores are accepted. The difference never changes a real score, excludes no one, and does not appear in letters or reports.
- **Checking the score table before combining:** code recalculates from each judge's scores and compares the result with the totals and ranks in the table. It catches four types of error: a formula that points to the wrong column or row, an empty sheet, a score above the maximum, and criteria or weights that differ from the guidelines. If there is an error, combining stops and the organiser is told. Nothing is corrected automatically.
- **Why it is needed:** score tables are usually made in Excel. One formula cell pointing to the wrong column is enough to change a team's score and rank without anyone noticing.
- **Rasch (IRT), later:** off by default. It is turned on only when the customer agrees, the judges have scored applications in common, and there is enough data. The suggested starting point is 30 applications, still to be checked with real data.
- **What is different:** the gap shows which application needs discussion, but not which judge is strict. In a simulation where 2 of 6 judges scored each application, Rasch helped when strictness varied a lot, and did worse than the average when all judges scored evenly.
- **Known problem:** when one judge is very strict, 24.5% of the simulated runs also warned about someone else by mistake. The planned fix is to compare with the median. It is not built.

### Branch 6. After the decision
- **References:** in a randomised trial with more than 20,000 reviews at ICLR 2025, AI feedback was sent only after passing every check, and 27% of the people who received it revised their review. [14] That feedback was for reviewers, not for unsuccessful teams. Interviews with unsuccessful grant applicants show that feedback helps when it is targeted, actionable and fair. [15]
- **Choice:** AI writes a draft from findings that a person has confirmed. Code checks that it has sources, does not reveal judge names and does not promise a result. A person edits it, then sends it.
- **Sending letters (added 29 December 2026):** Medaka still does not send. After approval, the screen says "Approved, not sent yet" and has a button that opens the user's own Gmail with the team's address, the subject and the approved text filled in. Step 9 is done only when a person marks the letter as sent. If a different version is approved, the mark is removed.

### Branch 7. Project management
- **References:** this branch has the thinnest evidence. One study used a language model to extract causes of delay from 44 weekly reports, but in construction. [16] A US audit in 2025 counted almost 1,000 late final reports at NIH. [17]
- **Choice:** code tracks deadlines, money and milestones. AI reads the reports and compares them with the original promises. There is no prediction of project failure without historical data. Payments always wait for a person's approval.
- **Checking receipts (added 28 December 2026):** code reads the amount, date and invoice number on each receipt, compares them with the spending row in the table, and looks for receipts used twice in one project or across two projects. It tells totals from single rows, discounts, deposits, currencies, and several spending rows that add up to more than one invoice. To find double use it compares both the seller and the invoice number, so two different shops that each have an invoice number 45 are not reported. Amounts written in words can be read in Vietnamese and Chinese, not yet in English. Receipts that contain only an image are opened by a person.
- **On-screen score sheets (added 28 December 2026):** if a judge declares a relationship, the sheet does not count and the judge cannot withdraw the declaration alone. The person who assigns judges reviews it and records a reason. An Excel table does not replace a submitted sheet unless the person who loads it confirms.
- **Schedule and payments (added 27 December 2026):** as soon as an application is selected, a person sets the schedule, and each reporting period unlocks one payment. Code calculates deadlines, reminds in advance and drafts the reminder letters. People approve the schedule, the letters and each payment. Every step records a time and a name. Reason for this choice: the Hong Kong Audit Commission's report of 31 March 2026 on the SIE Fund found that 49% of reports were late, that money had to be held until the reports arrived, and that the dates of the main steps were not recorded. [18]

## 5. Level of interest (looked up on 25 December 2026)

| Source | Citations (OpenAlex) | Hugging Face upvotes |
|---|---:|---:|
| Why multi-agent systems fail [3] | 1,711 | 48 |
| ALCE [10] | 1,533 | 0 |
| OmniDocBench [4] | 374 | 30 |
| Science of scaling agent systems [1] | 343 | 17 |
| Agreement among NIH reviewers [12] | 290 | none |
| ICLR 2025 [14] | 204 | none |
| Shared blackboard [2] | 44 | 0 |
| Reviewer assignment [11] | 36 | 0 |
| Rasch for AI raters [13] | 13 | none |
| FIND [8] | 6 | 0 |
| Reading proposals section by section [9] | 6 | none |
| Screening 959 proposals [7] | 2 | none |

Tools (GitHub stars): n8n 215k, MarkItDown 204k, PaddleOCR 95k, MinerU 86k, Docling 72k, Presidio 12k.

The two papers closest to our problem ([7] and [9]) have few citations because they came out in 2026. The design favours closeness to the problem and treats them as early evidence. We read the abstracts of these papers, not the full text.

## 6. Joining the parts that already existed

This table shows what was available when the joining started. For the current state, see the [README](README.md#what-works-today).

| Existing part | Belongs to | Still missing |
|---|---|---|
| `loi/doc_tep.py`, `loi/so.py`, `loi/ai_doc.py` | Branch 1 | Video, several intake channels (later) |
| `khuon/` | Programme rulebook, branch 2 | AI that proposes rules from the guidelines, conflict of interest check |
| `loi/kiem.py` | Branches 2, 3 | Recalculation beyond the budget table, two result levels, re-reading of sources. Numbers far from the rest of the round are already covered in `branches/orchestrator/round_report.py` |
| `loi/hieu_chinh.py`, `irt/` | Branch 5 | Score table check, score gaps, collected comments; turning Rasch off by default and fixing the false warnings |
| `n8n/medaka.json` | Orchestrator | Runs in real n8n with all 7 branches; not run on a shared server yet |
| `loi/so_cai.py`, `loi/nhanh.py` | Shared application ledger | Trying PostgreSQL. Sign-in and per-person permissions already exist in `server/` |

## 7. Order of work

1. (Done for branches 1, 2, 3) A shared application ledger with storage, versions, a log and write permissions per branch.
2. Image reading for branch 1 (AI text reading is done); comparing the proposal with the slides and recalculating for branch 3. Measure on 12 unusual sentences and 4 practice applications. Real applications go to AI only when their owner agrees.
3. The four routes at the review step, branches 4 and 6.
4. Score table check and score gaps in branch 5, conflict of interest check at assignment, branch 7 at the level of deadlines, money and milestones.
5. Splitting the n8n flow into one orchestrating flow and 7 sub-flows.

## Sources

1. [Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296)
2. [LLM-Based Multi-Agent Blackboard System](https://arxiv.org/abs/2510.01285)
3. [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657)
4. [OmniDocBench](https://arxiv.org/abs/2412.07626)
5. [PaddleOCR-VL](https://arxiv.org/abs/2510.14528)
6. [PureDocBench](https://arxiv.org/abs/2605.07492)
7. [Automated Proposal Screening for Research Funding](https://arxiv.org/abs/2602.07869)
8. [On Finding Inconsistencies in Documents](https://arxiv.org/abs/2512.18601)
9. [Evaluating LLM-Based Grant Proposal Review](https://arxiv.org/abs/2603.08281)
10. [ALCE](https://arxiv.org/abs/2305.14627)
11. [Gold Standard Dataset for Reviewer Assignment](https://arxiv.org/abs/2303.16750)
12. [Low agreement among reviewers, NIH](https://pubmed.ncbi.nlm.nih.gov/29507248/)
13. [Human and AI Rater Effects, Many-Facet Rasch](https://arxiv.org/abs/2505.18486)
14. [Randomized study of 20K reviews, ICLR 2025](https://arxiv.org/abs/2504.09737)
15. [Targeted, actionable and fair](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10831695/)
16. [LLM on construction progress reports, CIB W78 2024](https://eres.scix.net/pdfs/w78-2024-paper_108.pdf)
17. [GAO-25-107362](https://www.gao.gov/products/gao-25-107362)
18. [Social Innovation and Entrepreneurship Development Fund, Audit Commission Hong Kong, 31 March 2026](https://www.aud.gov.hk/pdf_e/e86ch06.pdf)
