import os
import shutil

from datetime import date, datetime, time, timedelta

from fastapi import (
    APIRouter,
    Depends,
    Request,
    Form,
    File,
    UploadFile,
    HTTPException
)

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from db import getDB
from auth import currentUser, chkLogin


router = APIRouter()
templates = Jinja2Templates(directory="templates")


# ============================================================
# 360 全景照片資料夾
# ============================================================

PANO_DIR = "static/pano"
os.makedirs(PANO_DIR, exist_ok=True)
ALLOWED_PANO_EXTS = {".png", ".jpg", ".jpeg"}
ALLOWED_PANO_TYPES = {"image/png", "image/jpeg"}


def savePanoUpload(pano_file: UploadFile, room_code: str, fallback_url: str):
    """驗證並儲存 360° 全景照片（僅限 PNG / JPG），若資料夾內已有同名圖片則直接沿用。"""
    if not (pano_file and pano_file.filename):
        return fallback_url, None

    orig_name = os.path.basename(pano_file.filename)
    ext = os.path.splitext(orig_name)[1].lower()
    content_type = (pano_file.content_type or "").lower()
    if ext not in ALLOWED_PANO_EXTS or (content_type and content_type not in ALLOWED_PANO_TYPES):
        return fallback_url, "僅允許上傳 PNG 或 JPG（JPEG）格式的照片檔"

    existing_path = os.path.join(PANO_DIR, orig_name)
    if os.path.exists(existing_path):
        return f"/static/pano/{orig_name}", None

    filename = f"{room_code}{ext}"
    filepath = os.path.join(PANO_DIR, filename)
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(pano_file.file, buffer)
    return f"/static/pano/{filename}", None


# ============================================================
# A. 組員原有功能：空間查詢、樓層、平面圖
# ============================================================

# 1. 空間查詢首頁
# 公開瀏覽，不需要登入
# 使用 rooms 資料表

@router.get("/")
async def spaceList(
    request: Request,
    floor: str = "2F",
    db=Depends(getDB),
    user=Depends(currentUser)
):

    if floor:
        cur = await db.execute(
            """
            SELECT *
            FROM rooms
            WHERE floor = %s
            ORDER BY room_code;
            """,
            (floor,)
        )
    else:
        cur = await db.execute(
            """
            SELECT *
            FROM rooms
            ORDER BY floor, room_code;
            """
        )

    rooms = await cur.fetchall()

    return templates.TemplateResponse(
        name="space/list.html",
        request=request,
        context={
            "user": user,
            "rooms": rooms,
            "current_floor": floor
        }
    )


# ============================================================
# B. 你原有功能：空間列表及預約週行事曆
# ============================================================

# 2. 空間列表
# 改用 rooms 資料表
# 需要登入

@router.get("/spaces")
async def space_list(
    request: Request,
    user=Depends(chkLogin()),
    db=Depends(getDB)
):

    cur = await db.execute(
        """
        SELECT
            id,
            room_code,
            room_name AS name,
            floor AS location,
            capacity,
            description
        FROM rooms
        ORDER BY floor, room_code;
        """
    )

    spaces = await cur.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="space.html",
        context={
            "spaces": spaces,
            "user": user
        }
    )


# 3. 空間預約週行事曆
# 改用 rooms、space_bookings 與 courses 資料表

