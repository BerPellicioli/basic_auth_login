from app.database.connection import async_session
from sqlmodel.ext.asyncio.session import AsyncSession
from typing import Optional
import pendulum
import traceback
import inspect
import time


class AppLogger:
    def __init__(self):
        pass

    def _get_caller_info(self, stacklevel: int = 3):
        frame = inspect.stack()[stacklevel]
        return {"log_function": frame.function, "file": frame.filename, "line": frame.lineno}

    def _build_log_data(self, message: str, execution_time: float, summary: str, user_uuid: Optional[str] = None, error: Optional[Exception] = None, stacklevel: int = 3, extra: Optional[dict] = None, status_code: Optional[int] = None):
        log_level = "info"

        if status_code:
            if 200 <= status_code < 300:
                log_level = "info"
            elif 400 <= status_code < 500:
                log_level = "warning"
            elif 500 <= status_code < 600:
                log_level = "error"

        if error:
            log_level = "error"

        log_data = {
            "timestamp": pendulum.now("America/Sao_Paulo").naive(),
            "level": log_level,
            "message": message,
            "summary": summary,
            "execution_time": execution_time,
            **self._get_caller_info(stacklevel=stacklevel),
            "user_uuid": user_uuid,
            "status_code": status_code,
            "error_type": type(error).__name__ if error else None,
            "error_message": str(error) if error else None,
            "stack_trace": traceback.format_exc() if error else None,
        }

        if extra:
            log_data["extra"] = extra

        return log_data

    async def save_log_on_db(self, log_data: dict):
        from app.models import ApplicationLog

        async with async_session() as session:
            log_entry = ApplicationLog(**log_data)
            session.add(log_entry)
            await session.commit()

    async def create(self, message: str, execution_start: float, summary: str, user_uuid: Optional[str] = None, error: Optional[Exception] = None, stacklevel: int = 3, extra: Optional[dict] = None, status_code: Optional[int] = None):
        execution_time = time.perf_counter() - execution_start
        log_data = self._build_log_data(message, execution_time, summary, user_uuid, error, stacklevel, extra, status_code)
        await self.save_log_on_db(log_data)

logger = AppLogger()