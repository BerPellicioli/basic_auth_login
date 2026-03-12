from pydantic import BaseModel, ValidationError
from typing import Type, Any, Callable, Iterable, Dict
from math import ceil
from sqlmodel import select, func, and_
from sqlmodel.sql.expression import Select
from sqlmodel.ext.asyncio.session import AsyncSession
import inspect

def apply_filters(query: Select, model, query_params: Dict[str, Any], allowed_filters: Dict[str, str], exact_match_fields: Iterable[str] | None = None):
    filters = []
    exact_match_fields = set(exact_match_fields or [])

    for api_field, model_field in allowed_filters.items():
        value = query_params.get(api_field)
        if value is None:
            continue

        column = getattr(model, model_field)

        # NULL explícito
        if isinstance(value, str) and value.lower() == "null":
            filters.append(column.is_(None))
            continue

        # Match exato
        if model_field in exact_match_fields:
            filters.append(column == value)
            continue

        # Booleanos
        if isinstance(value, str):
            v = value.lower()
            if v in {"true"}:
                filters.append(column.is_(True))
                continue
            if v in {"false"}:
                filters.append(column.is_(False))
                continue

        # Like
        filters.append(column.ilike(f"%{value}%"))

    if filters:
        query = query.where(and_(*filters))

    return query

async def paginate_query(session: AsyncSession, query, serializer: Callable[[Any], dict], page: int = 1, page_size: int = 20) -> dict:
    page = int(page or 1)
    page_size = int(page_size or 20)

    page = max(page, 1)
    page_size = max(page_size, 1)

    # Total de registros
    count_subquery = query.order_by(None).subquery()
    count_query = select(func.count()).select_from(count_subquery)
    total_records = await session.scalar(count_query) or 0
    total_pages = ceil(total_records / page_size) if total_records else 0

    # Dados paginados
    offset = (page - 1) * page_size
    paginated_stmt = query.limit(page_size).offset(offset)
    result = await session.exec(paginated_stmt)
    items = result.all()

    # Aplica serializer apenas se existir
    if serializer:
        if inspect.iscoroutinefunction(serializer):
            items = [await serializer(item) for item in items]
        else:
            items = [serializer(item) for item in items]

    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "total_records": total_records,
        },
    }