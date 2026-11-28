# routes/course.py —— 模組 3：課程排課（負責人：何彥緻）
from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from db import getDB
from auth import chkLogin

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# 星期幾的數字 → 中文（索引 0 不用）
WEEK = ["", "一", "二", "三", "四", "五", "六", "日"]

# 年級選項（跟 30_course.sql 裡的資料一致）
GRADES = ["大一", "大二", "大三", "大四", "碩班"]


# 課程清單：老師只看自己的課，管理員看全部
@router.get("/")
async def courseList(request: Request, db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	sql = """
		SELECT c.*, u.name AS teacher_name
		FROM courses c JOIN users u ON c.teacher = u.id
	"""
	if user["role"] == "admin":
		cur = await db.execute(sql + " ORDER BY c.weekday, c.start_time;")
	else:
		cur = await db.execute(sql + " WHERE c.teacher = %s ORDER BY c.weekday, c.start_time;", (user["id"],))
	courses = await cur.fetchall()
	return templates.TemplateResponse(name="course/list.html", request=request,
		context={"user": user, "courses": courses, "week": WEEK})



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


# 顯示表單頁（新增、編輯、輸入錯誤時都用這個）
def showForm(request, user, c, teachers, msg=None):
	return templates.TemplateResponse(name="course/form.html", request=request,
		context={"user": user, "c": c, "week": WEEK, "grades": GRADES, "teachers": teachers, "msg": msg})


# ───────── 3-1 新增課程：顯示空白表單 ─────────
@router.get("/new")
async def newForm(request: Request, db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):
	teachers = await getTeachers(db)
	return showForm(request, user, None, teachers)          # c = None → 空白表單


# ───────── 3-3 新增課程：接收表單、存進資料庫 ─────────
@router.post("/new")
async def addCourse(request: Request,
		title: str = Form(...), weekday: int = Form(...),
		start_time: str = Form(...), end_time: str = Form(...),
		room_code: str = Form(""), grade: str = Form(""), teacher: str = Form(""),
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):

	# 老師只能幫自己開課；管理員才能指定老師
	if user["role"] == "teacher":
		teacher = user["id"]

	# 檢查：結束時間要晚於開始時間（"13:30" 這種格式可以直接比大小）
	if end_time <= start_time:
		c = {"title": title, "teacher": teacher, "weekday": weekday, "start_time": start_time,
			"end_time": end_time, "room_code": room_code, "grade": grade}
		return showForm(request, user, c, await getTeachers(db), "結束時間必須晚於開始時間")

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
	return showForm(request, user, c, await getTeachers(db))


# ───────── 3-5 編輯課程：存檔 ─────────
@router.post("/edit/{cid}")
async def saveCourse(request: Request, cid: int,
		title: str = Form(...), weekday: int = Form(...),
		start_time: str = Form(...), end_time: str = Form(...),
		room_code: str = Form(""), grade: str = Form(""), teacher: str = Form(""),
		db=Depends(getDB), user=Depends(chkLogin("teacher", "admin"))):

	old = await getCourse(db, cid, user)          # 先確認這堂課存在、而且你有權限改
	if old is None:
		raise HTTPException(status_code=404, detail="找不到這堂課，或不是你的課")

	if user["role"] == "teacher":                 # 老師不能把課改到別人名下
		teacher = user["id"]

	if end_time <= start_time:
		c = {"cid": cid, "title": title, "teacher": teacher, "weekday": weekday, "start_time": start_time,
			"end_time": end_time, "room_code": room_code, "grade": grade}
		return showForm(request, user, c, await getTeachers(db), "結束時間必須晚於開始時間")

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
