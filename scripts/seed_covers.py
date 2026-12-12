"""Загружает тестовые обложки в PostgreSQL (ДЗ 3, пункт 3.1: исходный способ хранения).

Запуск: python -m scripts.seed_covers [--count 200]

В сервисе библиотеки файлов не было, поэтому набор подготовлен специально: PNG 480x640
с номером книги и областью шума (шум не сжимается, поэтому размер файла около 300 КБ, как у
настоящей обложки). Обложки получают книги самых новых выдач первой страницы журнала (чтобы
их было видно в карточке) и первые книги каталога. Повторный запуск даёт те же байты.
Файлы кладутся в столбец book.cover; ключ объекта (cover_key) очищается.
"""
import argparse
import hashlib
import io
import random

from PIL import Image, ImageDraw, ImageFont

from app.db import connect

WIDTH, HEIGHT, NOISE_HEIGHT = 480, 640, 200


def make_cover(book_id: int) -> bytes:
    rng = random.Random(book_id)
    color = tuple(rng.randint(40, 200) for _ in range(3))
    image = Image.new("RGB", (WIDTH, HEIGHT), color)
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, WIDTH - 20, HEIGHT - 20], outline=(255, 255, 255), width=6)
    draw.text((60, 70), f"No {book_id}", fill=(255, 255, 255), font=ImageFont.load_default(size=96))
    noise = Image.frombytes("RGB", (WIDTH - 80, NOISE_HEIGHT), rng.randbytes((WIDTH - 80) * NOISE_HEIGHT * 3))
    image.paste(noise, (40, 340))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", compress_level=1)
    return buffer.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=200)
    args = parser.parse_args()

    with connect() as conn:
        newest = conn.execute(
            "SELECT DISTINCT c.book_id FROM (SELECT copy_id FROM loan "
            "ORDER BY issued_at DESC, id DESC LIMIT 20) l JOIN book_copy c ON c.id = l.copy_id"
        ).fetchall()
        ids = {row["book_id"] for row in newest}
        extra = [row["id"] for row in conn.execute("SELECT id FROM book ORDER BY id LIMIT %s", (args.count,))]
        for book_id in extra:
            if len(ids) >= args.count:
                break
            ids.add(book_id)

        conn.execute("UPDATE book SET cover = NULL, cover_type = NULL, cover_key = NULL")
        total = 0
        for book_id in sorted(ids):
            data = make_cover(book_id)
            total += len(data)
            conn.execute(
                "UPDATE book SET cover = %s, cover_type = 'image/png' WHERE id = %s", (data, book_id)
            )
        first = min(ids)
        sha = conn.execute(
            "SELECT encode(sha256(cover), 'hex') AS h, octet_length(cover) AS n FROM book WHERE id = %s",
            (first,),
        ).fetchone()
        newest_book = conn.execute(
            "SELECT c.book_id AS b, l.id AS loan FROM loan l JOIN book_copy c ON c.id = l.copy_id "
            "ORDER BY l.issued_at DESC, l.id DESC LIMIT 1"
        ).fetchone()
    print(f"Обложек загружено в базу: {len(ids)}, всего {total} байт ({total / 1024 / 1024:.1f} МБ)")
    print(f"Книга для замеров: id {first}, {sha['n']} байт, SHA-256 {sha['h']}")
    print(f"Первая строка журнала: выдача № {newest_book['loan']}, книга id {newest_book['b']} (обложка есть)")


if __name__ == "__main__":
    main()
