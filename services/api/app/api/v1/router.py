from fastapi import APIRouter

from app.domains.chat.router import router as chat_router

from .agents import router as agents_admin_router
from .analytics import router as analytics_router
from .hello import router as hello_router
from .items import router as items_router
from .logs import router as logs_router
from .models import router as models_router
from .thread_files import router as thread_files_router
from .threads import router as threads_router
from .users import router as users_router

router = APIRouter()
router.include_router(hello_router)
router.include_router(items_router)
router.include_router(chat_router)
router.include_router(threads_router)
router.include_router(thread_files_router)
router.include_router(agents_admin_router)
router.include_router(logs_router)
router.include_router(analytics_router)
router.include_router(users_router)
router.include_router(models_router)
