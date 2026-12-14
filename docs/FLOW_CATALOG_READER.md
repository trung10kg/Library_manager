# Flow nghiệp vụ — catalog-service & reader-service

Tài liệu mô tả **luồng xử lý** của hai service quản lý kho sách và bạn đọc:
request đi qua những tầng nào, chạy những câu SQL nào, khóa dữ liệu ra sao,
và trả lỗi gì. Danh sách endpoint đầy đủ ở [mục 6](#6-danh-sách-endpoint).

- **catalog-service** (`/api/catalog`) — đầu sách, tác giả, NXB, danh mục,
  kệ, và từng bản sao vật lý.
- **reader-service** (`/api/readers`) — hồ sơ bạn đọc, thẻ thư viện, tư cách
  mượn sách, xuất thẻ PDF.

---

## 1. Kiến trúc chung: SQL thuần, không ORM

Cả hai service **không dùng ORM**: không có model class, không `session.add`.
Mọi câu SQL viết tay trong tầng repository, giống DAL bên ADO.NET.

```mermaid
flowchart LR
    C[Client / circulation-service] -->|HTTP + JWT| R[Router<br/>api/v1/*.py]
    R -->|kiểm quyền, validate| S[Service<br/>services/*.py]
    S -->|nghiệp vụ, commit/rollback| P[Repository<br/>repositories/*.py]
    P -->|"SQL viết tay + :tham_so"| D[(SqlDb<br/>common/sql.py)]
    D --> M[(MySQL)]
```

| Tầng | Việc | Tương đương ADO.NET |
|---|---|---|
| Router | Nhận request, kiểm JWT + role, validate body (Pydantic) | Controller |
| Service | Quy tắc nghiệp vụ, quyết định `commit()` / `rollback()` | BLL |
| Repository | Hằng `text("...")` và hàm chạy chúng; không có nghiệp vụ | DAL |
| `SqlDb` | Một connection + transaction mỗi request | `SqlConnection` + `SqlTransaction` |

`SqlDb` ([libs/common/common/sql.py](../libs/common/common/sql.py)) có 6 hàm:

| Hàm | Trả về | Dùng cho |
|---|---|---|
| `fetch_all(sql, params)` | `list[dict]` | SELECT nhiều dòng |
| `fetch_one(sql, params)` | `dict \| None` | SELECT một dòng |
| `fetch_value(sql, params)` | giá trị đơn | `COUNT`, `EXISTS` |
| `execute(sql, params)` | số dòng khớp | UPDATE / DELETE (list params → chèn nhiều dòng) |
| `insert(sql, params)` | id mới (`LAST_INSERT_ID`) | INSERT một dòng |
| `commit()` / `rollback()` | — | kết thúc transaction |

Ba nguyên tắc xuyên suốt:

1. **Tham số luôn đi qua `:ten`**, không nối chuỗi giá trị vào SQL. PATCH một
   phần dùng `set_clause()` — tên cột lấy từ danh sách `UPDATABLE` viết sẵn
   trong repository, không bao giờ từ dữ liệu người dùng.
2. **Đổi trạng thái là một câu `UPDATE ... WHERE status IN (...)`** rồi xem số
   dòng khớp — không "đọc rồi mới ghi". Hai người thao tác cùng lúc thì đúng
   một người thắng.
3. **Ràng buộc nằm ở DB** (UNIQUE, FK, CHECK); service bắt `IntegrityError`
   và dịch tên constraint thành mã lỗi tiếng Việt (`violates(exc, "ux_...")`).

### Phân quyền

| Thao tác | ADMIN / LIBRARIAN | READER |
|---|---|---|
| Tra cứu sách, tác giả, NXB, danh mục | ✅ | ✅ |
| Xem bản sao, kệ | ✅ | ❌ 403 |
| Thêm / sửa / xóa trong catalog | ✅ | ❌ 403 |
| Tìm / lập / sửa hồ sơ bạn đọc | ✅ | ❌ 403 |
| Xem hồ sơ, thẻ, tư cách mượn, PDF thẻ | ✅ mọi người | ✅ **chỉ của mình** (người khác → 403) |
| Cấp / gia hạn / khóa thẻ | ✅ | ❌ 403 |

READER "của mình" được kiểm **trong tầng service** bằng cách so `reader_id`
trong JWT với tài nguyên, không dựa vào việc client không gửi id người khác.

---

## 2. catalog-service

### 2.1 Tra cứu đầu sách — `GET /api/catalog/books`

```mermaid
sequenceDiagram
    actor U as Bạn đọc / Thủ thư
    participant R as Router books.py
    participant S as BookService
    participant P as BookRepository
    participant DB as MySQL

    U->>R: GET /books?q=clean&category_id=2&available_only=true
    R->>R: Kiểm JWT (AnyUser)
    R->>S: search(params, q, category_id, ...)
    S->>P: search(...)
    P->>DB: SELECT COUNT(*) FROM books b WHERE ...
    P->>DB: SELECT b.*, tên danh mục, tên NXB,<br/>đếm bản sao, đếm bản AVAILABLE ... LIMIT/OFFSET
    S->>P: authors_of([id các sách trong trang])
    P->>DB: SELECT ... FROM book_authors JOIN authors<br/>WHERE book_id IN (...)
    S-->>U: Page{items, total, page, size}
```

Bộ lọc được ghép từ các đoạn `WHERE` viết sẵn:

| Tham số | Điều kiện SQL |
|---|---|
| `q` | `title LIKE :q` **hoặc** `isbn13 LIKE :q` **hoặc** `EXISTS` tác giả có tên/bút danh khớp. `%` và `_` người dùng gõ được escape (`ESCAPE '!'`) |
| `category_id` | Danh mục đó **và cả con, cháu** (cây tối đa 3 cấp nên chỉ cần 2 subquery, không cần CTE đệ quy) |
| `author_id` | `EXISTS (book_authors ...)` |
| `publisher_id`, `language` | so bằng |
| `available_only` | `EXISTS` bản sao `AVAILABLE` |

`total_copies` không tính bản `WITHDRAWN` (đã thanh lý). Chi tiết sách
(`GET /books/{id}`) thêm `copies_by_status` — đủ 6 trạng thái, trạng thái
không có bản nào là `0`.

> Tác giả của cả trang được nạp bằng **một** câu `IN (...)` thay vì mỗi sách
> một câu — tránh lỗi N+1 query.

### 2.2 Thêm đầu sách — `POST /api/catalog/books`

```mermaid
sequenceDiagram
    actor T as Thủ thư
    participant S as BookService
    participant DB as MySQL

    T->>S: {title, isbn13, category_id, publisher_id, authors:[...]}
    Note over S: Pydantic đã chặn: năm XB > năm nay,<br/>ISBN sai dạng, tác giả trùng → 422
    S->>DB: INSERT INTO books (...) VALUES (...)
    DB-->>S: book_id (LAST_INSERT_ID)
    S->>DB: DELETE FROM book_authors WHERE book_id = :id
    S->>DB: INSERT INTO book_authors (...) — nhiều dòng một lần
    alt Vi phạm ràng buộc
        DB-->>S: IntegrityError
        S->>DB: ROLLBACK
        S-->>T: 409 isbn_taken / 404 category_not_found /<br/>publisher_not_found / author_not_found
    else OK
        S->>DB: COMMIT
        S-->>T: 201 + chi tiết sách
    end
```

- Thứ tự trong mảng `authors` chính là `author_order` (1, 2, ...).
- **PATCH** chỉ cập nhật trường client gửi lên. Gửi `authors` thì **thay toàn
  bộ** danh sách tác giả; không gửi thì giữ nguyên. Gửi `title: null` → 422.
- Service không tự kiểm "danh mục có tồn tại không" bằng một câu SELECT riêng:
  để khóa ngoại của DB làm việc đó, rồi dịch tên constraint ra mã lỗi. Không
  có khoảng hở giữa lúc kiểm và lúc ghi.

### 2.3 Xóa an toàn

Một số khóa ngoại là `ON DELETE CASCADE` / `SET NULL` — xóa thẳng sẽ **lặng lẽ**
gỡ dữ liệu liên quan. Service chặn bằng `NOT EXISTS` ngay trong câu `DELETE`:

```sql
DELETE FROM authors WHERE id = :author_id
  AND NOT EXISTS (SELECT 1 FROM book_authors WHERE author_id = :author_id)
```

| Xóa | Bị chặn khi | Mã lỗi |
|---|---|---|
| Đầu sách | còn bản sao / còn đặt chỗ (FK RESTRICT) | `book_has_copies`, `book_has_reservations` |
| Tác giả | còn gắn với sách | `author_has_books` |
| NXB | còn sách | `publisher_has_books` |
| Danh mục | còn danh mục con / còn sách | `category_has_children`, `category_has_books` |
| Kệ | còn bản sao | `shelf_not_empty` |

Khớp 0 dòng → service đọc lại để phân biệt **404** (không có) với **409**
(có nhưng đang được dùng).

### 2.4 Danh mục cây 3 cấp

- `GET /categories` trả cả cây: một câu `SELECT ... ORDER BY level` rồi ghép
  cha–con trong Python (cha luôn đứng trước con).
- Thêm danh mục: `level = level của cha + 1`. Vượt 3 cấp → `422 category_too_deep`.
- Không cho đổi `parent_id` qua PATCH (đổi cha kéo theo tính lại level cả nhánh).

### 2.5 Vòng đời bản sao

Mỗi cuốn sách vật lý (`book_copies`) có một trạng thái. Có **hai nhóm** đường
chuyển:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE: Nhập kho (POST /books/:id/copies)

    AVAILABLE --> ON_LOAN: checkout ⚙
    RESERVED --> ON_LOAN: checkout allow_reserved ⚙
    ON_LOAN --> AVAILABLE: checkin GOOD ⚙
    ON_LOAN --> RESERVED: checkin hold ⚙
    ON_LOAN --> DAMAGED: checkin DAMAGED ⚙
    ON_LOAN --> LOST: checkin LOST ⚙
    AVAILABLE --> RESERVED: hold ⚙
    ON_LOAN --> AVAILABLE: release ⚙
    RESERVED --> AVAILABLE: release ⚙

    AVAILABLE --> DAMAGED: báo hỏng ✋
    DAMAGED --> AVAILABLE: sửa xong ✋
    AVAILABLE --> LOST: báo mất ✋
    DAMAGED --> LOST: báo mất ✋
    LOST --> AVAILABLE: tìm thấy ✋
    AVAILABLE --> WITHDRAWN: thanh lý ✋
    DAMAGED --> WITHDRAWN: thanh lý ✋
    LOST --> WITHDRAWN: thanh lý ✋
    WITHDRAWN --> [*]
```

⚙ = **circulation-service** gọi (nghiệp vụ mượn trả) · ✋ = **thủ thư** đổi
tay qua `POST /copies/{id}/status`.

Thủ thư **không** đổi tay được bản đang `ON_LOAN` / `RESERVED` → `409
copy_in_circulation`: những bản đó phải đi qua nghiệp vụ mượn trả để phiếu
mượn không lệch với kho.

| Endpoint (circulation gọi) | Từ | Sang | Lỗi khi sai trạng thái |
|---|---|---|---|
| `POST /copies/{id}/checkout` | `AVAILABLE` (+`RESERVED` nếu `allow_reserved`) | `ON_LOAN` | `409 copy_not_available` |
| `POST /copies/{id}/checkin` | `ON_LOAN` | `AVAILABLE` / `DAMAGED` / `LOST`, hoặc `RESERVED` nếu `hold` | `409 copy_not_on_loan` |
| `POST /copies/{id}/hold` | `AVAILABLE` | `RESERVED` | `409 copy_not_available` |
| `POST /copies/{id}/release` | `ON_LOAN`, `RESERVED` | `AVAILABLE` | `409 copy_not_in_circulation` |

### 2.6 Cho mượn nguyên tử — vì sao hai thủ thư không mượn trùng một cuốn

Mọi lần đổi trạng thái là **một** câu UPDATE có điều kiện trên trạng thái cũ
([copy_repo.py](../services/catalog-service/app/repositories/copy_repo.py)):

```sql
UPDATE book_copies
SET status = :to_status, updated_at = CURRENT_TIMESTAMP
WHERE id = :copy_id AND status IN (:from_statuses)
```

```mermaid
sequenceDiagram
    actor A as Thủ thư A
    actor B as Thủ thư B
    participant S as CopyService
    participant DB as MySQL

    par Thủ thư A
        A->>S: checkout bản 101
    and Thủ thư B (cùng lúc)
        B->>S: checkout bản 101
    end
    S->>DB: UPDATE ... SET ON_LOAN WHERE id=101 AND status IN ('AVAILABLE')
    Note over DB: InnoDB khóa dòng 101 cho câu đầu tiên
    DB-->>S: 1 dòng khớp (A)
    S->>DB: COMMIT
    S-->>A: 200 ON_LOAN
    S->>DB: UPDATE ... (câu của B chạy sau khi A commit)
    DB-->>S: 0 dòng khớp — status đã là ON_LOAN
    S->>DB: SELECT status → 'ON_LOAN'
    S-->>B: 409 copy_not_available (hiện tại: ON_LOAN)
```

Nếu làm kiểu "SELECT thấy AVAILABLE → UPDATE", cả A và B đều đọc được
`AVAILABLE` và cùng cho mượn. Test
`test_race_hai_thu_thu_cung_cho_muon_mot_cuon` bắn 5 request đồng thời và kiểm
đúng 1 cái thành công.

---

## 3. reader-service

### 3.1 Lập hồ sơ bạn đọc — `POST /api/readers`

```mermaid
flowchart TD
    A[Thủ thư gửi hồ sơ] --> B{Pydantic}
    B -- ngày sinh ≥ hôm nay, SĐT/email sai,<br/>reader_type lạ --> E422[422]
    B -- hợp lệ --> C[INSERT INTO readers ...]
    C -- ux_readers_id_number --> X1[409 id_number_taken]
    C -- ux_readers_user --> X2[409 user_already_linked<br/>tài khoản đã gắn hồ sơ khác]
    C -- fk_readers_user --> X3[404 user_not_found]
    C -- OK --> D[COMMIT → 201 + hồ sơ, cards = rỗng]
```

- `user_id` nối hồ sơ với tài khoản đăng nhập. Mỗi tài khoản tối đa một hồ sơ
  (`ux_readers_user`) — auth-service dựa vào đó để đưa `reader_id` vào JWT.
- PATCH gửi `user_id: null` để gỡ liên kết.
- `GET /readers/me`: READER xem hồ sơ của mình theo `reader_id` trong token;
  tài khoản chưa gắn hồ sơ → 404.
- Tìm kiếm (`GET /readers?q=`) khớp tên, SĐT, email, CCCD **hoặc số thẻ**;
  lọc `reader_type`, `has_valid_card`.

### 3.2 Vòng đời thẻ thư viện

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Cấp thẻ
    ACTIVE --> LOCKED: khóa
    LOCKED --> ACTIVE: mở khóa
    ACTIVE --> EXPIRED: tự động khi cấp thẻ mới<br/>(đã quá expiry_date)
    EXPIRED --> ACTIVE: gia hạn
    ACTIVE --> ACTIVE: gia hạn (dời expiry_date)
    ACTIVE --> LOST: báo mất
    LOCKED --> LOST: báo mất
    EXPIRED --> LOST: báo mất
    LOST --> [*]
```

Hai điểm cần nhớ:

1. **Mỗi bạn đọc tối đa một thẻ `ACTIVE`** — ràng buộc nằm ở DB (cột sinh
   `reader_id_if_active` + UNIQUE). Service chỉ dịch lỗi ra `409
   active_card_exists`.
2. **"Còn hiệu lực" ≠ "status = ACTIVE"**. Thẻ `ACTIVE` mà đã quá
   `expiry_date` vẫn không dùng được. Repository tính sẵn cột
   `is_valid = (status = 'ACTIVE' AND expiry_date >= CURRENT_DATE)`.

### 3.3 Cấp thẻ — `POST /api/readers/{id}/cards`

```mermaid
sequenceDiagram
    actor T as Thủ thư
    participant S as CardService
    participant DB as MySQL

    T->>S: cấp thẻ {card_number?, expiry_date?}
    S->>S: expiry = gửi lên hoặc hôm nay + CARD_VALID_DAYS (1095)<br/>expiry ≤ hôm nay → 422
    S->>DB: SELECT id FROM readers WHERE id=:id FOR UPDATE
    Note over DB: Khóa dòng bạn đọc tới hết transaction.<br/>Thủ thư khác cấp thẻ cùng người phải chờ.
    alt Không có bạn đọc
        S-->>T: 404
    end
    S->>DB: UPDATE library_cards SET status='EXPIRED'<br/>WHERE reader_id=:id AND status='ACTIVE' AND expiry_date < CURRENT_DATE
    S->>DB: INSERT INTO library_cards (..., card_number = 'TMP-xxxx', 'ACTIVE')
    alt Đã có thẻ ACTIVE còn hạn / trùng số thẻ
        DB-->>S: IntegrityError
        S->>DB: ROLLBACK
        S-->>T: 409 active_card_exists / card_number_taken
    end
    opt Không gửi card_number
        S->>DB: UPDATE library_cards SET card_number = CONCAT('TC-', LPAD(id,4,'0'))
    end
    S->>DB: COMMIT
    S-->>T: 201 {card_number: "TC-0011", ...}
```

- **Vì sao khóa dòng `readers` trước?** Không khóa thì hai request đồng thời
  cùng chạy `UPDATE` (hết hạn thẻ cũ) và `INSERT` (vào unique index) trên cùng
  vùng index — MySQL báo **deadlock** (lỗi 1213, thành 500). Khóa trước biến
  chúng thành xếp hàng: request sau thấy thẻ vừa cấp → 409. Test
  `test_race_cap_the_dong_thoi` kiểm đúng điều này.
- **Vì sao số thẻ tạm `TMP-...`?** Số `TC-0011` sinh từ `id`, mà `id` chỉ có
  sau khi INSERT. Chèn với số tạm duy nhất rồi đổi ngay trong cùng
  transaction — không ai thấy số tạm.
- Bước "hết hạn thẻ cũ" giúp cấp thẻ mới cho người có thẻ `ACTIVE` đã quá hạn
  mà không bị ràng buộc một-thẻ-ACTIVE chặn nhầm.

### 3.4 Gia hạn, khóa, mở khóa, báo mất

| Endpoint | Từ | Sang | Lỗi |
|---|---|---|---|
| `POST /cards/{id}/renew` `{expiry_date?}` | `ACTIVE`, `EXPIRED` | `ACTIVE` + hạn mới | `409 card_not_renewable` (thẻ LOCKED/LOST); `409 active_card_exists` (gia hạn thẻ cũ khi đã có thẻ ACTIVE khác) |
| `POST /cards/{id}/status` `{status: LOCKED}` | `ACTIVE` | `LOCKED` | `409 invalid_card_transition` |
| `{status: ACTIVE}` (mở khóa) | `LOCKED` | `ACTIVE` | như trên; `409 active_card_exists` |
| `{status: LOST}` | `ACTIVE`, `LOCKED`, `EXPIRED` | `LOST` (vĩnh viễn) | như trên |

Mỗi thao tác là một `UPDATE ... WHERE id = :id AND status IN (...)` — cùng
cách với bản sao bên catalog. Gia hạn và mở khóa có thể đụng ràng buộc một
thẻ ACTIVE nên cũng khóa dòng bạn đọc trước. `notes` gửi kèm được ghi vào thẻ
(lý do khóa...). Không đặt tay được `EXPIRED` (422) — trạng thái đó do hệ
thống tự đặt.

### 3.5 Tư cách mượn sách — `GET /api/readers/{id}/eligibility`

Đây là **hợp đồng với circulation-service**: trước khi cho mượn, circulation
hỏi "người này có được mượn không, thuộc loại bạn đọc nào". Luôn trả `200`,
lý do nằm trong `reason`.

```mermaid
flowchart TD
    A[GET /readers/:id/eligibility] --> B{Có bạn đọc?}
    B -- không --> N404[404]
    B -- có --> C[Lấy mọi thẻ, mới nhất trước]
    C --> D{Có thẻ ACTIVE?}
    D -- có --> E{Còn hạn?<br/>expiry_date ≥ hôm nay}
    E -- còn --> OK[eligible = true]
    E -- hết --> R1[eligible = false<br/>reason = card_expired]
    D -- không --> F{Thẻ mới nhất}
    F -- không có thẻ nào --> R0[reason = no_card]
    F -- EXPIRED --> R1
    F -- LOCKED --> R2[reason = card_locked]
    F -- LOST --> R3[reason = card_lost]
```

```json
{
  "reader_id": 5, "full_name": "Hoàng Văn Em", "reader_type": "TEACHER",
  "eligible": true, "reason": null,
  "card_id": 5, "card_number": "TC-0005", "expiry_date": "2027-02-15"
}
```

`reader_type` để circulation tra `loan_policies` (giảng viên mượn 8 cuốn / 30
ngày, sinh viên 5 cuốn / 14 ngày...).

### 3.6 Xuất thẻ PDF — `GET /api/readers/{id}/card.pdf`

```mermaid
sequenceDiagram
    actor U as Thủ thư / chính bạn đọc
    participant S as ReaderService
    participant DB as MySQL
    participant PDF as card_pdf.render_card

    U->>S: GET /readers/1/card.pdf
    S->>S: READER khác người → 403
    S->>DB: SELECT hồ sơ + SELECT các thẻ
    S->>S: Chọn thẻ đang dùng (ACTIVE, không thì mới nhất)<br/>Chưa có thẻ → 404 no_card
    S->>PDF: run_in_threadpool(render_card, ...)
    Note over PDF: reportlab, khổ 85.6×54 mm, font TTF tiếng Việt,<br/>mã vạch Code128 của số thẻ,<br/>thẻ hết hiệu lực có dấu đỏ "ĐÃ KHÓA"/"HẾT HẠN"
    PDF-->>S: bytes
    S-->>U: 200 application/pdf<br/>file the-thu-vien-TC-0001.pdf (mở ngay trên trình duyệt)
```

- Vẽ PDF là việc CPU thuần nên chạy trong thread riêng, không chặn các request
  khác.
- Font: `CARD_FONT_PATH` trong `.env`, nếu không thì tự dò DejaVuSans (Docker
  cài `fonts-dejavu-core`) → Arial (Windows). Không tìm thấy font nào thì vẫn
  in được nhưng **bỏ dấu** — không trả 500.
- Tên thư viện in trên thẻ: `LIBRARY_NAME` (mặc định "THƯ VIỆN TRUNG TÂM").

---

## 4. Hai service này phục vụ circulation thế nào

catalog và reader **không gọi service nào khác**; chúng là nơi circulation
hỏi và ra lệnh. Luồng mượn (đã triển khai — chi tiết ở `TAI_LIEU_NGHIEP_VU.docx` mục 4.10):

```mermaid
sequenceDiagram
    actor T as Thủ thư
    participant CI as circulation
    participant RE as reader-service
    participant BI as billing-service
    participant CA as catalog-service

    T->>CI: Cho bạn đọc 1 mượn bản sao 101
    CI->>RE: GET /readers/1/eligibility
    RE-->>CI: eligible, reader_type = STUDENT
    CI->>BI: GET /billing/readers/1/outstanding
    BI-->>CI: has_outstanding = false
    CI->>CI: Đếm phiếu đang mượn, so loan_policies
    CI->>CA: POST /copies/101/checkout
    CA-->>CI: 200 ON_LOAN (hoặc 409 copy_not_available)
    CI->>CI: INSERT loans + loan_items, COMMIT
    alt Ghi phiếu lỗi
        CI->>CA: POST /copies/101/release (bước bù)
    end
```

Token thủ thư được **forward** nguyên header `Authorization` sang các service
kia, để mỗi service tự kiểm quyền.

---

## 5. Bảng mã lỗi

Mọi lỗi có dạng `{"detail": "<thông điệp>", "code": "<mã>"}`.

| HTTP | `code` | Service | Khi nào |
|---|---|---|---|
| 401 | `not_authenticated`, `token_expired`, `invalid_token` | cả hai | thiếu / hết hạn / sai token |
| 403 | `forbidden` | cả hai | sai role, hoặc READER xem hồ sơ người khác |
| 404 | `not_found` | cả hai | không có tài nguyên |
| 404 | `category_not_found`, `publisher_not_found`, `author_not_found`, `book_not_found`, `shelf_not_found`, `parent_not_found` | catalog | khóa ngoại trỏ tới thứ không tồn tại |
| 404 | `user_not_found` | reader | `user_id` không có trong `users` |
| 404 | `no_card` | reader | xuất PDF khi chưa cấp thẻ |
| 409 | `isbn_taken`, `barcode_taken`, `publisher_name_taken`, `category_code_taken`, `shelf_code_taken` | catalog | trùng giá trị UNIQUE |
| 409 | `book_has_copies`, `book_has_reservations`, `author_has_books`, `publisher_has_books`, `category_has_children`, `category_has_books`, `shelf_not_empty` | catalog | xóa thứ đang được dùng |
| 409 | `copy_not_available`, `copy_not_on_loan`, `copy_not_in_circulation`, `copy_in_circulation`, `invalid_status_transition` | catalog | sai trạng thái bản sao |
| 409 | `id_number_taken`, `user_already_linked`, `card_number_taken` | reader | trùng giá trị UNIQUE |
| 409 | `active_card_exists`, `card_not_renewable`, `invalid_card_transition` | reader | sai trạng thái thẻ |
| 422 | `validation_error` | cả hai | dữ liệu gửi lên sai (kèm `errors` từng trường) |
| 422 | `category_too_deep` | catalog | danh mục vượt 3 cấp |

---

## 6. Danh sách endpoint

### catalog-service — `/api/catalog`

| Method | Path | Quyền |
|---|---|---|
| GET | `/books` | đã đăng nhập — `?q&category_id&author_id&publisher_id&language&available_only&page&size` |
| GET | `/books/{id}` | đã đăng nhập |
| POST | `/books` | thủ thư/admin |
| PATCH | `/books/{id}` | thủ thư/admin |
| DELETE | `/books/{id}` | thủ thư/admin |
| GET | `/books/{id}/copies` | thủ thư/admin — `?status` |
| POST | `/books/{id}/copies` | thủ thư/admin — nhập bản sao |
| GET | `/copies` | thủ thư/admin — `?barcode&status&shelf_id&book_id` |
| GET / PATCH | `/copies/{id}` | thủ thư/admin |
| POST | `/copies/{id}/status` | thủ thư/admin — báo hỏng/mất, thanh lý, sửa xong |
| POST | `/copies/{id}/checkout` · `/checkin` · `/hold` · `/release` | thủ thư/admin — circulation gọi |
| GET / POST | `/authors` | xem: đã đăng nhập · ghi: thủ thư/admin |
| GET / PATCH / DELETE | `/authors/{id}` | như trên |
| GET / POST | `/publishers` | như trên |
| GET / PATCH / DELETE | `/publishers/{id}` | như trên |
| GET / POST | `/categories` | GET trả cả cây |
| GET / PATCH / DELETE | `/categories/{id}` | như trên |
| GET / POST | `/shelves` | thủ thư/admin |
| GET / PATCH / DELETE | `/shelves/{id}` | thủ thư/admin |

### reader-service — `/api/readers`

| Method | Path | Quyền |
|---|---|---|
| GET | `/api/readers` | thủ thư/admin — `?q&reader_type&has_valid_card&page&size` |
| POST | `/api/readers` | thủ thư/admin — lập hồ sơ |
| GET | `/me` | đã đăng nhập — hồ sơ của tôi |
| GET | `/{id}` | thủ thư/admin, hoặc chính bạn đọc đó |
| PATCH | `/{id}` | thủ thư/admin |
| GET | `/{id}/eligibility` | thủ thư/admin, hoặc chính bạn đọc đó — circulation gọi |
| GET | `/{id}/card.pdf` | thủ thư/admin, hoặc chính bạn đọc đó |
| GET | `/{id}/cards` | thủ thư/admin, hoặc chính bạn đọc đó |
| POST | `/{id}/cards` | thủ thư/admin — cấp thẻ |
| POST | `/cards/{card_id}/renew` | thủ thư/admin |
| POST | `/cards/{card_id}/status` | thủ thư/admin — khóa / mở khóa / báo mất |
