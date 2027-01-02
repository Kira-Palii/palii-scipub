from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query, status

from ..domain.models import MAX_YEAR, MIN_YEAR
from .deps import Repo
from .schemas import CategoryCount, ErrorOut, Health, Page, PublicationCreate, PublicationOut

router = APIRouter()

MAX_ID = 2**63 - 1  # найбільше ціле, яке вміщує SQLite


def error(description: str) -> dict[str, Any]:
    return {"model": ErrorOut, "description": description}


@router.get("/health", tags=["service"])
def health(repo: Repo) -> Health:
    """Чи працює сервіс і скільки публікацій у сховищі."""
    return Health(status="ok", publications=repo.count())


@router.get("/publications", tags=["publications"])
def list_publications(
    repo: Repo,
    category: Annotated[str | None, Query(description="точна назва категорії")] = None,
    min_year: Annotated[int | None, Query(ge=MIN_YEAR, le=MAX_YEAR)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=MAX_ID)] = 0,
) -> Page:
    """Сторінка публікацій із фільтрами за категорією й роком."""
    records = repo.search(category, min_year, limit, offset)
    return Page(
        items=[PublicationOut.model_validate(record) for record in records],
        total=repo.count_matching(category, min_year),
        limit=limit,
        offset=offset,
    )


@router.get(
    "/publications/{publication_id}",
    tags=["publications"],
    responses={404: error("публікації не існує")},
)
def get_publication(
    publication_id: Annotated[int, Path(ge=1, le=MAX_ID)], repo: Repo
) -> PublicationOut:
    """Одна публікація за ідентифікатором."""
    record = repo.get(publication_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"публікації {publication_id} не існує")
    return PublicationOut.model_validate(record)


@router.post(
    "/publications",
    status_code=status.HTTP_201_CREATED,
    tags=["publications"],
    responses={409: error("публікація з такою назвою й автором уже є")},
)
def create_publication(body: PublicationCreate, repo: Repo) -> PublicationOut:
    """Створює публікацію; назва нормалізується доменним правилом."""
    record = repo.add_one(body.to_domain())
    if record is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "публікація з такою назвою й автором уже є")
    return PublicationOut.model_validate(record)


@router.get("/stats/categories", tags=["stats"])
def category_stats(
    repo: Repo, limit: Annotated[int, Query(ge=1, le=100)] = 5
) -> list[CategoryCount]:
    """Найбільші категорії за кількістю публікацій."""
    return [
        CategoryCount(category=category, publications=count)
        for category, count in repo.top_categories(limit)
    ]
