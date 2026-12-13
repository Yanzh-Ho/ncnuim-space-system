
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from datetime import datetime

from db import getDB
from auth import chkLogin

router = APIRouter()
templates = Jinja2Templates(directory="templates")


# ==========================================
# 預約申請頁面
# ==========================================

@router.get("/{room_id}/new")
async def booking_form(
    room_id: int,
    request: Request,
    user=Depends(chkLogin()),
    db=Depends(getDB)
):
    booking_date = request.query_params.get("date")
    start_time = request.query_params.get("start_time")

    async with db.cursor() as cursor:

        # 查詢教室（改用 rooms）
        await cursor.execute("""
            SELECT
                id,
                room_code,
                room_name AS name,
                floor AS location,
                capacity
            FROM rooms
            WHERE id = %s
        """, (room_id,))

        room = await cursor.fetchone()

        if room is None:
            raise HTTPException(
                status_code=404,
                detail="找不到此教室"
            )

        # 查詢可借用物品
        await cursor.execute("""
            SELECT id, name, total_quantity
            FROM items
            WHERE available = TRUE
              AND total_quantity > 0
            ORDER BY id
        """)

        items = await cursor.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="booking_form.html",
        context={
            "space": room,
            "room": room,
            "user": user,
            "booking_date": booking_date,
            "start_time": start_time,
            "items": items
        }
    )


# ==========================================
# 送出預約申請
# ==========================================

@router.post("/{room_id}/create")
async def create_booking(
    room_id: int,
    request: Request,
    booking_date: str = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    purpose: str = Form(...),
    user=Depends(chkLogin()),
    db=Depends(getDB)
):
    # 取得使用者勾選的物品
    form_data = await request.form()
    selected_items = form_data.getlist("item_ids")

    # 檢查日期與時間格式
    try:
        start_datetime = datetime.strptime(
            f"{booking_date} {start_time}",
            "%Y-%m-%d %H:%M"
        )

        end_datetime = datetime.strptime(
            f"{booking_date} {end_time}",
            "%Y-%m-%d %H:%M"
        )

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="日期或時間格式錯誤"
        )

    if end_datetime <= start_datetime:
        raise HTTPException(
            status_code=400,
            detail="結束時間必須晚於開始時間"
        )

    if not purpose.strip():
        raise HTTPException(
            status_code=400,
            detail="請填寫預約用途"
        )

    if start_datetime.date() < datetime.today().date():
        raise HTTPException(
            status_code=400,
            detail="不能預約過去的日期"
        )

    # 整理物品及數量
    booking_items = []

    for item_id_text in selected_items:
        try:
            item_id = int(item_id_text)
            quantity = int(
                form_data.get(f"quantity_{item_id}", "1")
            )

        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="物品編號或數量格式錯誤"
            )

        if quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="借用數量必須大於 0"
            )

        booking_items.append((item_id, quantity))

    if len(set(item_id for item_id, quantity in booking_items)) != len(booking_items):
        raise HTTPException(
            status_code=400,
            detail="物品不能重複選擇"
        )

    # 使用交易，確保教室預約和物品明細一起儲存
    async with db.transaction():
        async with db.cursor() as cursor:

           # 1. 確認教室存在並取得 room_code（改用 rooms）
            await cursor.execute("""
                SELECT id, room_code
                FROM rooms
                WHERE id = %s
            """, (room_id,))

            room = await cursor.fetchone()

            if room is None:
                raise HTTPException(
                    status_code=404,
                    detail="找不到此教室"
                )

            # 2. 檢查是否撞到上課時間（比對 courses 表）
            await cursor.execute("""
                SELECT title, start_time, end_time
                FROM courses
                WHERE room_code = %s
                  AND weekday = EXTRACT(ISODOW FROM %s::date)
                  AND start_time < %s::time
                  AND end_time > %s::time
                LIMIT 1
            """, (
                room["room_code"],
                start_datetime.date(),
                end_datetime.time(),
                start_datetime.time()
            ))

            course_conflict = await cursor.fetchone()

            if course_conflict:
                raise HTTPException(
                    status_code=409,
                    detail=f"此時段為上課時間（{course_conflict['title']}），無法預約"
                )

            # 3. 檢查教室預約時間是否衝突
            await cursor.execute("""
                SELECT id
                FROM space_bookings
                WHERE room_id = %s
                  AND status IN ('approved', 'pending')
                  AND start_time < %s
                  AND end_time > %s
                LIMIT 1
            """, (
                room_id,
                end_datetime,
                start_datetime
            ))
            booking_conflict = await cursor.fetchone()

            if booking_conflict:
             raise HTTPException(
                    status_code=409,
                    detail="此教室在該時段已有人預約"
             )

            # 檢查物品數量
            for item_id, quantity in booking_items:

                await cursor.execute("""
                    SELECT total_quantity
                    FROM items
                    WHERE id = %s
                      AND available = TRUE
                    FOR UPDATE
                """, (item_id,))

                item = await cursor.fetchone()

                if item is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"物品編號 {item_id} 不存在或未開放借用"
                    )

                # 計算相同時段已被預約的物品數量
                await cursor.execute("""
                    SELECT COALESCE(SUM(bi.quantity), 0) AS borrowed
                    FROM booking_items bi
                    JOIN space_bookings b
                      ON bi.booking_id = b.id
                    WHERE bi.item_id = %s
                      AND b.status IN ('approved', 'pending')
                      AND b.start_time < %s
                      AND b.end_time > %s
                """, (
                    item_id,
                    end_datetime,
                    start_datetime
                ))

                borrowed = await cursor.fetchone()

                remaining = (
                    item["total_quantity"] - borrowed["borrowed"]
                )

                if quantity > remaining:
                    raise HTTPException(
                        status_code=409,
                        detail=f"物品編號 {item_id} 數量不足，目前可借 {remaining} 件"
                    )

            # 新增教室預約（使用 room_id）
            await cursor.execute("""
                INSERT INTO space_bookings (
                    room_id,
                    user_id,
                    start_time,
                    end_time,
                    purpose,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, 'pending')
                RETURNING id
            """, (
                room_id,
                user["id"],
                start_datetime,
                end_datetime,
                purpose.strip()
            ))

            booking = await cursor.fetchone()
            booking_id = booking["id"]

            # 新增物品借用明細
            for item_id, quantity in booking_items:
                await cursor.execute("""
                    INSERT INTO booking_items (
                        booking_id,
                        item_id,
                        quantity
                    )
                    VALUES (%s, %s, %s)
                """, (
                    booking_id,
                    item_id,
                    quantity
                ))

    # 送出成功，返回教室週行事曆
    return RedirectResponse(
        url=f"/space/{room_id}/calendar",
        status_code=303
    )


