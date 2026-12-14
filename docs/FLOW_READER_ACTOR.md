# Luồng tương tác của actor **Người đọc (READER)**

Tài liệu mô tả người đọc gọi những API nào, đi qua service nào, và các service
gọi nhau ra sao phía sau. Mọi request đều đi qua gateway Nginx (`:8000`), mang
`Authorization: Bearer <access_token>` (JWT RS256). Mỗi service tự kiểm chữ ký
JWT bằng public key; `reader_id` nằm sẵn trong token.

---

## 1. Tổng quan: người đọc chạm vào service nào

```mermaid
flowchart LR
    R([👤 Người đọc<br/>READER])
    GW[Gateway Nginx<br/>:8000]

    subgraph AUTH[auth-service · /api/auth]
        A1[POST /register]
        A2[POST /login · /refresh · /logout]
        A3[GET /me]
    end

    subgraph CAT[catalog-service · /api/catalog]
        C1[GET /books · /books/:id]
        C2[GET /authors · /publishers · /categories]
    end

    subgraph RDR[reader-service · /api/readers]
        D1[GET /me]
        D2["GET /:id/cards · /:id/card.pdf<br/>/:id/eligibility (chỉ của mình)"]
    end

    subgraph CIR[circulation-service · /api/circulation]
        L1[GET /loans · /loans/:id]
        L2[POST /reservations<br/>GET /reservations<br/>POST /reservations/:id/cancel]
        L3[GET /policies]
    end

    subgraph BIL[billing-service · /api/billing]
        B1[GET /fines · /fines/:id]
        B2[GET /readers/:id/outstanding]
    end

    MQ[(RabbitMQ)]

    R --> GW
    GW --> AUTH & CAT & RDR & CIR & BIL
    CIR -. HTTP nội bộ: eligibility .-> RDR
    CIR -. HTTP nội bộ: get_book .-> CAT
    CIR == "loan.returned_late<br/>loan.item_lost" ==> MQ
    MQ == consume ==> BIL
```

Người đọc **chỉ đọc** dữ liệu của mình, trừ hai thao tác ghi: **tự đăng ký tài
khoản** và **đặt chỗ / hủy đặt chỗ**. Mượn, trả, gia hạn, nộp phạt, cấp thẻ đều
do thủ thư làm tại quầy.

### Quyền của READER

| Service | Được làm | Bị chặn (403) |
|---|---|---|
| auth | đăng ký, đăng nhập, refresh, đăng xuất, xem tài khoản mình | quản trị `/users` |
| catalog | tra cứu sách, tác giả, NXB, danh mục | bản sao, kệ, mọi thao tác ghi |
| reader | hồ sơ, thẻ, PDF thẻ, tư cách mượn **của mình** | hồ sơ người khác, cấp / gia hạn / khóa thẻ |
| circulation | xem phiếu mượn, đặt chỗ của mình; đặt / hủy chỗ PENDING; xem nội quy | cho mượn, nhận trả, gia hạn, báo cáo |
| billing | xem khoản phạt, công nợ của mình | lập phạt, ghi nộp tiền, miễn phạt, đối soát |

"Của mình" được kiểm ở tầng service: so `reader_id` trong JWT với tài nguyên.

---

## 2. Vòng đời của người đọc trong hệ thống

```mermaid
flowchart TD
    S([Bắt đầu]) --> REG[Tự đăng ký tài khoản<br/>auth: POST /register]
    REG --> DESK[Ra quầy: thủ thư lập hồ sơ + cấp thẻ<br/>reader-service]
    DESK --> LOGIN[Đăng nhập<br/>auth: POST /login<br/>JWT có reader_id]
    LOGIN --> BROWSE[Tra cứu sách<br/>catalog: GET /books]
    BROWSE --> Q{Còn bản<br/>trên kệ?}
    Q -- Còn --> BORROW[Đến quầy mượn<br/>thủ thư: POST /loans]
    Q -- Hết --> RES[Đặt chỗ<br/>circulation: POST /reservations]
    RES --> WAIT[Theo dõi hàng chờ<br/>GET /reservations]
    WAIT --> READY{READY?}
    READY -- Có, sách giữ ở quầy --> BORROW
    READY -- Không muốn chờ --> CANCEL[Hủy chỗ PENDING<br/>POST /reservations/:id/cancel]
    BORROW --> TRACK[Theo dõi phiếu mượn<br/>GET /loans]
    TRACK --> RET[Trả sách tại quầy<br/>thủ thư: POST /returns]
    RET --> LATE{Trễ hạn<br/>hoặc mất?}
    LATE -- Không --> BROWSE
    LATE -- Có --> FINE[Billing tự lập phạt qua event<br/>Người đọc xem: GET /fines]
    FINE --> PAY[Nộp tiền tại quầy<br/>thủ thư: POST /fines/:id/payments]
    PAY --> BROWSE
```

Các bước tô chữ "thủ thư" là người đọc có mặt nhưng **thủ thư gọi API**.

---

## 3. Chi tiết từng luồng

