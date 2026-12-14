# routes/course.py —— 模組 3：課程排課（負責人：何彥緻）
from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import RedirectResponse, Response
from urllib.parse import quote
import csv, io
from fastapi.templating import Jinja2Templates
from datetime import time
from db import getDB
from auth import chkLogin

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# 星期幾的數字 → 中文（索引 0 不用）
WEEK = ["", "一", "二", "三", "四", "五", "六", "日"]

# 年級選項（跟 30_course.sql 裡的資料一致）
GRADES = ["大一", "大二", "大三", "大四", "碩班"]

# 暨大節次表：(節次代號, 開始, 結束)
PERIODS = [
	("x", "06:10", "07:00"), ("y", "07:10", "08:00"),
	("a", "08:10", "09:00"), ("b", "09:10", "10:00"), ("c", "10:10", "11:00"), ("d", "11:10", "12:00"),
	("z", "12:10", "13:00"),
	("e", "13:30", "14:20"), ("f", "14:30", "15:20"), ("g", "15:30", "16:20"), ("h", "16:30", "17:20"),
	("i", "17:30", "18:20"), ("j", "18:30", "19:20"), ("k", "19:30", "20:20"), ("l", "20:30", "21:20"),
	("m", "21:30", "22:20"),
]
CODES = [p[0] for p in PERIODS]            # ["x", "y", "a", ...]，用來查第幾節
PSTART = {p[0]: p[1] for p in PERIODS}     # {"e": "13:30", ...} 節次 → 開始時間
PEND = {p[0]: p[2] for p in PERIODS}       # {"g": "16:20", ...} 節次 → 結束時間


# 依篩選條件查課程（清單頁和匯出共用）
# 老師一定只查自己的課；管理員可以選老師。其他條件有填才加進 WHERE
async def queryCourses(db, user, teacher="", weekday=0, grade="", q=""):
	sql = "SELECT c.*, u.name AS teacher_name FROM courses c JOIN users u ON c.teacher = u.id WHERE true"
	params = []
	if user["role"] == "teacher":
		teacher = user["id"]
	if teacher:
		sql += " AND c.teacher = %s"
		params.append(teacher)
	if weekday:
		sql += " AND c.weekday = %s"
		params.append(weekday)
	if grade:
		sql += " AND c.grade = %s"
		params.append(grade)
	if q:                                    # 課程名稱關鍵字：ILIKE 不分大小寫，% 代表任意文字
		sql += " AND c.title ILIKE %s"
		params.append(f"%{q}%")
	cur = await db.execute(sql + " ORDER BY c.weekday, c.start_time;", params)
	return await cur.fetchall()


