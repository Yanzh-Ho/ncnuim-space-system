import os
import shutil
from fastapi import APIRouter, Depends, Request, Form, File, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from db import getDB
from auth import currentUser, chkLogin

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# 蝣箔?摮 360 ?冽?抒????冗摮
PANO_DIR = "static/pano"
os.makedirs(PANO_DIR, exist_ok=True)


# 1. 蝛粹??亥岷擐?嚗??銝??餃?喳?汗?”?像?Ｗ?璅?嚗?@router.get("/")
async def spaceList(request: Request, floor: str = "2F", db=Depends(getDB), user=Depends(currentUser)):
	if floor:
		cur = await db.execute("SELECT * FROM rooms WHERE floor=%s ORDER BY room_code;", (floor,))
	else:
		cur = await db.execute("SELECT * FROM rooms ORDER BY floor, room_code;")
	rooms = await cur.fetchall()
	return templates.TemplateResponse(name="space/list.html", request=request,
		context={"user": user, "rooms": rooms, "current_floor": floor})


# 2. 蝞∠??∴??啣??恕?
@router.get("/create")
async def createRoomPage(request: Request, user=Depends(chkLogin("admin"))):
	return templates.TemplateResponse(name="space/form.html", request=request,
		context={"user": user, "room": None, "msg": None})


# 3. 蝞∠??∴????啣??恕嚗銝 360 ?冽??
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
	# 瑼Ｘ?恕蝺刻??臬??
	cur = await db.execute("SELECT id FROM rooms WHERE room_code=%s;", (room_code,))
	if await cur.fetchone():
		return templates.TemplateResponse(name="space/form.html", request=request,
			context={"user": user, "room": None, "msg": f"?恕蝺刻? {room_code} 撌脣???}, status_code=400)

	# ?交?銝?砍 360 ?抒?嚗摮 static/pano/
	final_pano = pano_url
	if pano_file and pano_file.filename:
		ext = os.path.splitext(pano_file.filename)[1]
		filename = f"{room_code}{ext}"
		filepath = os.path.join(PANO_DIR, filename)
		with open(filepath, "wb") as buffer:
			shutil.copyfileobj(pano_file.file, buffer)
		final_pano = f"/static/pano/{filename}"

	await db.execute(
		"""INSERT INTO rooms (room_code, room_name, floor, capacity, equipment, description, pano_url, map_x, map_y)
		   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);""",
		(room_code, room_name, floor, capacity, equipment, description, final_pano, map_x, map_y)
	)
	return RedirectResponse(url="/space/", status_code=303)


# 4. ?桐??恕閰喟敦鞈???360 ?冽?汗嚗??
@router.get("/{room_id}")
async def roomDetail(request: Request, room_id: int, db=Depends(getDB), user=Depends(currentUser)):
	cur = await db.execute("SELECT * FROM rooms WHERE id=%s;", (room_id,))
	room = await cur.fetchone()
	if room is None:
		return RedirectResponse(url="/space/", status_code=302)
	return templates.TemplateResponse(name="space/detail.html", request=request,
		context={"user": user, "room": room})


# 5. 蝞∠??∴?蝺刻摩?恕?
@router.get("/{room_id}/edit")
async def editRoomPage(request: Request, room_id: int, db=Depends(getDB), user=Depends(chkLogin("admin"))):
	cur = await db.execute("SELECT * FROM rooms WHERE id=%s;", (room_id,))
	room = await cur.fetchone()
	if room is None:
		return RedirectResponse(url="/space/", status_code=302)
	return templates.TemplateResponse(name="space/form.html", request=request,
		context={"user": user, "room": room, "msg": None})


# 6. 蝞∠??∴???蝺刻摩?恕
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
	final_pano = pano_url
	if pano_file and pano_file.filename:
		ext = os.path.splitext(pano_file.filename)[1]
		filename = f"{room_code}{ext}"
		filepath = os.path.join(PANO_DIR, filename)
		with open(filepath, "wb") as buffer:
			shutil.copyfileobj(pano_file.file, buffer)
		final_pano = f"/static/pano/{filename}"

	await db.execute(
		"""UPDATE rooms SET room_code=%s, room_name=%s, floor=%s, capacity=%s,
		   equipment=%s, description=%s, pano_url=%s, map_x=%s, map_y=%s
		   WHERE id=%s;""",
		(room_code, room_name, floor, capacity, equipment, description, final_pano, map_x, map_y, room_id)
	)
	return RedirectResponse(url=f"/space/{room_id}", status_code=303)


# 7. 蝞∠??∴??芷?恕
@router.post("/{room_id}/delete")
async def deleteRoom(room_id: int, db=Depends(getDB), user=Depends(chkLogin("admin"))):
	await db.execute("DELETE FROM rooms WHERE id=%s;", (room_id,))
	return RedirectResponse(url="/space/", status_code=303)