### 3.1 Đăng ký và đăng nhập (auth-service)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    participant GW as Gateway
    participant AU as auth-service
    participant DB as auth DB

    U->>GW: POST /api/auth/register {username, password, ...}
    GW->>AU: forward (public)
    AU->>DB: INSERT users + gán role READER
    AU-->>U: 201 UserOut

    Note over U,AU: Thủ thư lập hồ sơ bạn đọc gắn user_id ở reader-service,<br/>từ đó token mới có reader_id

    U->>GW: POST /api/auth/login {username, password}
    GW->>AU: forward (public)
    AU->>DB: kiểm mật khẩu, tìm reader_id theo user_id
    AU->>DB: lưu refresh token (hash)
    AU-->>U: 200 {access_token (có reader_id, roles=[READER]), refresh_token}

    U->>AU: POST /api/auth/refresh {refresh_token}
    alt token hợp lệ
        AU->>DB: thu hồi token cũ, cấp cặp mới (xoay vòng)
        AU-->>U: 200 cặp token mới
    else token đã thu hồi mà vẫn bị dùng lại
        AU->>DB: thu hồi MỌI refresh token của tài khoản
        AU-->>U: 401 token_reused
    end

    U->>AU: POST /api/auth/logout (Bearer)
    AU->>DB: thu hồi refresh token
    AU-->>U: 204
```

### 3.2 Tra cứu sách (catalog-service)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    participant GW as Gateway
    participant CA as catalog-service
    participant DB as catalog DB

    U->>GW: GET /api/catalog/categories (Bearer)
    GW->>CA: forward
    CA-->>U: 200 cây danh mục (≤ 3 cấp)

    U->>GW: GET /api/catalog/books?q=...&category_id=...
    GW->>CA: forward
    CA->>CA: kiểm JWT (AnyUser)
    CA->>DB: SELECT books JOIN authors... LIMIT/OFFSET
    CA-->>U: 200 Page[BookOut]

    U->>GW: GET /api/catalog/books/{id}
    CA->>DB: SELECT book + đếm bản sao theo trạng thái
    CA-->>U: 200 BookDetailOut (available_copies, ...)

    U->>GW: GET /api/catalog/books/{id}/copies
    CA-->>U: 403 (chỉ thủ thư xem bản sao)
```

### 3.3 Xem hồ sơ và thẻ thư viện (reader-service)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    participant GW as Gateway
    participant RS as reader-service
    participant DB as reader DB

    U->>GW: GET /api/readers/me (Bearer)
    GW->>RS: forward
    RS->>RS: lấy reader_id từ JWT
    alt JWT chưa có reader_id
        RS-->>U: 404 chưa có hồ sơ bạn đọc
    else
        RS->>DB: SELECT reader + cards
        RS-->>U: 200 ReaderDetailOut
    end

    U->>GW: GET /api/readers/{reader_id}/card.pdf
    RS->>RS: ensure_can_view: reader_id == JWT.reader_id ?
    alt của mình
        RS->>DB: SELECT reader + thẻ hiện hành
        RS-->>U: 200 application/pdf
    else người khác
        RS-->>U: 403 forbidden
    end

    U->>GW: GET /api/readers/{reader_id}/eligibility
    RS-->>U: 200 {eligible, reader_type, ...}
```

### 3.4 Đặt chỗ sách đã hết trên kệ (circulation → reader, catalog)

Luồng phức tạp nhất mà người đọc tự gọi được — circulation phải hỏi hai
service khác trước khi ghi.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    participant GW as Gateway
    participant CI as circulation-service
    participant RS as reader-service
    participant CA as catalog-service
    participant DB as circulation DB

    U->>GW: POST /api/circulation/reservations {book_id}
    GW->>CI: forward (Bearer)
    CI->>CI: _reader_for: READER chỉ đặt cho chính mình (JWT.reader_id)

    CI->>RS: GET /api/readers/{id}/eligibility (chuyển tiếp JWT)
    RS-->>CI: {eligible, reader_type}
    alt thẻ không hiệu lực
        CI-->>U: 409 card_invalid
    end

    CI->>CA: GET /api/catalog/books/{book_id}
    CA-->>CI: {available_copies}
    alt available_copies > 0
        CI-->>U: 409 book_available (đến quầy mượn luôn)
    end

    CI->>DB: SELECT policy theo reader_type
    CI->>DB: COUNT đặt chỗ đang hoạt động
    alt vượt max_reservations
        CI-->>U: 409 reservation_limit_reached
    end

    CI->>DB: INSERT reservation (PENDING)
    alt trùng ux_reservations_active
        CI-->>U: 409 already_reserved
    else
        CI->>DB: COMMIT
        CI-->>U: 201 ReservationOut {status: PENDING, queue_position}
    end
```

Sau đó, khi một bản sao được trả, circulation chuyển lượt đầu hàng sang
**READY** và giữ bản sao ở quầy (`RESERVED` bên catalog) trong `HOLD_DAYS`.
Người đọc thấy trạng thái đó qua `GET /reservations`.

