# Báo cáo công bố orders

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên dữ liệu tích hợp (4 262 envelope, 2 000 đơn), lỗi theo chiều là Q01 accuracy 32/4 054 và Q02 consistency 8/2 000 (action HOLD), Q03 completeness 9/4 252 và Q04 validity 27/4 252 (QUARANTINE), Q05 uniqueness 162/4 090 (WARN), Q06 timeliness 60/4 252 (PASS, 98,6 % ≥ 95 %). Q05 dùng WARN vì replay at-least-once là hành vi thiết kế; nếu nâng lên HOLD thì 162 bản ghi trùng sẽ chặn cả lô dù Silver đã khử trùng. Gate so Silver với ứng viên Gold theo nhóm (cutoff_utc, order_date_utc, region, currency), và `gold-prev` chỉ là con trỏ giữ nguyên khi HOLD, nên một nhóm lệch sẽ chặn công bố cả ứng viên. Ở O-1042, Silver ghi 240 000 VND còn ứng viên Gold đếm 480 000 VND do replay `i-003`, nên `hold.order_diffs` báo GROUP_MISMATCH và con trỏ giữ `gold-prev`. Sau xử lý, `integration.json` ghi `naive_decision=HOLD` nhưng `silver_decision=PUBLISH`, với 1 630 dòng Gold, 42 nhóm và `publish_count=1`.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Đơn O-00141 (`ingest_id=orders:0:816`, raw_ref `order_events.jsonl#L817`, source_seq 2) bị Q01 bắt với ACCURACY_MISMATCH vì `amount_vnd=261 500`, trong khi `payments_ledger.csv` ghi `O-00141,2,261000`. Đơn này vẫn qua Q04 vì 261 500 là số nguyên dương và status `paid` thuộc miền hợp lệ. Q04 chỉ kiểm tra kiểu và miền trong chính bản ghi, không so với nguồn ngoài, nên giá trị đúng định dạng vẫn có thể sai nội dung (lệch 500 VND). Hệ thật cần nguồn đối chứng độc lập: sổ cái từ cổng thanh toán cho amount, OMS gốc cho status, sao kê ngân hàng cho giao dịch tài chính. Khi hai nguồn độc lập cùng xác nhận một giá trị thì mới tin được accuracy.

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

Trong `results.xml`, `minor_rename` bị BLOCK với BREAKING_REQUIRES_MAJOR vì đổi `status` thành `order_status` là xóa cột cũ và thêm cột mới (breaking) mà version chỉ tăng minor. `major_unapproved` bị BLOCK với MISSING_CONSUMER_APPROVAL vì đã tăng major nhưng thiếu approval của các consumer trong `ownership.yaml`. `major_approved` PASS với MIGRATION_VERIFIED vì đủ major bump, đủ approval và migration khớp fixture v2. Đề xuất version 2.0.0, giữ song song hai cột 2 tuần đến tối đa 1 tháng cho `revenue_dashboard`, `cancel_training_set`, `orders_agent` chuyển sang cột mới, và `orders_owner` duyệt. Dòng RACI: `orders_owner: A, orders_steward: R, platform_custodian: R, privacy_officer: C, revenue_dashboard: C, cancel_training_set: C, orders_agent: C`.

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Run ID thật của `normalize_orders` là `7924f02e-8cad-5692-bb04-7b3993fccb16` (START `2026-12-03T02:00:00Z`, COMPLETE `02:00:01Z` trong `events.jsonl`). Đường tới `serving.orders_agent/order_status` là `source.orders/status` → `bronze.order_events/after.status` → `silver.orders/status` → `serving.orders_agent/order_status`. Coverage deck 2/3 vì cạnh source → bronze chưa có columnLineage facet quan sát được. Vì vậy truy từ source, `deck/impact.json` chỉ cho POSSIBLE_IMPACT, còn truy từ Bronze thì Silver và view là CONFIRMED_IMPACT. Chỉ khi job ingest phát RunEvent có columnLineage cho cạnh còn thiếu (như `full/impact.json`, 3/3) thì impact từ source mới thành CONFIRMED_IMPACT.

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

`req-01` (agent_north, read, `orders_agent`, NORTH) được ALLOW_REGION, trả 1 dòng O-1042 với `masked_email=n***@orders.invalid` và SQL chạy 1 lần, còn `req-03` (cùng principal, SOUTH) bị DENY REGION_DENIED, trả 0 dòng và 0 SQL; cả hai đều có trong `audit.jsonl`. `access.json` cho thấy `delivery_note` đã được che thành `[PHONE]` và `[EMAIL]`, và `pii.json` ghi precision 1,0, recall 1,0 (tp=78, fp=0, fn=0, errors rỗng) nên không có ca báo nhầm hay bỏ sót trên dữ liệu kiểm, nhưng detector regex vẫn có thể sót PII dạng tự do. Nhãn `restricted` trong `customers.odcs.yaml` chỉ khai báo mức nhạy cảm; việc che dữ liệu phải do chính sách, view và gateway thực thi (view chỉ trả `masked_email`, không trả `full_name`, `phone`, `national_id`). Theo Luật 91/2025/QH15 Điều 2 khoản 1 và NĐ 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11, cần bảo vệ `full_name`, `email`, `phone`, `national_id` và cân nhắc `customer_id`, trong đó view đáp ứng bằng che email, bỏ các trường nhạy cảm và lọc vùng. Đề xuất giữ quarantine 30 ngày để đối soát và phát lại, sau đó xóa hoặc khử nhận dạng (Luật 91 Điều 3 khoản 2–4, Điều 14; NĐ 356 Điều 9 khoản 2 điểm b–c), riêng hồ sơ vi phạm giữ tối thiểu 5 năm (NĐ 356 Điều 29 khoản 1).
