"""Замер скачивания обложки и объёмов данных (ДЗ 3, пункт 3.1 «Проверить» и «Измерить»).

Запуск (сервис запущен):
    python -m scripts.cover_report                    # первая книга с обложкой
    python -m scripts.cover_report --book 1 --repeats 30 --save cover_1.png

Печатает размер и SHA-256 скачанного файла, время скачивания от запроса до последнего байта
(медиана, p95, максимум) и объёмы: двоичные данные в базе, размер таблицы book, объекты в хранилище.
Запускается до и после переноса файлов: файл и контрольная сумма должны остаться теми же.
"""
import argparse
import hashlib
import statistics
from time import perf_counter

import httpx

from app import config, storage
from app.db import connect
from scripts._client import BASE, login, percentile


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--book", type=int, default=None)
    parser.add_argument("--repeats", type=int, default=30)
    parser.add_argument("--save", default=None, help="сохранить скачанный файл")
    args = parser.parse_args()

    with connect() as conn:
        if args.book is None:
            args.book = conn.execute(
                "SELECT min(id) AS id FROM book WHERE cover IS NOT NULL OR cover_key IS NOT NULL"
            ).fetchone()["id"]
        db_sha = conn.execute(
            "SELECT encode(sha256(cover), 'hex') AS h FROM book WHERE id = %s", (args.book,)
        ).fetchone()["h"]
        info = conn.execute(
            "SELECT count(*) FILTER (WHERE cover IS NOT NULL) AS in_db, "
            "       coalesce(sum(octet_length(cover)), 0) AS db_bytes, "
            "       count(*) FILTER (WHERE cover_key IS NOT NULL) AS with_key, "
            "       pg_total_relation_size('book') AS table_bytes FROM book"
        ).fetchone()

    path = f"/api/books/{args.book}/cover"
    with httpx.Client(base_url=BASE, headers=login(), timeout=60) as client:
        for _ in range(3):
            client.get(path)                                    # прогрев, в расчёт не идёт
        times = []
        for _ in range(args.repeats):
            started = perf_counter()
            response = client.get(path)                         # тело читается целиком
            times.append((perf_counter() - started) * 1000)
    response.raise_for_status()
    sha = hashlib.sha256(response.content).hexdigest()
    if args.save:
        with open(args.save, "wb") as out:
            out.write(response.content)

    print(f"Книга:                      id {args.book}, GET {path}")
    print(f"Скачано:                    {len(response.content)} байт, {response.headers['content-type']}")
    print(f"SHA-256 скачанного файла:   {sha}")
    print(f"SHA-256 в базе (если есть): {db_sha or 'в базе байтов нет (файл в хранилище)'}")
    print(f"Запросов к базе при вызове: {response.headers.get('X-DB-Queries')}")
    print(f"Время скачивания, мс ({args.repeats} повторов): медиана {statistics.median(times):.1f}, "
          f"p95 {percentile(times, 95):.1f}, максимум {max(times):.1f}")
    print(f"Обложек в базе (BYTEA):     {info['in_db']}, двоичных данных {info['db_bytes']} байт")
    print(f"Книг с ключом объекта:      {info['with_key']}")
    print(f"Размер таблицы book:        {info['table_bytes']} байт (с TOAST)")
    try:
        count, size = storage.usage()
        print(f"В хранилище (бакет {config.S3_BUCKET}): {count} объектов, {size} байт")
    except Exception as error:                                   # хранилище может быть ещё не запущено
        print(f"В хранилище: недоступно ({type(error).__name__})")


if __name__ == "__main__":
    main()
