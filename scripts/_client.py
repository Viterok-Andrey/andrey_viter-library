"""Общие мелочи для скриптов замеров: вход в сервис и процентиль."""
import os

import httpx

BASE = os.getenv("BASE", "http://localhost:8080")


def login() -> dict:
    """Входит под APP_USER и возвращает заголовок авторизации."""
    from app import config

    response = httpx.post(
        BASE + "/api/login",
        json={"username": config.APP_USER, "password": config.APP_PASSWORD},
        timeout=30,
    )
    response.raise_for_status()
    return {"Authorization": "Bearer " + response.json()["token"]}


def percentile(values: list, p: float) -> float:
    """Процентиль методом ближайшего ранга (как в замерах первого задания)."""
    ordered = sorted(values)
    rank = -(-p * len(ordered) // 100)          # округление вверх
    return ordered[max(int(rank), 1) - 1]
