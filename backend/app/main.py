from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS
from app.database import init_db
from app.routers import access, admin, positions
from app.scrapers import run_scrape
from app.seed_data import seed_if_empty

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    seed_if_empty()
    # 每天 09:30 和 17:30 低频自动巡检各省官网公告
    scheduler.add_job(run_scrape, "cron", hour="9,17", minute=30, id="daily_ann_scrape", replace_existing=True)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="考公跨省选岗看板 API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(access.router)
app.include_router(positions.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
