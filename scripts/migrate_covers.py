"""Переносит обложки из PostgreSQL в объектное хранилище (ДЗ 3, пункт 3.1 «Изменить»).

Запуск: python -m scripts.migrate_covers [--vacuum-full]

Для каждой книги с обложкой в базе: файл загружается в бакет под ключом covers/<id>.png,
скачивается обратно и сверяется по размеру и SHA-256. Только после успешной сверки в записи
книги сохраняется ключ (cover_key), а байты в базе (cover) обнуляются.
Физический размер таблицы после удаления данных сам не уменьшается: ключ --vacuum-full
выполняет VACUUM FULL book и возвращает место файловой системе.
"""
import argparse
import hashlib
import sys

from app import config, storage
from app.db import connect

EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vacuum-full", action="store_true")
    args = parser.parse_args()

    storage.ensure_bucket()
    moved = size = 0
    with connect() as conn:
        ids = [r["id"] for r in conn.execute("SELECT id FROM book WHERE cover IS NOT NULL ORDER BY id")]
        for book_id in ids:
            row = conn.execute("SELECT cover, cover_type FROM book WHERE id = %s", (book_id,)).fetchone()
            data = bytes(row["cover"])
            key = f"covers/{book_id}.{EXTENSIONS.get(row['cover_type'], 'bin')}"
            storage.put(key, data, row["cover_type"])
            back = storage.get(key)
            if len(back) != len(data) or hashlib.sha256(back).digest() != hashlib.sha256(data).digest():
                sys.exit(f"Сверка не прошла для книги {book_id}: файл в хранилище отличается от файла в базе")
            conn.execute(
                "UPDATE book SET cover_key = %s, cover = NULL WHERE id = %s", (key, book_id)
            )
            conn.commit()
            moved += 1
            size += len(data)
    print(f"Перенесено обложек: {moved}, {size} байт. Бакет: {config.S3_BUCKET}")
    if args.vacuum_full:
        with connect() as conn:
            conn.autocommit = True
            conn.execute("VACUUM FULL book")
        print("VACUUM FULL book выполнен")


if __name__ == "__main__":
    main()
