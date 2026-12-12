"""Один вызов операции под наблюдением (ДЗ 3, разделы 1 и 2 отчёта).

Запуск (сервис должен быть запущен):
    python -m scripts.one_call                       # страница из середины журнала выдач
    python -m scripts.one_call "/api/loans?page=1&size=20" --repeats 20

Печатает: входные данные, код ответа, число запросов к базе (заголовок X-DB-Queries),
число строк в ответе, контрольную сумму тела ответа (SHA-256) и время вызова.
Контрольная сумма до и после правки должна совпасть: так проверяется, что ответ тот же.
"""
import argparse
import hashlib
import json
import statistics
from time import perf_counter

import httpx

from scripts._client import BASE, login, percentile

MIDDLE_PAGE = "/api/loans?page=1875&size=20"      # 75 000 выдач, по 20 на странице: середина журнала


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default=MIDDLE_PAGE)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()

    headers = login()
    with httpx.Client(base_url=BASE, headers=headers, timeout=60) as client:
        client.get(args.path)                                   # прогрев, в расчёт не идёт
        times = []
        for _ in range(args.repeats):
            started = perf_counter()
            response = client.get(args.path)
            times.append((perf_counter() - started) * 1000)
    body = response.json()
    items = body["items"] if isinstance(body, dict) and "items" in body else None

    print(f"Запрос:                 GET {args.path}  (учётная запись из APP_USER)")
    print(f"Код ответа:             {response.status_code}")
    print(f"Запросов к базе:        {response.headers.get('X-DB-Queries')}")
    print(f"Время в базе, мс:       {response.headers.get('X-DB-Time-Ms')}")
    if items is not None:
        print(f"Строк в ответе:         {len(items)} (всего выдач: {body['total']})")
    print(f"Размер ответа, байт:    {len(response.content)}")
    print(f"SHA-256 тела ответа:    {hashlib.sha256(response.content).hexdigest()}")
    print(f"Время вызова, мс ({args.repeats} повторов): "
          f"медиана {statistics.median(times):.1f}, p95 {percentile(times, 95):.1f}, "
          f"минимум {min(times):.1f}, максимум {max(times):.1f}")


if __name__ == "__main__":
    main()
