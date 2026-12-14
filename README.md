# IM Space｜暨大資管 空間與排課系統

國立暨南國際大學資訊管理學系「軟體工程」期末專案。  
將過去分散的 **教室空間查詢**、**空間與物品預約借用**、**教師課程排課** 三大流程整合在單一 Web 系統，並透過統一的帳號權限與 PostgreSQL 資料庫實現跨模組即時資料串接。

---

## 組員分工表

| 組員 | 負責模組 | 主要負責內容 | 相關程式與資料表 |
| :--- | :--- | :--- | :--- |
| **何彥緻 (`Yanzh-Ho`)** | 系統核心架構、<br>共用帳號管理、<br>課程排課模組 | • FastAPI 主程式、Session 權限驗證與資料庫連線池建置<br>• 共用登入／註冊／登出與管理員帳號審核機制<br>• 匯入 115-1 資管系全系課表（含 `t01`～`t13` 教師課程）<br>• 條列式／週課表一鍵切換、拖曳調課、自動衝堂檢查<br>• 依樓層連動選擇現有教室、課程清單篩選與 Excel (CSV) 匯出 | `main.py`、`auth.py`、`db.py`<br>`routes/account.py`<br>`routes/course.py`<br>`templates/account/*`、`templates/course/*`<br>`sql/00_core.sql`、`sql/30_course.sql` |
| **littleApple0228** | 空間查詢與導覽模組 | • 管理學院 `B1`～`4F` 各樓層空間資料建置與平面圖定位<br>• 空間平面圖右下角放大／縮小與拖曳平移互動功能<br>• 地圖圓點滑鼠懸浮預覽視窗（顯示教室照片、人數、設備與介紹）<br>• Pannellum 360° 全景導覽與教室每週固定課表整合<br>• 管理員新增／編輯／刪除教室（平面圖點擊座標、限制 PNG／JPG 上傳） | `routes/space.py`<br>`templates/space/list.html`<br>`templates/space/detail.html`<br>`templates/space/form.html`<br>`sql/01_space.sql`、`static/floorplan_*.png` |
| **YuJhen Hsieh** | 預約與物品借用模組 | • 可預約空間清單與教室週行事曆視覺化（早 8 至晚 9）<br>• 串接排課課表顯示「上課中」時段並於送出時檢查衝堂<br>• 空間預約申請與可借用物品勾選、個人預約與借用紀錄查詢<br>• 管理員四狀態審核分頁（審核中／已通過未歸還／已通過已歸還／未通過）<br>• 預約核准／填寫原因退回、教室鑰匙與借用器材領出／歸還備註管理 | `routes/booking.py`<br>`routes/admin_booking.py`<br>`templates/space.html`、`templates/space_calendar.html`<br>`templates/booking_form.html`、`templates/booking_history.html`<br>`templates/admin_booking.html`、`sql/02_booking.sql` |

---

## 系統功能介紹

### 1. 共用帳號與權限控管（`account`）
- **註冊與審核**：新使用者可註冊為「學生」或「老師」，帳號預設為 `approved = false`（待審核），須由管理員於 `/account/admin` 審核通過後方可登入。
- **統一登入與導覽切換**：登入後將使用者資訊寫入 Session，頂部導覽列依身分動態顯示對應功能；未登入訪客導向登入頁，越權存取（如學生進入排課後台）會跳出提示並導回。

### 2. 空間查詢與導覽（`space`）
- **公開查詢（免登入）**：提供 `B1`～`4F` 樓層切換、平面圖右下角縮放控制（`50%`～`300%`）與拖曳平移。
- **懸浮照片與資訊預覽**：滑鼠移至平面圖圓點即顯示該教室照片、樓層、容納人數、設備與說明；下方亦列出同樓層完整教室卡片。
- **360° 全景與預約串接**：點入教室詳情頁可拖曳瀏覽 360° 環景，下方顯示每週固定上課時段；頁面右上角提供 **「預約這間」** 按鈕，可直接連往該教室預約週行事曆。
- **教室後台管理（管理員）**：可點擊平面圖自動取得 `X/Y` 座標，360° 照片上傳限制為 `.png`、`.jpg`、`.jpeg` 格式。

### 3. 預約與物品借用（`booking` & `admin_booking`）
- **週行事曆整合**：以顏色區分 `上課中`（藍底，來自 `courses` 表）、`可預約`（綠底）、`已核准`（紅底）、`審核中`（黃底）與 `已拒絕／已取消`。
- **預約與器材申請**：點選空檔可直接帶入日期與開始時間，可同時勾選多項借用物品並填寫數量；送出時後端會以交易驗證同時檢查是否與正課衝堂、與既有預約重疊或超過物品庫存。
- **管理員審核與領還紀錄**：支援依「審核中／已通過（未完成歸還）／已通過（已完成歸還）／未通過」分頁檢視，可執行核准、填寫退回原因退回，以及登記教室鑰匙與借用物品的借出／歸還時間、管理員與歸還備註。

### 4. 課程排課（`course`）
- **條列式／課表切換**：教師登入 `/course/` 可查看個人課程，管理員可檢視全系課程（已匯入 115-1 資管系 `t01`～`t13` 教師課表）；支援依教師、星期、年級與關鍵字篩選，並可於同頁面一鍵切換「條列式」或「課表」檢視。
- **依樓層選取教室**：新增與編輯課程時，教室欄位限制為「先選樓層、再選該樓層現有教室」兩段式連動下拉選單，後端亦驗證教室必須存在於 `rooms` 資料表中。
- **拖曳調課與衝堂檢查**：課表模式下可直接拖曳課程方塊變更星期與開始節次（維持原節數），並於 `/course/conflicts` 集中列出同教室或同老師衝堂清單，亦支援依目前篩選條件匯出 UTF-8 BOM CSV（Excel 相容）。

