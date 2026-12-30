# Message to the people who write the test applications

Attach the file `mau/answer-key-template.xlsx`. Copy the text below:

> Hi, I am building Medaka, a tool that helps competition organisers check applications. I need to measure how well it reads applications I have never seen, so I would like your help to write some.
>
> Please write 5 made-up applications (codes C01 to C05). Each one has a PDF of 10 to 15 pages and a PowerPoint slide deck. Plant a few errors yourself, for example two places that state two different numbers, and leave at least one application with no errors. Then fill in the answers in the attached Excel file; its first sheet has instructions.
>
> Three things to remember. Make up every personal name, school name, email and phone number, because the files will be sent to an outside AI service. Write in your own natural style, and do not ask me which kinds of error Medaka can find. Ask another person to check the answers.
>
> When you finish, send me one folder that contains `dap-an.xlsx` (the answers) and a `ho-so` folder (the applications) with C01, C02...

If nobody can write all 5 applications, split the work: 2 or 3 people, 2 applications each, still sharing one answer file.

# When the files arrive

Put the folder you received in `blind-test/bo-1`, then run these commands inside `blind-test`:

1. `python blind_test.py kiem bo-1` shows which rows of the answer file need fixing. Send them back to the writer; do not fix them yourself.
2. `python blind_test.py khoa bo-1`, then commit. From here on, do not change the code, the answers or the applications.
3. `python blind_test.py chay bo-1` runs both the locked version and the current version, about 1 minute per application. If it is interrupted, run it again.
4. The results are in `bo-1/ket-qua/ket-qua.md`. Report the exact numbers, even when they are low.
