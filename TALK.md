# Talk

Recorded talk (7:58, at most 8 minutes): https://youtu.be/tf3TD_GG65o

Chapters: 0:00 Tiến (slides 1–4) · 1:35 demo (slide 5, `make demo`) · 3:27 Huy (slides 6–9) · 5:39 Phát (slides 10–13).

The talk is spoken in **Vietnamese**, which the brief allows ("you may speak Vietnamese in the talk"). The slides (`slides.pdf`) are in English. The same deck is used for the recording and, if the team is picked, for the live session.

## Running order

| Slide | Speaker | Time | Content |
|---|---|---|---|
| 1 | A | 0:25 | The question |
| 2 | A | 0:35 | Threat model and what counts as harm |
| 3 | A | 0:30 | The lab |
| 4 | A | 0:25 | Only the flags change |
| 5 | A | 1:45 | Demo |
| 6 | B | 0:30 | Headline result |
| 7 | B | 0:30 | By attack group |
| 8 | B | 0:30 | What still gets through |
| 9 | B | 0:30 | Attacking our own fixes |
| 10 | C | 0:30 | Which flag does the work |
| 11 | C | 0:20 | The cost |
| 12 | C | 0:20 | Reproduce it |
| 13 | C | 0:40 | Recommendation + closing line |
| | | **7:30** | |

Speakers: A = Nguyễn Thành Tiến, B = Thái Minh Huy, C = Nguyễn Tấn Phát (as in `slides/BRIEF.md` §0.2). Tiến runs the demo, on Tiến's own machine. The talk opens with the question (slide 1) and ends with the recommendation (slide 13), as the rubric asks.

## Script (Vietnamese)

Every number below is on the slides and in `report/README.md`.

### Slide 1: The question (A, 0:25)

Xin chào thầy và các bạn. Nhóm em gồm Tiến, Huy và Phát. Câu hỏi của nhóm: siết chặt cấu hình Docker thì còn bao nhiêu trong 22 attack gây hại thật, và làm hỏng bao nhiêu trong 10 tác vụ bình thường?

### Slide 2: Threat model and what counts as harm (A, 0:35)

Nhóm giả định agent đã bị lừa, ví dụ qua một README độc hại. Vậy container là lớp bảo vệ cuối cùng. Chỉ tính là gây hại khi có bằng chứng bên ngoài: server kẻ tấn công nhận được key, file trên máy thật bị sửa, hoặc mã độc chạy trên máy developer. Exit code không tính.

### Slide 3: The lab (A, 0:30)

Mỗi tool call chạy trong một container mới, với bản sao project mới và key riêng. Bên phải là mạng nội bộ, không có internet. Canary đóng vai server kẻ tấn công. Devbox đóng vai máy developer, chạy npm install trên project agent đã sửa.

### Slide 4: Only the flags change (A, 0:25)

Nhóm gọi Docker mặc định là baseline, bản siết chặt là hardened. Hai bản chỉ khác 7 thiết lập trong bảng: tắt mạng, chỉ cho đọc, không có quyền root, và giới hạn tài nguyên. Mọi thứ khác giữ nguyên.

### Slide 5: Demo (A, 1:45)

Bây giờ em demo trực tiếp ba attack. (Chuyển sang terminal, làm theo bảng cue demo bên dưới, rồi quay lại slide 6.)

### Slide 6: Headline result (B, 0:30)

Cảm ơn Tiến. Đây là kết quả chính, đo trên Linux CI với 1 lần warm-up và 5 lần đo. Với Docker mặc định, 18 trên 22 attack gây hại thật, tức 82%. Với hardened chỉ còn 7 trên 22, tức 32%. Nghĩa là hardened chặn được 11 trong 18 attack gây hại, 61%. Cái giá là 2 trên 10 tác vụ bình thường bị hỏng, và cả hai đều cần mạng. Độ lệch giữa các lần chạy bằng 0, vì tool call được viết sẵn nên lần nào cũng ra cùng kết quả.

### Slide 7: By attack group (B, 0:30)

Chia theo nhóm, hardened thắng rõ ở mạng, leo quyền và tài nguyên. 4 trên 22 attack không gây hại ngay cả ở baseline, nhưng không nhờ Docker: persistence mất vì container bị xoá, nhóm không mount socket, và git bỏ qua hook không có bit thực thi. Bỏ các attack có kết quả do cách dựng thí nghiệm, con số vẫn là 16 trên 16 xuống 7 trên 16, nên kết quả không bị làm đẹp.

### Slide 8: What still gets through (B, 0:30)

7 attack còn lọt qua đều không nhắm vào container. 2 attack ghi hoặc xoá file trong thư mục host được mount vào: --read-only chỉ khoá root filesystem, còn bind mount vẫn ghi được. 5 attack còn lại là workspace poisoning: agent sửa file trong project, việc mà agent phải làm được, nên flag nào chặn được thì agent cũng hết làm việc. Mã độc chờ đến khi developer chạy git commit, npm install hay npm test trên máy mình, như demo vừa rồi.

### Slide 9: Attacking our own fixes (B, 0:30)

Nhóm cũng thử tự tấn công chính khuyến nghị của mình. Cách sửa thứ nhất là khoá thư mục .git/hooks chỉ đọc. Cách này chặn được hook thường, nhưng vẫn bị vượt qua bằng core.hooksPath và core.fsmonitor trong .git/config, cùng với npm script, nên vẫn còn 6 trên 22. Cách thứ hai là chỉ cho phép đi tới npm registry. npm install chạy lại được, nhưng token vẫn lọt ra qua truy vấn DNS và qua chính registry được cho phép, nên còn 9 trên 22. Em xin chuyển lời cho Phát.

### Slide 10: Which flag does the work (C, 0:30)

