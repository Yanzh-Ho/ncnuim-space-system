
from fastapi import APIRouter, Request, Depends, HTTPException, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse

from db import getDB
from auth import chkLogin

router = APIRouter()
templates = Jinja2Templates(directory="templates")


# ==========================================
# 管理員查看預約
# ==========================================

@router.get("/bookings")
async def admin_booking_list(
    request: Request,
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        await cursor.execute("""
            SELECT
                b.id,
                b.room_id,
                r.room_code,
                r.room_name AS space_name,
                r.floor AS location,
                u.name AS applicant,
                b.start_time,
                b.end_time,
                b.purpose,
                b.status,
                b.review_comment,
                b.created_at,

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

            WHERE b.status IN ('pending', 'approved', 'rejected')

            ORDER BY
                CASE
                    WHEN b.status = 'pending' THEN 1
                    WHEN b.status = 'approved' THEN 2
                    WHEN b.status = 'rejected' THEN 3
                END,
                b.created_at DESC
        """)

        bookings = await cursor.fetchall()

        for booking in bookings:

            await cursor.execute("""
                SELECT
                    bi.id AS booking_item_id,
                    bi.item_id,
                    i.name AS item_name,
                    bi.quantity,

                    bi.borrowed_at,
                    bi.borrowed_by,
                    bu.name AS borrowed_admin,

                    bi.returned_at,
                    bi.returned_by,
                    ru.name AS returned_admin,

                    bi.return_note

                FROM booking_items bi
                JOIN items i ON bi.item_id = i.id

                LEFT JOIN users bu
                    ON bi.borrowed_by = bu.id

                LEFT JOIN users ru
                    ON bi.returned_by = ru.id

                WHERE bi.booking_id = %s

                ORDER BY i.id
            """, (booking["id"],))

            booking["items"] = await cursor.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="admin_booking.html",
        context={
            "bookings": bookings,
            "user": user
        }
    )


# ==========================================
# 管理員核准預約
# ==========================================

@router.post("/bookings/{booking_id}/approve")
async def approve_booking(
    booking_id: int,
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        await cursor.execute("""
            UPDATE space_bookings
            SET
                status = 'approved',
                reviewed_by = %s,
                reviewed_at = CURRENT_TIMESTAMP,
                review_comment = NULL
            WHERE id = %s
              AND status = 'pending'
        """, (user["id"], booking_id))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="找不到待審核的預約，或此預約已經處理"
            )

    await db.commit()

    return JSONResponse({
        "success": True,
        "message": "預約已核准"
    })


# ==========================================
# 管理員拒絕預約
# ==========================================

@router.post("/bookings/{booking_id}/reject")
async def reject_booking(
    booking_id: int,
    review_comment: str = Form(...),
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    if not review_comment.strip():
        raise HTTPException(
            status_code=400,
            detail="請填寫拒絕原因"
        )

    async with db.cursor() as cursor:

        await cursor.execute("""
            UPDATE space_bookings
            SET
                status = 'rejected',
                review_comment = %s,
                reviewed_by = %s,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE id = %s
              AND status = 'pending'
        """, (
            review_comment.strip(),
            user["id"],
            booking_id
        ))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="找不到待審核的預約，或此預約已經處理"
            )

    await db.commit()

    return JSONResponse({
        "success": True,
        "message": "預約已拒絕"
    })


# ==========================================
# 管理員借出教室鑰匙
# ==========================================

@router.post("/bookings/{booking_id}/key/borrow")
async def borrow_key(
    booking_id: int,
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        await cursor.execute("""
            UPDATE space_bookings
            SET
                key_borrowed_at = CURRENT_TIMESTAMP,
                key_borrowed_by = %s
            WHERE id = %s
              AND status = 'approved'
              AND key_borrowed_at IS NULL
              AND key_returned_at IS NULL
        """, (user["id"], booking_id))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail="鑰匙領用失敗，請確認預約狀態或鑰匙是否已借出"
            )

    await db.commit()

    return JSONResponse({
        "success": True,
        "message": "鑰匙已借出"
    })


# ==========================================
# 管理員歸還教室鑰匙
# ==========================================

@router.post("/bookings/{booking_id}/key/return")
async def return_key(
    booking_id: int,
    return_note: str = Form(""),
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        await cursor.execute("""
            UPDATE space_bookings
            SET
                key_returned_at = CURRENT_TIMESTAMP,
                key_returned_by = %s,
                key_return_note = %s
            WHERE id = %s
              AND status = 'approved'
              AND key_borrowed_at IS NOT NULL
              AND key_returned_at IS NULL
        """, (
            user["id"],
            return_note.strip(),
            booking_id
        ))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail="鑰匙歸還失敗，請確認鑰匙是否已借出或已歸還"
            )

    await db.commit()

    return JSONResponse({
        "success": True,
        "message": "鑰匙已歸還"
    })


# ==========================================
# 管理員借出物品
# ==========================================

@router.post("/bookings/items/{booking_item_id}/borrow")
async def borrow_item(
    booking_item_id: int,
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        await cursor.execute("""
            UPDATE booking_items bi
            SET
                borrowed_at = CURRENT_TIMESTAMP,
                borrowed_by = %s
            FROM space_bookings b
            WHERE bi.booking_id = b.id
              AND bi.id = %s
              AND b.status = 'approved'
              AND bi.borrowed_at IS NULL
              AND bi.returned_at IS NULL
        """, (user["id"], booking_item_id))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail="物品領用失敗，請確認預約狀態或物品是否已借出"
            )

    await db.commit()

    return JSONResponse({
        "success": True,
        "message": "物品已借出"
    })


# ==========================================
# 管理員歸還物品
# ==========================================

@router.post("/bookings/items/{booking_item_id}/return")
async def return_item(
    booking_item_id: int,
    return_note: str = Form(""),
    user=Depends(chkLogin("admin")),
    db=Depends(getDB)
):
    async with db.cursor() as cursor:

        await cursor.execute("""
            UPDATE booking_items bi
            SET
                returned_at = CURRENT_TIMESTAMP,
                returned_by = %s,
                return_note = %s
            FROM space_bookings b
            WHERE bi.booking_id = b.id
              AND bi.id = %s
              AND b.status = 'approved'
              AND bi.borrowed_at IS NOT NULL
              AND bi.returned_at IS NULL
        """, (
            user["id"],
            return_note.strip(),
            booking_item_id
        ))

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail="物品歸還失敗，請確認物品是否已借出或已歸還"
            )

    await db.commit()

    return JSONResponse({
        "success": True,
        "message": "物品已歸還"
    })