@router.get("/{room_id}/calendar")
async def space_calendar(
    room_id: int,
    request: Request,
    user=Depends(chkLogin()),
    db=Depends(getDB)
):

    # --------------------------------------------------------
    # 取得教室資料（改用 rooms）
    # --------------------------------------------------------

    cur = await db.execute(
        """
        SELECT
            id,
            room_code,
            room_name AS name,
            floor AS location,
            capacity,
            description
        FROM rooms
        WHERE id = %s;
        """,
        (room_id,)
    )

    space = await cur.fetchone()

    if space is None:
        raise HTTPException(
            status_code=404,
            detail="找不到此教室"
        )

    # --------------------------------------------------------
    # 取得週數偏移量
    # --------------------------------------------------------

    try:
        week_offset = int(
            request.query_params.get("week_offset", 0)
        )
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="週數參數格式錯誤"
        )

    # --------------------------------------------------------
    # 計算當週星期一至星期日
    # --------------------------------------------------------

    today = date.today()

    monday = today - timedelta(
        days=today.weekday()
    )

    monday += timedelta(
        weeks=week_offset
    )

    week_dates = [
        monday + timedelta(days=i)
        for i in range(7)
    ]

    # --------------------------------------------------------
    # 計算本週起訖時間
    # --------------------------------------------------------

    week_start = datetime.combine(
        monday,
        time.min
    )

    week_end = datetime.combine(
        monday + timedelta(days=7),
        time.min
    )

    # --------------------------------------------------------
    # 查詢該教室本週預約紀錄（改用 b.room_id）
    # --------------------------------------------------------

    cur = await db.execute(
        """
        SELECT
            b.id,
            b.room_id,
            b.user_id,
            u.name AS applicant,
            b.start_time,
            b.end_time,
            b.purpose,
            b.status
        FROM space_bookings b
        JOIN users u
            ON b.user_id = u.id
        WHERE b.room_id = %s
          AND b.start_time < %s
          AND b.end_time > %s
        ORDER BY b.start_time;
        """,
        (
            room_id,
            week_end,
            week_start
        )
    )

    bookings = await cur.fetchall()

    # --------------------------------------------------------
    # 查詢該教室每週固定上課時段（比對 room_code）
    # --------------------------------------------------------

    cur = await db.execute(
        """
        SELECT
            c.cid,
            c.title,
            c.weekday,
            c.start_time,
            c.end_time,
            c.grade,
            COALESCE(u.name, c.teacher) AS teacher_name
        FROM courses c
        LEFT JOIN users u
            ON c.teacher = u.id
        WHERE c.room_code = %s
        ORDER BY c.weekday, c.start_time;
        """,
        (space["room_code"],)
    )

    courses = await cur.fetchall()

    # --------------------------------------------------------
    # 建立每小時行事曆
    # 時間範圍：08:00～22:00
    # --------------------------------------------------------

    calendar_rows = []

    for hour in range(8, 22):

        row = {
            "time": f"{hour:02d}:00",
            "cells": []
        }

        for day in week_dates:

            slot_start = datetime.combine(
                day,
                time(hour, 0)
            )

            slot_end = datetime.combine(
                day,
                time(hour + 1, 0)
            )

            # 1. 檢查此時段是否有課程（day.isoweekday() 為 1~7）
            slot_courses = []
            day_weekday = day.isoweekday()
            slot_time_start = time(hour, 0)
            slot_time_end = time(hour + 1, 0)

            for course in courses:
                if (
                    course["weekday"] == day_weekday
                    and course["start_time"] < slot_time_end
                    and course["end_time"] > slot_time_start
                ):
                    slot_courses.append(course)

            # 2. 檢查此時段是否有預約紀錄
            slot_bookings = []

            for booking in bookings:

                # 只顯示待審核及已核准的預約
                if booking["status"] not in (
                    "approved",
                    "pending"
                ):
                    continue

                # 判斷預約是否與目前時段重疊
                if (
                    booking["start_time"] < slot_end
                    and booking["end_time"] > slot_start
                ):
                    slot_bookings.append(booking)

            row["cells"].append({
                "courses": slot_courses,
                "bookings": slot_bookings,
                "date": day.strftime("%Y-%m-%d"),
                "start_time": f"{hour:02d}:00"
            })

        calendar_rows.append(row)

    # --------------------------------------------------------
    # 顯示週行事曆
    # --------------------------------------------------------

    return templates.TemplateResponse(
        request=request,
        name="space_calendar.html",
        context={
            "space": space,
            "week_dates": week_dates,
            "week_offset": week_offset,
            "bookings": bookings,
            "courses": courses,
            "calendar_rows": calendar_rows,
            "user": user
        }
    )


# ============================================================
# C. 組員原有功能：管理員新增教室
# ============================================================

# 4. 新增教室頁面

@router.get("/create")
async def createRoomPage(
    request: Request,
    user=Depends(chkLogin("admin"))
):

    return templates.TemplateResponse(
        name="space/form.html",
        request=request,
        context={
            "user": user,
            "room": None,
            "msg": None
        }
    )


# 5. 新增教室

@router.post("/create")
async def createRoom(
    request: Request,

    room_code: str = Form(...),
    room_name: str = Form(...),
    floor: str = Form(...),
    capacity: int = Form(0),
    equipment: str = Form(""),
    description: str = Form(""),
    pano_url: str = Form(""),
    map_x: float = Form(50.0),
    map_y: float = Form(50.0),

    pano_file: UploadFile = File(None),

    db=Depends(getDB),
    user=Depends(chkLogin("admin"))
):

    # 檢查教室代碼是否重複

    cur = await db.execute(
        """
        SELECT id
        FROM rooms
        WHERE room_code = %s;
        """,
        (room_code,)
    )

    if await cur.fetchone():

        return templates.TemplateResponse(
            name="space/form.html",
            request=request,
            context={
                "user": user,
                "room": None,
                "msg": f"教室代碼 {room_code} 已存在"
            },
            status_code=400
        )

    # 處理 360 全景照片（僅限 PNG / JPG；若資料夾內已有同名圖片則直接沿用，不重複複製）

    final_pano, pano_err = savePanoUpload(pano_file, room_code, pano_url)
    if pano_err:
        return templates.TemplateResponse(
            name="space/form.html",
            request=request,
            context={
                "user": user,
                "room": None,
                "msg": pano_err
            },
            status_code=400
        )

    # 寫入 rooms 資料表

    await db.execute(
        """
        INSERT INTO rooms (
            room_code,
            room_name,
            floor,
            capacity,
            equipment,
            description,
            pano_url,
            map_x,
            map_y
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s
        );
        """,
        (
            room_code,
            room_name,
            floor,
            capacity,
            equipment,
            description,
            final_pano,
            map_x,
            map_y
        )
    )

    return RedirectResponse(
        url="/space/",
        status_code=303
    )


