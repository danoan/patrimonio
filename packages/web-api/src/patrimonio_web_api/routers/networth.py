from typing import Annotated

from fastapi import APIRouter, Query

from patrimonio_core.models import MonthlyNetworth, Networth, Projection
from patrimonio_core.services import balances, networth, projection
from patrimonio_web_api.dependencies import StorageDep

router = APIRouter(tags=["net worth"])


@router.get("/networth")
def get_networth(storage: StorageDep) -> Networth:
    return balances.networth(storage)


@router.get("/networth/history")
def get_history(storage: StorageDep) -> list[MonthlyNetworth]:
    return networth.monthly_history(storage)


@router.get("/projection")
def get_projection(
    storage: StorageDep, months: Annotated[int, Query(ge=0, le=1200)] = 24
) -> Projection:
    return projection.project(storage, months=months)