# ==========================================
# 使用者查看自己的預約與借用紀錄
# ==========================================


@router.get("/history")
async def booking_history(
    request: Request,
    user=Depends(chkLogin()),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

                # 1. 查詢自己的教室預約紀錄
        await cursor.execute("""
            SELECT
                b.id AS booking_id,
                r.room_code || ' ' || r.room_name AS space_name,
                r.floor AS location,
                b.start_time,
                b.end_time,
                b.purpose,
                b.status,
                b.review_comment,

                -- 鑰匙借出與歸還紀錄
                b.key_borrowed_at,
                b.key_returned_at,
                b.key_return_note

            FROM space_bookings b
            JOIN rooms r ON b.room_id = r.id
            WHERE b.user_id = %s
            ORDER BY b.start_time DESC
        """, (user["id"],))

        bookings = await cursor.fetchall()

       

        # 2. 查詢自己的物品借用紀錄
        await cursor.execute("""
            SELECT
                bi.id,
                b.id AS booking_id,
                u.name AS applicant,
                i.name AS item_name,
                bi.quantity,
                b.start_time,
                b.end_time,
                b.status AS booking_status,
                bi.borrowed_at,
                bi.returned_at,
                bi.return_note,
                CASE
                    WHEN b.status = 'pending' THEN '待審核'
                    WHEN b.status = 'rejected' THEN '未核准'
                    WHEN bi.returned_at IS NOT NULL THEN '已歸還'
                    WHEN bi.borrowed_at IS NOT NULL THEN '借用中'
                    WHEN b.status = 'approved' THEN '待領取'
                    ELSE b.status
                END AS item_status
            FROM booking_items bi
            JOIN space_bookings b ON bi.booking_id = b.id
            JOIN items i ON bi.item_id = i.id
            JOIN users u ON b.user_id = u.id
            WHERE b.user_id = %s
            ORDER BY b.created_at DESC, bi.id DESC
        """, (user["id"],))

        records = await cursor.fetchall()

    # 3. 將物品紀錄依照 booking_id 放進對應的預約
    booking_map = {}

    for booking in bookings:
        booking["items"] = []
        booking_map[booking["booking_id"]] = booking

    for record in records:
        booking_id = record["booking_id"]

        if booking_id in booking_map:
            booking_map[booking_id]["items"].append(record)

    # 4. 顯示預約與借用紀錄
    return templates.TemplateResponse(
        request=request,
        name="booking_history.html",
        context={
            "bookings": bookings,
            "records": records,
            "user": user,
            "is_admin": False
        }
    )



# ==========================================
# 管理員查看所有人的預約與借用紀錄
# ==========================================

@router.get("/admin/history")
async def admin_booking_history(
    request: Request,
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

                # 1. 查詢所有教室預約紀錄
        await cursor.execute("""
            SELECT
                b.id AS booking_id,
                r.room_name AS space_name,
                r.floor AS location,
                b.start_time,
                b.end_time,
                b.purpose,
                b.status,
                b.review_comment,
                u.name AS applicant,

                -- 鑰匙借出與歸還紀錄
                b.key_borrowed_at,
                b.key_returned_at,
                b.key_return_note

            FROM space_bookings b
            JOIN rooms r ON b.room_id = r.id
            JOIN users u ON b.user_id = u.id
            ORDER BY b.start_time DESC
        """)

        bookings = await cursor.fetchall()

        # 2. 查詢所有物品借用紀錄
        await cursor.execute("""
            SELECT
                bi.id,
                b.id AS booking_id,
                u.name AS applicant,
                i.name AS item_name,
                bi.quantity,
                b.start_time,
                b.end_time,
                b.status AS booking_status,
                bi.borrowed_at,
                bi.returned_at,
                bi.return_note,
                CASE
                    WHEN b.status = 'pending' THEN '待審核'
                    WHEN b.status = 'rejected' THEN '未核准'
                    WHEN bi.returned_at IS NOT NULL THEN '已歸還'
                    WHEN bi.borrowed_at IS NOT NULL THEN '借用中'
                    WHEN b.status = 'approved' THEN '待領取'
                    ELSE b.status
                END AS item_status
            FROM booking_items bi
            JOIN space_bookings b ON bi.booking_id = b.id
            JOIN items i ON bi.item_id = i.id
            JOIN users u ON b.user_id = u.id
            ORDER BY b.created_at DESC, bi.id DESC
        """)

        records = await cursor.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="booking_history.html",
        context={
            "bookings": bookings,
            "records": records,
            "user": user,
            "is_admin": True
        }
    )