# ============================================================
# D. 組員原有功能：編輯教室
# ============================================================

# 6. 編輯教室頁面

@router.get("/{room_id}/edit")
async def editRoomPage(
    request: Request,
    room_id: int,
    db=Depends(getDB),
    user=Depends(chkLogin("admin"))
):

    cur = await db.execute(
        """
        SELECT *
        FROM rooms
        WHERE id = %s;
        """,
        (room_id,)
    )

    room = await cur.fetchone()

    if room is None:
        return RedirectResponse(
            url="/space/",
            status_code=302
        )

    return templates.TemplateResponse(
        name="space/form.html",
        request=request,
        context={
            "user": user,
            "room": room,
            "msg": None
        }
    )


# 7. 編輯教室資料

@router.post("/{room_id}/edit")
async def editRoom(
    request: Request,
    room_id: int,

    room_code: str = Form(...),
    room_name: str = Form(...),
    floor: str = Form(...),
    capacity: int = Form(0),
    equipment: str = Form(""),
    description: str = Form(""),
    pano_url: str = Form(""),
    map_x: float = Form(50.0),
    map_y: float = Form(50.0),

    pano_file: UploadFile = File(None),

    db=Depends(getDB),
    user=Depends(chkLogin("admin"))
):

    # 處理新的 360 全景照片（僅限 PNG / JPG；若資料夾內已有同名圖片則直接沿用，不重複複製）

    final_pano, pano_err = savePanoUpload(pano_file, room_code, pano_url)
    if pano_err:
        form_room = {
            "id": room_id,
            "room_code": room_code,
            "room_name": room_name,
            "floor": floor,
            "capacity": capacity,
            "equipment": equipment,
            "description": description,
            "pano_url": pano_url,
            "map_x": map_x,
            "map_y": map_y,
        }
        return templates.TemplateResponse(
            name="space/form.html",
            request=request,
            context={
                "user": user,
                "room": form_room,
                "msg": pano_err
            },
            status_code=400
        )

    # 更新教室資料

    await db.execute(
        """
        UPDATE rooms
        SET
            room_code = %s,
            room_name = %s,
            floor = %s,
            capacity = %s,
            equipment = %s,
            description = %s,
            pano_url = %s,
            map_x = %s,
            map_y = %s
        WHERE id = %s;
        """,
        (
            room_code,
            room_name,
            floor,
            capacity,
            equipment,
            description,
            final_pano,
            map_x,
            map_y,
            room_id
        )
    )

    return RedirectResponse(
        url=f"/space/{room_id}",
        status_code=303
    )


# ============================================================
# E. 組員原有功能：刪除教室
# ============================================================

# 8. 刪除教室

@router.post("/{room_id}/delete")
async def deleteRoom(
    room_id: int,
    db=Depends(getDB),
    user=Depends(chkLogin("admin"))
):

    await db.execute(
        """
        DELETE FROM rooms
        WHERE id = %s;
        """,
        (room_id,)
    )

    return RedirectResponse(
        url="/space/",
        status_code=303
    )


# ============================================================
# F. 組員原有功能：教室詳細資料
# ============================================================

# 9. 教室詳細資料
# 放在最後，避免動態路由影響其他路由

@router.get("/{room_id}")
async def roomDetail(
    request: Request,
    room_id: int,
    db=Depends(getDB),
    user=Depends(currentUser)
):

    cur = await db.execute(
        """
        SELECT *
        FROM rooms
        WHERE id = %s;
        """,
        (room_id,)
    )

    room = await cur.fetchone()

    if room is None:
        return RedirectResponse(
            url="/space/",
            status_code=302
        )

    # 查詢這間教室的每週上課時段（串接排課模組 courses 表，並 JOIN users 取得老師姓名）
    cur = await db.execute(
        """
        SELECT
            c.cid,
            c.title,
            c.weekday,
            c.start_time,
            c.end_time,
            c.grade,
            COALESCE(u.name, c.teacher) AS teacher_name
        FROM courses c
        LEFT JOIN users u ON c.teacher = u.id
        WHERE c.room_code = %s
        ORDER BY c.weekday, c.start_time;
        """,
        (room["room_code"],)
    )

    courses = await cur.fetchall()

    return templates.TemplateResponse(
        name="space/detail.html",
        request=request,
        context={
            "user": user,
            "room": room,
            "courses": courses
        }
    )