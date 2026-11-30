import contextlib
import locale
import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

import api.bigloans
import api.gsheets
import api.internalconfig
import api.items
import api.ledger
import api.loans
import api.system
import api.users
import api.webcalendar
from api.item_stats import update_olditems


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # Logging
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    rootlogger = logging.getLogger()
    for ln in ("uvicorn.error", "uvicorn.access", "uvicorn"):
        logger = logging.getLogger(ln)
        for i in logger.handlers:
            logger.removeHandler(i)
        logger.addHandler(rootlogger.handlers[0])

    # Set locale to French
    with contextlib.suppress(Exception):
        locale.setlocale(locale.LC_ALL, "fr_FR.UTF-8")

    # Ensure preference columns exist (idempotent migration for existing DB)
    with contextlib.suppress(Exception):
        from api.pwmodels import _migrate_preferences_columns, db

        if db.is_closed():
            db.connect()
            try:
                _migrate_preferences_columns()
            finally:
                db.close()
        else:
            _migrate_preferences_columns()

    # Not in production, stop here
    if os.getenv("LUDO_ENV") != "production":
        yield
        return

    scheduler = BackgroundScheduler()

    # Every day at 13h, update Google Sheets
    scheduler.add_job(
        api.gsheets.publish_gsheets,
        "cron",
        hour=13,
        misfire_grace_time=None,
    )
    # Every saturday at 12h45, reset the status of all benevoles
    scheduler.add_job(
        api.system.remove_all_benevoles,
        "cron",
        day_of_week="sat",
        hour=12,
        minute=45,
        misfire_grace_time=None,
    )
    # Every sunday at 23h, clear old logs
    scheduler.add_job(
        api.system.clear_logs,
        "cron",
        day_of_week="sun",
        hour=23,
        misfire_grace_time=None,
    )
    # Game refresh (5 items every 12h)
    scheduler.add_job(
        update_olditems,
        "interval",
        hours=12,
        jitter=1800,
        args=[5],
        misfire_grace_time=None,
    )
    # Email for late loans (Every thursday at 19h)
    scheduler.add_job(
        api.users.automatic_email_late,
        "cron",
        day_of_week="thu",
        hour=19,
        misfire_grace_time=None,
    )

    # Let FastAPI handle HTTP requests
    scheduler.start()
    yield

    # Shutdown
    scheduler.shutdown()


if os.getenv("SENTRY_ENABLED") == "true":
    import sentry_sdk

    sentry_sdk.init(
        dsn="https://710788b421039580e66670882d5ff003@o4510192818454528.ingest.de.sentry.io/4510192825598032",
    )

app = FastAPI(root_path="/api", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins="*")
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.include_router(api.users.router)
app.include_router(api.internalconfig.router)
app.include_router(api.items.router)
app.include_router(api.loans.router)
app.include_router(api.system.router)
app.include_router(api.ledger.router)
app.include_router(api.webcalendar.router)
app.include_router(api.bigloans.router)
