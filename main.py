
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from fastapi.exception_handlers import http_exception_handler
from starlette.middleware.sessions import SessionMiddleware

from db import lifespan
from auth import currentUser

# 各模組 Router
from routes.account import router as account_router
from routes.space import router as space_router
from routes.booking import router as booking_router
from routes.admin_booking import router as admin_booking_router
from routes.course import router as course_router

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    SessionMiddleware,
    secret_key="ncnuim-space-secret"
)

templates = Jinja2Templates(directory="templates")


# ===== 各模組路由註冊 =====

# 帳號模組
app.include_router(account_router, prefix="/account")

# 空間預約模組
app.include_router(space_router, prefix="/space")

# 管理員預約審核模組
app.include_router(admin_booking_router, prefix="/admin")

# 課程排課模組
app.include_router(course_router, prefix="/course")

# 預約與物品借用模組
app.include_router(
    booking_router,
    prefix="/booking",
    tags=["預約借用"]
)


@app.get("/")
async def home(request: Request, user=Depends(currentUser)):
    return templates.TemplateResponse(
        name="home.html",
        request=request,
        context={"user": user}
    )


# 沒登入（401）→ 自動跳到登入頁
# 沒權限（403）→ 跳回剛剛的頁面，上方跳出提示條（訊息先存在 session，base.html 顯示一次就清掉）
@app.exception_handler(HTTPException)
async def authRedirect(request: Request, exc: HTTPException):
    if exc.status_code == 401:
        return RedirectResponse(
            url="/account/login",
            status_code=302
        )

    if exc.status_code == 403:
        request.session["flash"] = exc.detail
        back = request.headers.get("referer") or "/"
        # 只跳回本站的頁面；如果來源就是被擋的這頁（例如重新整理），改回首頁，避免一直繞圈
        if not back.startswith(str(request.base_url)) or back.split("?")[0] == str(request.url).split("?")[0]:
            back = "/"
        return RedirectResponse(url=back, status_code=303)

    return await http_exception_handler(request, exc)


# 靜態檔案
app.mount("/static", StaticFiles(directory="static"), name="static")
