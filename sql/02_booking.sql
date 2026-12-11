```sql
-- ============================================
-- 02_booking.sql
-- 預約借用模組資料表
-- ============================================

-- 1. 可借用物品資料表
CREATE TABLE IF NOT EXISTS items (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    total_quantity INTEGER NOT NULL DEFAULT 1,
    available BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT items_total_quantity_check
        CHECK (total_quantity >= 0)
);


-- 2. 空間預約資料表
CREATE TABLE IF NOT EXISTS space_bookings (
    id SERIAL PRIMARY KEY,
    room_id INTEGER NOT NULL,
    user_id VARCHAR(20) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    purpose TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    review_comment TEXT,
    reviewed_by VARCHAR(20),
    reviewed_at TIMESTAMP,

    -- 鑰匙借用與歸還紀錄
    key_borrowed_at TIMESTAMP,
    key_borrowed_by VARCHAR(20),
    key_returned_at TIMESTAMP,
    key_returned_by VARCHAR(20),
    key_return_note TEXT,

    CONSTRAINT fk_booking_room
        FOREIGN KEY (room_id) REFERENCES rooms(id),

    CONSTRAINT fk_booking_user
        FOREIGN KEY (user_id) REFERENCES users(id),

    CONSTRAINT fk_key_borrowed_by
        FOREIGN KEY (key_borrowed_by) REFERENCES users(id),

    CONSTRAINT fk_key_returned_by
        FOREIGN KEY (key_returned_by) REFERENCES users(id),

    CONSTRAINT chk_booking_time
        CHECK (end_time > start_time),

    CONSTRAINT chk_booking_status
        CHECK (status IN (
            'pending',
            'approved',
            'rejected',
            'cancelled'
        ))
);

-- 舊版資料庫補上鑰匙欄位（表已經存在時使用）
ALTER TABLE space_bookings
    ADD COLUMN IF NOT EXISTS key_borrowed_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS key_borrowed_by VARCHAR(20),
    ADD COLUMN IF NOT EXISTS key_returned_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS key_returned_by VARCHAR(20),
    ADD COLUMN IF NOT EXISTS key_return_note TEXT;
-- 3. 預約物品明細資料表
CREATE TABLE IF NOT EXISTS booking_items (
    id SERIAL PRIMARY KEY,
    booking_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    borrowed_at TIMESTAMP,
    borrowed_by VARCHAR(20),
    returned_at TIMESTAMP,
    returned_by VARCHAR(20),
    return_note TEXT,

    CONSTRAINT booking_items_booking_id_fkey
        FOREIGN KEY (booking_id)
        REFERENCES space_bookings(id)
        ON DELETE CASCADE,

    CONSTRAINT booking_items_item_id_fkey
        FOREIGN KEY (item_id)
        REFERENCES items(id),

    CONSTRAINT booking_items_quantity_check
        CHECK (quantity > 0),

    CONSTRAINT booking_items_booking_id_item_id_key
        UNIQUE (booking_id, item_id)
);


-- 4. 初始化物品資料
INSERT INTO items (id, name, total_quantity, available)
VALUES
    (1, '投影機', 5, TRUE),
    (2, '麥克風', 10, TRUE),
    (3, '筆記型電腦', 5, TRUE),
    (4, '延長線', 10, TRUE),
    (5, '白板筆', 20, TRUE)
ON CONFLICT (id) DO NOTHING;


-- 5. 同步物品資料表自動遞增序號
SELECT setval(
    pg_get_serial_sequence('items', 'id'),
    COALESCE((SELECT MAX(id) FROM items), 1),
    EXISTS (SELECT 1 FROM items)
);
```