---

## 跨模組整合說明

| 整合項目 | 整合方式 |
| :--- | :--- |
| **共用帳號與權限** | 全系統統一透過 `auth.py` 的 `chkLogin()` 與 `currentUser()` 讀取 Session，並共用 `users` 資料表。 |
| **空間查詢 × 課程排課** | 教室詳情頁（`/space/{room_id}`）依 `room_code` 查詢 `courses` 表，即時顯示每週固定上課時段。 |
| **空間查詢 × 預約借用** | 教室詳情頁點擊「預約這間」可直接跳轉至該教室的週行事曆（`/space/{room_id}/calendar`）。 |
| **預約借用 × 課程排課** | 週行事曆與 `POST /booking/{room_id}/create` 會即時比對 `courses` 表，標示「上課中」並阻擋與正課重疊的預約。 |
| **預約借用 × 空間資料** | 預約紀錄、週行事曆與管理員審核全部統一關聯 `rooms` 表顯示教室編號與名稱。 |

---

## 技術架構與專案結構

- **後端框架**：Python 3.11+、FastAPI、Starlette (`SessionMiddleware`)、Uvicorn
- **樣板引擎**：Jinja2
- **資料庫**：PostgreSQL + `psycopg` / `psycopg_pool` (`AsyncConnectionPool`)
- **前端與套件**：HTML / CSS (`static/style.css`)、Vanilla JavaScript、Pannellum 2.5.6（360° 全景）

```text
ncnuim-space-system/
├── main.py                  # FastAPI 應用程式入口與路由掛載
├── db.py                    # PostgreSQL 非同步連線池設定
├── db_config.example.py     # 資料庫連線字串範例
├── auth.py                  # Session 登入與角色權限驗證
├── routes/
│   ├── account.py           # 登入、註冊、登出、管理員帳號審核
│   ├── space.py             # 空間查詢、樓層平面圖、360°、教室 CRUD
│   ├── booking.py           # 空間／物品預約申請與個人紀錄
│   ├── admin_booking.py     # 管理員預約審核、鑰匙與物品領還管理
│   └── course.py            # 課程 CRUD、條列／課表切換、拖曳、衝堂、匯出
├── templates/               # 各模組 Jinja2 HTML 模板
├── static/                  # 共用樣式、系徽、各樓層平面圖、360° 照片
└── sql/
    ├── 00_core.sql          # users 使用者資料表與測試帳號
    ├── 01_space.sql         # rooms 管院空間資料表與預設教室
    ├── 02_booking.sql       # items、space_bookings、booking_items 與預設物品
    └── 30_course.sql        # courses 課程資料表與 115-1 資管系課表
```

---

## 安裝與操作方式

### 1. 環境準備與套件安裝
```bash
git clone https://github.com/Yanzh-Ho/ncnuim-space-system.git
cd ncnuim-space-system
pip install fastapi uvicorn jinja2 psycopg psycopg-binary psycopg-pool python-multipart itsdangerous
```

### 2. 設定資料庫與匯入 SQL
1. 建立 PostgreSQL 資料庫（例如 `im_space`）。
2. 複製設定範例檔並填入本地資料庫連線字串：
   ```bash
   cp db_config.example.py db_config.py
   ```
   編輯 `db_config.py`：
   ```python
   DB_URL = "postgresql://postgres:<your_password>@localhost:5432/im_space"
   ```
3. 依序執行 `sql/` 目錄下的 SQL 腳本建立資料表與預設資料：
   1. `sql/00_core.sql`
   2. `sql/01_space.sql`
   3. `sql/02_booking.sql`
   4. `sql/30_course.sql`

### 3. 啟動系統
- **一般啟動（macOS / Linux）**：
  ```bash
  uvicorn main:app --reload
  ```
- **Windows 啟動建議**（`psycopg` 非同步連線池需搭配 `SelectorEventLoop`）：
  ```powershell
  python -c "import asyncio, uvicorn; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); s = uvicorn.Server(uvicorn.Config('main:app', host='127.0.0.1', port=8000)); asyncio.run(s.serve())"
  ```
- 啟動後開啟瀏覽器前往 `http://127.0.0.1:8000`。

### 4. 本地開發預設測試帳號（由 `sql/00_core.sql` 與 `sql/30_course.sql` 建立）

| 角色 | 帳號 | 密碼 | 說明 |
| :--- | :--- | :--- | :--- |
| 管理員 | `admin` | `123` | 帳號審核、教室管理、預約審核與領還管理、全系排課 |
| 老師 | `t01`～`t13`、`teacher1`、`teacher2` | `123` | 課程排課（`t01`～`t13` 含 115-1 資管系課程）、空間預約 |
| 學生 | `student1` | `123` | 空間查詢、預約借用與個人紀錄查詢 |
| 待審核範例 | `newuser` | `123` | 尚未通過審核之帳號（供測試審核流程） |

---

## 已知限制與未來改進方向

- **密碼與驗證安全**：目前為開發展示階段，測試帳號密碼採明碼儲存且無實作忘記密碼／Email 驗證機制；未來可改用 `bcrypt` / `argon2` 雜湊密碼並整合寄信通知。
- **通知機制**：預約核准或退回目前顯示於系統紀錄頁面，後續可加上 Email 或即時通知提醒申請人。
- **行動裝置最佳化**：空間平面圖與週課表目前以桌面瀏覽體驗為主，未來可針對手機小螢幕進一步最佳化版面。