### 3.5 Theo dõi và hủy đặt chỗ

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    participant CI as circulation-service
    participant DB as circulation DB

    U->>CI: GET /api/circulation/reservations
    CI->>DB: SELECT ... WHERE reader_id = JWT.reader_id
    CI-->>U: 200 Page[ReservationOut] (queue_position nếu PENDING)

    U->>CI: POST /api/circulation/reservations/{id}/cancel
    CI->>DB: SELECT ... FOR UPDATE
    alt không phải của mình
        CI-->>U: 404 not_found
    else đã FULFILLED / CANCELLED / EXPIRED
        CI-->>U: 409 reservation_closed
    else READY (sách đang giữ ở quầy)
        CI-->>U: 403 liên hệ thủ thư để hủy
    else PENDING
        CI->>DB: UPDATE status=CANCELLED WHERE status='PENDING'
        CI->>DB: COMMIT
        CI-->>U: 200 ReservationOut {status: CANCELLED}
    end
```

### 3.6 Xem phiếu mượn và nội quy (circulation-service)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    participant CI as circulation-service
    participant DB as circulation DB

    U->>CI: GET /api/circulation/policies
    CI-->>U: 200 nội quy theo loại bạn đọc (số cuốn, số ngày, phạt/ngày)

    U->>CI: GET /api/circulation/loans?status=...
    CI->>CI: READER → ép lọc reader_id = JWT.reader_id
    CI->>DB: SELECT loans + loan_items
    CI-->>U: 200 Page[LoanOut] (due_date từng cuốn)

    U->>CI: GET /api/circulation/loans/{id}
    CI-->>U: 200 LoanOut (hoặc 404 nếu không phải của mình)
```

### 3.7 Phạt: sinh tự động qua event, người đọc chỉ xem (billing-service)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người đọc
    actor L as Thủ thư
    participant CI as circulation-service
    participant MQ as RabbitMQ
    participant BI as billing-service
    participant DB as billing DB

    rect rgba(128,128,128,0.08)
    Note over L,BI: Nền — người đọc trả sách trễ / làm mất tại quầy
    L->>CI: POST /api/circulation/returns {copy_id, lost?}
    CI-->>L: 200 ReturnOut (days_late, tiền phạt ước tính)
    CI-)MQ: loan.returned_late / loan.item_lost
    MQ-)BI: consume
    BI->>DB: INSERT fine (OVERDUE / LOST, UNPAID)
    end

    U->>BI: GET /api/billing/fines (Bearer)
    BI->>BI: READER → lọc reader_id = JWT.reader_id
    BI->>DB: SELECT fines
    BI-->>U: 200 Page[FineOut]

    U->>BI: GET /api/billing/fines/{id}
    BI-->>U: 200 FineDetailOut (kèm lịch sử nộp tiền)

    U->>BI: GET /api/billing/readers/{reader_id}/outstanding
    BI-->>U: 200 tổng công nợ còn lại

    Note over U,L: Nộp tiền: người đọc trả tại quầy,<br/>thủ thư gọi POST /fines/{id}/payments → đủ tiền tự chuyển PAID
```

---

## 4. Bảng endpoint người đọc dùng được

| # | Method | Path | Service | Ghi chú |
|---|---|---|---|---|
| 1 | POST | `/api/auth/register` | auth | public |
| 2 | POST | `/api/auth/login` | auth | public |
| 3 | POST | `/api/auth/refresh` | auth | public, xoay vòng token |
| 4 | POST | `/api/auth/logout` | auth | |
| 5 | GET | `/api/auth/me` | auth | |
| 6 | GET | `/api/catalog/books` | catalog | tìm kiếm, phân trang |
| 7 | GET | `/api/catalog/books/{id}` | catalog | kèm số bản theo trạng thái |
| 8 | GET | `/api/catalog/authors[/{id}]` | catalog | |
| 9 | GET | `/api/catalog/publishers[/{id}]` | catalog | |
| 10 | GET | `/api/catalog/categories[/{id}]` | catalog | |
| 11 | GET | `/api/readers/me` | reader | |
| 12 | GET | `/api/readers/{id}` | reader | chỉ của mình |
| 13 | GET | `/api/readers/{id}/cards` | reader | chỉ của mình |
| 14 | GET | `/api/readers/{id}/card.pdf` | reader | chỉ của mình |
| 15 | GET | `/api/readers/{id}/eligibility` | reader | chỉ của mình |
| 16 | GET | `/api/circulation/loans[/{id}]` | circulation | chỉ của mình |
| 17 | POST | `/api/circulation/reservations` | circulation | gọi reader + catalog |
| 18 | GET | `/api/circulation/reservations[/{id}]` | circulation | chỉ của mình |
| 19 | POST | `/api/circulation/reservations/{id}/cancel` | circulation | chỉ PENDING |
| 20 | GET | `/api/circulation/policies` | circulation | |
| 21 | GET | `/api/billing/fines[/{id}]` | billing | chỉ của mình |
| 22 | GET | `/api/billing/readers/{id}/outstanding` | billing | chỉ của mình |
