from fastapi import APIRouter, Request, Depends, HTTPException, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse

from db import getDB
from auth import chkLogin

router = APIRouter()
templates = Jinja2Templates(directory="templates")
# ==========================================
# 管理員查看所有人的預約與借用紀錄
# ==========================================

@router.get("/history")
async def admin_booking_history(
    request: Request,
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        # 1. 查詢所有教室預約、駁回原因及鑰匙紀錄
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

                b.key_borrowed_at,
                b.key_borrowed_by,
                kbu.name AS key_borrowed_admin,

                b.key_returned_at,
                b.key_returned_by,
                kru.name AS key_returned_admin,
                b.key_return_note

            FROM space_bookings b
            JOIN rooms r ON b.room_id = r.id
            JOIN users u ON b.user_id = u.id

            LEFT JOIN users kbu
                ON b.key_borrowed_by = kbu.id

            LEFT JOIN users kru
                ON b.key_returned_by = kru.id

            ORDER BY b.start_time DESC
        """)

        bookings = await cursor.fetchall()

        # 2. 查詢所有物品借用及歸還紀錄
        await cursor.execute("""
            SELECT
                bi.id,
                b.id AS booking_id,
                i.name AS item_name,
                bi.quantity,

                b.start_time,
                b.end_time,
                b.status AS booking_status,

                bi.borrowed_at,
                bi.borrowed_by,
                bu.name AS borrowed_admin,

                bi.returned_at,
                bi.returned_by,
                ru.name AS returned_admin,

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

            LEFT JOIN users bu
                ON bi.borrowed_by = bu.id

            LEFT JOIN users ru
                ON bi.returned_by = ru.id

            ORDER BY b.created_at DESC, bi.id DESC
        """)

        records = await cursor.fetchall()

    # 3. 將物品紀錄整合到對應的預約
    booking_map = {}

    for booking in bookings:
        booking["items"] = []
        booking_map[booking["booking_id"]] = booking

    for record in records:
        booking_id = record["booking_id"]

        if booking_id in booking_map:
            booking_map[booking_id]["items"].append(record)

    # 4. 顯示管理員歷史紀錄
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