# 課程清單：老師只看自己的課，管理員看全部；可以用網址參數篩選
# 支援 view=list（條列式，預設）與 view=timetable（課表）切換
# 例如 /course/?teacher=t13&weekday=5&grade=大三&q=工程&view=timetable
@router.get("/")
async def courseList(request: Request, teacher: str = "", weekday: int = 0, grade: str = "", q: str = "",
		view: str = "list", db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	view = "timetable" if view == "timetable" else "list"
	courses = await queryCourses(db, user, teacher, weekday, grade, q)
	grid, clash = buildTimetable(courses)
	filtering = bool((teacher and user["role"] == "admin") or weekday or grade or q)   # 有沒有在篩選
	return templates.TemplateResponse(name="course/list.html", request=request,
		context={"user": user, "courses": courses, "week": WEEK, "grades": GRADES,
			"teachers": await getTeachers(db), "teacher": teacher, "weekday": weekday,
			"grade": grade, "q": q, "filtering": filtering, "query": request.url.query,
			"view": view, "grid": grid, "clash": clash, "periods": PERIODS})


# 把時間換回節次（例如 13:30–16:20 → "e-g"），匯出用
def periodLabel(c):
	st, ed = c["start_time"].strftime("%H:%M"), c["end_time"].strftime("%H:%M")
	a = next((code for code, s, e in PERIODS if s == st), "?")
	b = next((code for code, s, e in PERIODS if e == ed), "?")
	return a if a == b else f"{a}-{b}"


# 匯出 Excel（CSV）：套用跟清單一樣的篩選條件
@router.get("/export")
async def exportCourses(teacher: str = "", weekday: int = 0, grade: str = "", q: str = "",
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	courses = await queryCourses(db, user, teacher, weekday, grade, q)
	buf = io.StringIO()
	w = csv.writer(buf)
	w.writerow(["課程名稱", "授課老師", "星期", "節次", "時間", "教室", "年級"])
	for c in courses:
		w.writerow([c["title"], c["teacher_name"], "星期" + WEEK[c["weekday"]], periodLabel(c),
			f"{c['start_time'].strftime('%H:%M')}-{c['end_time'].strftime('%H:%M')}",
			c["room_code"] or "", c["grade"] or ""])
	# 開頭加 BOM（\ufeff），Excel 才知道是 UTF-8，中文不會變亂碼
	data = ("\ufeff" + buf.getvalue()).encode("utf-8")
	filename = quote("課程清單.csv")       # 中文檔名要先編碼
	return Response(content=data, media_type="text/csv; charset=utf-8",
		headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"})



# ───────── 共用小工具 ─────────

# 取得所有老師（管理員新增 / 編輯課程時，要從下拉選單選老師）
async def getTeachers(db):
	cur = await db.execute("SELECT id, name FROM users WHERE role = 'teacher' AND approved = true ORDER BY id;")
	return await cur.fetchall()


# 找出一堂課：管理員可以找任何課，老師只能找「自己的」課（別人的課會找不到 → None）
async def getCourse(db, cid, user):
	if user["role"] == "admin":
		cur = await db.execute("SELECT * FROM courses WHERE cid = %s;", (cid,))
	else:
		cur = await db.execute("SELECT * FROM courses WHERE cid = %s AND teacher = %s;", (cid, user["id"]))
	return await cur.fetchone()


# 衝堂檢查：找「同一天、時間重疊」而且「同教室 或 同老師」的另一堂課（沒有就回傳 None）
# 時間重疊的判斷：A 開始 < B 結束  而且  B 開始 < A 結束
# 同教室：兩堂課搶同一間教室；同老師：同一位老師不能同時上兩堂課
# exclude_cid：編輯時要排除「自己這堂課」，不然一定會跟自己衝堂
async def findConflict(db, room_code, teacher, weekday, start_time, end_time, exclude_cid=0):
	room_code = room_code or ""        # 沒填教室 → 空字串，就不會用教室比對
	cur = await db.execute("""
		SELECT c.*, u.name AS teacher_name
		FROM courses c JOIN users u ON c.teacher = u.id
		WHERE c.weekday = %s
		  AND c.start_time < %s AND %s < c.end_time
		  AND c.cid <> %s
		  AND ((%s <> '' AND c.room_code = %s) OR c.teacher = %s)
		LIMIT 1;
	""", (weekday, end_time, start_time, exclude_cid, room_code, room_code, teacher))
	return await cur.fetchone()


# 把衝堂的那堂課變成一句錯誤訊息（說清楚是教室撞到還是老師撞到）
def conflictMsg(x, room_code):
	when = f"星期{WEEK[x['weekday']]} {x['start_time'].strftime('%H:%M')}–{x['end_time'].strftime('%H:%M')}"
	if room_code and x["room_code"] == room_code:
		return f"教室衝堂：{room_code} 在{when}已經有「{x['title']}」（{x['teacher_name']}）"
	return f"老師衝堂：{x['teacher_name']} 在{when}已經要上「{x['title']}」"


# 這堂課有沒有「蓋住」某一節（課表要放哪幾格、拖曳時算節數都用它）
def covers(c, st, ed):
	return c["start_time"] <= time.fromisoformat(st) and c["end_time"] >= time.fromisoformat(ed)


# 這堂課總共上幾節（例如 e～g = 3 節）
def spanOf(c):
	return len([1 for code, st, ed in PERIODS if covers(c, st, ed)])


# 樓層排序：B2, B1, 1F, 2F, 3F, 4F...
def floorSortKey(floor: str):
	if floor.startswith("B") and floor[1:].isdigit():
		return (0, -int(floor[1:]), floor)
	if floor.endswith("F") and floor[:-1].isdigit():
		return (0, int(floor[:-1]), floor)
	return (1, 0, floor)


# 取得現有教室清單（依樓層分組，供表單連動選單與後端驗證使用）
async def getRoomsData(db):
	cur = await db.execute("SELECT room_code, room_name, floor, capacity FROM rooms ORDER BY room_code;")
	rooms = await cur.fetchall()
	floors = sorted({r["floor"] for r in rooms if r["floor"]}, key=floorSortKey)
	rooms_by_floor = {f: [] for f in floors}
	valid_rooms = set()
	for r in rooms:
		if r["floor"] in rooms_by_floor:
			rooms_by_floor[r["floor"]].append({
				"room_code": r["room_code"],
				"room_name": r["room_name"],
				"capacity": r["capacity"],
			})
		valid_rooms.add(r["room_code"])
	return floors, rooms_by_floor, valid_rooms


# 建立週課表格子與衝堂集合（清單頁課表模式與獨立課表頁共用）
def buildTimetable(courses):
	grid = {code: {d: [] for d in range(1, 8)} for code in CODES}
	for c in courses:
		for code, st, ed in PERIODS:
			if covers(c, st, ed):      # 這堂課有「蓋住」這一節 → 放進這格
				grid[code][c["weekday"]].append(c)

	clash = set()
	for code in CODES:
		for d in range(1, 8):
			rooms = [c["room_code"] for c in grid[code][d] if c["room_code"]]
			teachers = [c["teacher"] for c in grid[code][d]]
			if len(rooms) != len(set(rooms)) or len(teachers) != len(set(teachers)):
				clash.add(f"{code}{d}")
	return grid, clash


# 顯示表單頁（新增、編輯、輸入錯誤時都用這個）
def showForm(request, user, c, teachers, floors, rooms_by_floor, msg=None):
	return templates.TemplateResponse(name="course/form.html", request=request,
		context={"user": user, "c": c, "week": WEEK, "grades": GRADES, "teachers": teachers,
			"periods": PERIODS, "floors": floors, "rooms_by_floor": rooms_by_floor, "msg": msg})


# 檢查新增/編輯表單輸入（節次順序、現有教室限制、衝堂）
async def validateCourseInput(db, room_code, teacher, weekday, start_period, end_period, valid_rooms, exclude_cid=0):
	start_time, end_time = PSTART[start_period], PEND[end_period]
	if CODES.index(end_period) < CODES.index(start_period):
		return start_time, end_time, "結束節次不能比開始節次早"
	if room_code and room_code not in valid_rooms:
		return start_time, end_time, f"教室「{room_code}」不在現有教室清單中，請先選擇樓層再選擇教室"
	clash = await findConflict(db, room_code, teacher, weekday, start_time, end_time, exclude_cid)
	if clash:
		return start_time, end_time, conflictMsg(clash, room_code)
	return start_time, end_time, None


# ───────── 3-1 新增課程：顯示空白表單 ─────────
@router.get("/new")
async def newForm(request: Request, db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	teachers = await getTeachers(db)
	floors, rooms_by_floor, _ = await getRoomsData(db)
	return showForm(request, user, None, teachers, floors, rooms_by_floor)          # c = None → 空白表單


# ───────── 3-3 新增課程：接收表單、存進資料庫 ─────────
@router.post("/new")
async def addCourse(request: Request,
		title: str = Form(...), weekday: int = Form(...),
		start_period: str = Form(...), end_period: str = Form(...),
		room_code: str = Form(""), grade: str = Form(""), teacher: str = Form(""),
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):

	# 老師只能幫自己開課；管理員才能指定老師
	if user["role"] == "teacher":
		teacher = user["id"]
	room_code = room_code.strip()

	floors, rooms_by_floor, valid_rooms = await getRoomsData(db)
	start_time, end_time, err = await validateCourseInput(
		db, room_code, teacher, weekday, start_period, end_period, valid_rooms
	)
	if err:
		c = {"title": title, "teacher": teacher, "weekday": weekday, "start_time": start_time,
			"end_time": end_time, "room_code": room_code, "grade": grade}
		return showForm(request, user, c, await getTeachers(db), floors, rooms_by_floor, err)

	await db.execute("""
		INSERT INTO courses (title, teacher, weekday, start_time, end_time, room_code, grade)
		VALUES (%s, %s, %s, %s, %s, %s, %s);
	""", (title, teacher, weekday, start_time, end_time, room_code or None, grade or None))
	return RedirectResponse(url="/course/", status_code=303)   # 存完回清單


# ───────── 3-5 編輯課程：顯示已填好的表單 ─────────
@router.get("/edit/{cid}")
async def editForm(request: Request, cid: int, db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	c = await getCourse(db, cid, user)
	if c is None:
		raise HTTPException(status_code=404, detail="找不到這堂課，或不是你的課")
	# 資料庫拿出來的是 time 物件，轉成 "13:30" 字串，表單才能填進去
	c["start_time"] = c["start_time"].strftime("%H:%M")
	c["end_time"] = c["end_time"].strftime("%H:%M")
	floors, rooms_by_floor, _ = await getRoomsData(db)
	return showForm(request, user, c, await getTeachers(db), floors, rooms_by_floor)


# ───────── 3-5 編輯課程：存檔 ─────────
@router.post("/edit/{cid}")
async def saveCourse(request: Request, cid: int,
		title: str = Form(...), weekday: int = Form(...),
		start_period: str = Form(...), end_period: str = Form(...),
		room_code: str = Form(""), grade: str = Form(""), teacher: str = Form(""),
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):

	old = await getCourse(db, cid, user)          # 先確認這堂課存在、而且你有權限改
	if old is None:
		raise HTTPException(status_code=404, detail="找不到這堂課，或不是你的課")

	if user["role"] == "teacher":                 # 老師不能把課改到別人名下
		teacher = user["id"]
	room_code = room_code.strip()

	floors, rooms_by_floor, valid_rooms = await getRoomsData(db)
	start_time, end_time, err = await validateCourseInput(
		db, room_code, teacher, weekday, start_period, end_period, valid_rooms, cid
	)
	if err:
		c = {"cid": cid, "title": title, "teacher": teacher, "weekday": weekday, "start_time": start_time,
			"end_time": end_time, "room_code": room_code, "grade": grade}
		return showForm(request, user, c, await getTeachers(db), floors, rooms_by_floor, err)

	await db.execute("""
		UPDATE courses
		SET title = %s, teacher = %s, weekday = %s, start_time = %s, end_time = %s, room_code = %s, grade = %s
		WHERE cid = %s;
	""", (title, teacher, weekday, start_time, end_time, room_code or None, grade or None, cid))
	return RedirectResponse(url="/course/", status_code=303)


# ───────── 3-6 刪除課程 ─────────
@router.post("/delete/{cid}")
async def deleteCourse(cid: int, db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	if user["role"] == "admin":
		await db.execute("DELETE FROM courses WHERE cid = %s;", (cid,))
	else:   # 老師只能刪自己的課：多加 AND teacher = 自己
		await db.execute("DELETE FROM courses WHERE cid = %s AND teacher = %s;", (cid, user["id"]))
	return RedirectResponse(url="/course/", status_code=303)


# ───────── 6 衝堂清單 ─────────
# 自己跟自己 JOIN：a、b 是兩堂不同的課，a.cid < b.cid 是為了同一對只列一次
# 衝堂條件：同一天、時間重疊，而且「同教室 或 同老師」；reason 說明是哪一種
@router.get("/conflicts")
async def conflictList(request: Request, db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	sql = """
		SELECT a.weekday,
			CASE WHEN a.room_code = b.room_code AND a.teacher = b.teacher THEN '教室＋老師'
			     WHEN a.room_code = b.room_code THEN '教室'
			     ELSE '老師' END AS reason,
			a.room_code AS a_room, b.room_code AS b_room,
			a.cid AS a_cid, a.title AS a_title, ua.name AS a_teacher, a.start_time AS a_start, a.end_time AS a_end,
			b.cid AS b_cid, b.title AS b_title, ub.name AS b_teacher, b.start_time AS b_start, b.end_time AS b_end
		FROM courses a
		JOIN courses b ON a.weekday = b.weekday
			AND a.start_time < b.end_time AND b.start_time < a.end_time
			AND a.cid < b.cid
			AND (a.room_code = b.room_code OR a.teacher = b.teacher)
		JOIN users ua ON a.teacher = ua.id
		JOIN users ub ON b.teacher = ub.id
	"""
	if user["role"] == "admin":
		cur = await db.execute(sql + " ORDER BY a.weekday, a.start_time;")
	else:   # 老師只看跟自己有關的衝堂
		cur = await db.execute(sql + " WHERE a.teacher = %s OR b.teacher = %s ORDER BY a.weekday, a.start_time;",
			(user["id"], user["id"]))
	conflicts = await cur.fetchall()
	return templates.TemplateResponse(name="course/conflicts.html", request=request,
		context={"user": user, "conflicts": conflicts, "week": WEEK})


# 網址可以帶篩選：/course/timetable?teacher=t13 或 ?grade=大三
# 老師也能看全部人的課（知道哪些時段被佔了），但只有自己的課能拖曳、編輯
@router.get("/timetable")
async def timetable(request: Request, teacher: str = None, grade: str = "",
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):

	if teacher is None:                 # 網址沒帶 teacher：老師預設看自己，管理員預設看全部
		teacher = user["id"] if user["role"] == "teacher" else ""

	sql = "SELECT c.*, u.name AS teacher_name FROM courses c JOIN users u ON c.teacher = u.id WHERE true"
	params = []
	if teacher:
		sql += " AND c.teacher = %s"
		params.append(teacher)
	if grade:
		sql += " AND c.grade = %s"
		params.append(grade)
	cur = await db.execute(sql + " ORDER BY c.start_time;", params)
	courses = await cur.fetchall()

	grid, clash = buildTimetable(courses)

	return templates.TemplateResponse(name="course/timetable.html", request=request,
		context={"user": user, "grid": grid, "clash": clash, "periods": PERIODS, "week": WEEK,
			"teachers": await getTeachers(db), "grades": GRADES, "teacher": teacher, "grade": grade,
			"count": len(courses)})


# ───────── 7 課表拖曳改時間 ─────────
# 網頁用 JavaScript 的 fetch() 呼叫這裡，所以回傳 JSON（不是網頁）
# 網頁只告訴我們「拖到星期幾、哪一節」，節數和結束時間由伺服器自己算，不相信前端
@router.post("/move/{cid}")
async def moveCourse(cid: int, weekday: int = Form(...), start_period: str = Form(...),
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):

	c = await getCourse(db, cid, user)             # 老師拖別人的課 → 找不到
	if c is None:
		return {"ok": False, "msg": "找不到這堂課，或不是你的課"}
	if start_period not in CODES or not 1 <= weekday <= 7:
		return {"ok": False, "msg": "放的位置不正確"}

	span = spanOf(c)                               # 原本上幾節，移動後維持一樣
	i = CODES.index(start_period)                  # 新的開始是第幾節
	j = i + span - 1                               # 新的結束是第幾節
	if span == 0 or j >= len(CODES):
		return {"ok": False, "msg": f"「{c['title']}」有 {span} 節，從 {start_period} 開始會超過最後一節，放不下"}

	start_time, end_time = PSTART[start_period], PEND[CODES[j]]

	clash = await findConflict(db, c["room_code"], c["teacher"], weekday, start_time, end_time, cid)
	if clash:
		return {"ok": False, "msg": conflictMsg(clash, c["room_code"])}

	await db.execute("UPDATE courses SET weekday = %s, start_time = %s, end_time = %s WHERE cid = %s;",
		(weekday, start_time, end_time, cid))
	return {"ok": True}