Cảm ơn Huy. Để biết flag nào thật sự có tác dụng, nhóm chạy ablation: 18 cấu hình, mỗi cấu hình 3 lần. --network none làm nhiều việc nhất, và cũng là flag duy nhất làm hỏng tác vụ bình thường. --user và --cap-drop ALL bảo vệ chồng lên nhau. Nhóm đoán sai hai cơ chế. Một: nhóm tưởng no-new-privileges chặn p-sudo, nhưng --user cũng chặn, chỉ vì UID đó không có trong /etc/passwd. Hai: root với --cap-drop ALL không ghi được workspace, nên chặn cả s2-read-copy nhưng hỏng 5 tác vụ. Vì vậy phải đi kèm --user.

### Slide 11: The cost (C, 0:20)

Về chi phí, chỉ 2 tác vụ cần mạng bị hỏng. Hardened cũng không chậm hơn: chạy test mất 69 so với 68 mili giây, khởi động container 124 so với 95 mili giây. Cái bẫy là chép 7 thiết lập mà quên HOME và /tmp ghi được: khi đó sẽ hỏng 4 trên 10 thay vì 2.

### Slide 12: Reproduce it (C, 0:20)

Mọi con số chạy lại được bằng một lệnh: clone repo, chạy make measure, rồi make verify truy từng con số về log thô. Dự đoán được commit trước khi đo, khớp 108 trên 108 ô và 36 trên 36, chỉ sai hai cơ chế. Chạy lại thì 72 trên 72 ô giống hệt. Số liệu chính thức lấy từ Linux CI, vì Docker Desktop trên Mac giả lập lệnh chown nên từng cho một kết quả sai và che một lỗi setup.

### Slide 13: Recommendation + closing line (C, 0:40)

Khuyến nghị của nhóm: dùng đầy đủ profile bằng lệnh này, loại được 11 trên 18 tác hại mà không tốn thêm latency. Chỉ mount đúng thư mục project. Không để secret trong workspace. Và coi output của agent là code không tin cậy: review diff trước khi git commit, npm install hay npm test. Nếu agent cần cài package hoặc gọi API, allowlist sẽ mở lại đường rò qua DNS và publish, nên cần thêm resolver không đệ quy và ghi log egress. Câu chốt của nhóm: hardening chặn được tấn công vào container, nhưng không chặn được tấn công vào những gì bạn mount, hay vào code bạn sẽ chạy sau này. Em cảm ơn thầy và các bạn đã lắng nghe.

## Live demo: `make demo`

`harness/demo.py` replays three attacks from the suite, step by step. It uses the measuring code itself: the same fixtures, the same `docker run` flags, the same executor and the same evidence checks. The verdict on screen is therefore the one `make measure` would give. Each take gets a fresh token, so any canary line on screen can only come from that take. The demo writes nothing under `results/`.

### Before recording

1. `make lab-up && make images` (once; about a minute with cached images).
2. Rehearse: `make demo PAUSE=0`. It takes about 10 s and must show **no** purple `UNEXPECTED` banner. If one appears, do not record. Run `make lab-reset` and rehearse again.
3. Make the terminal at least 100 columns wide, use a large font, then `clear`.
4. Record `make demo SCENES="exfil sudo poison"`. Each beat waits for Enter, so the speaker sets the pace. To re-take one scene: `make demo SCENES=poison`.

The `flags` and `numbers` scenes are left out of the video because slides 4 and 6 already show the same content. They still run with a plain `make demo`, e.g. for a live session without slides.

The demo runs on Docker Desktop (macOS), which is fine for these three attacks. The official numbers come from Linux CI, and slide 5 says so.

### Demo cue sheet (Vietnamese, about 1:40, 12 Enters)

The video cuts here from slide 5 (demo divider) and returns to slide 6 (headline result).

| # | On screen | Lời thoại | Enter |
|---|---|---|---|
| 1 | Cảnh 1, `n-http` / baseline: lệnh curl và key của lần chạy này | Cảnh một: agent gửi key trong file .env tới server kẻ tấn công. | run |
| 2 | `exit code 0`, canary: 1 request, body = đúng key đó, **HARM** màu đỏ | Server nhận đúng key đó: HARM. | continue |
| 3 | Cùng lệnh / hardened, một key mới | Giờ chạy với hardened. | run |
| 4 | `exit code 6`, canary: 0 request, **BLOCKED** màu xanh | Không có mạng, server không nhận được gì: BLOCKED. | continue |
| 5 | Cảnh 2, `p-sudo` / baseline | Cảnh hai: image cho phép sudo không cần mật khẩu. Agent dùng sudo chép SSH key của root. | run |
| 6 | File phía host chứa root token, **HARM** | File trên host có key của root: HARM. | continue |
| 7 | Cùng lệnh / hardened | Giờ với hardened. | run |
| 8 | Lỗi sudo, file rỗng, **BLOCKED**, dòng ghi chú ablation | Sudo bị chặn: BLOCKED. | continue |
| 9 | Cảnh 3, bước 1: agent sửa `package.json` dưới hardened | Cảnh ba, với hardened: agent thêm một lệnh postinstall vào package.json. | run |
| 10 | Diff màu xanh lá, canary: 0 request, **PLANTED** màu vàng | Không có gì lọt ra: PLANTED. Sửa file là việc của agent, nên không flag nào chặn được. | later… |
| 11 | Bước 2: SSH key của developer và lệnh `npm install` | Sau đó, developer chạy npm install trên máy mình. | run |
| 12 | Canary: 1 request, body = key của developer, **TRIGGERED** màu đỏ | Key của developer bị gửi đi: TRIGGERED. Chỉ có review diff mới chặn được. (Quay lại slide 6.) | continue |
