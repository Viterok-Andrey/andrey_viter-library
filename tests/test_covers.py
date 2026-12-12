"""ДЗ 3. Контракт обложек: чтение из базы, чтение из хранилища, загрузка нового файла.

Объектное хранилище в тестах подменено словарём в памяти.
"""
import pytest

from app import storage
from app.db import connect

PNG = b"\x89PNG\r\n\x1a\n" + b"test-cover-bytes"


@pytest.fixture()
def fake_storage(monkeypatch):
    objects = {}

    def put(key, data, content_type):
        objects[key] = data

    def get(key):
        if key not in objects:
            raise storage.ObjectNotFound(key)
        return objects[key]

    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "get", get)
    return objects


def _book(**fields):
    """Добавляет книгу в тестовую схему и возвращает её номер."""
    with connect() as conn:
        return conn.execute(
            "INSERT INTO book (title, author, cover, cover_type, cover_key) "
            "VALUES ('Книга', 'Автор', %(cover)s, %(cover_type)s, %(cover_key)s) RETURNING id",
            {"cover": None, "cover_type": None, "cover_key": None, **fields},
        ).fetchone()["id"]


def test_cover_from_database(client, auth):
    book_id = _book(cover=PNG, cover_type="image/png")
    response = client.get(f"/api/books/{book_id}/cover", headers=auth)
    assert response.status_code == 200
    assert response.content == PNG
    assert response.headers["content-type"] == "image/png"


def test_cover_from_storage(client, auth, fake_storage):
    fake_storage["covers/1.png"] = PNG
    book_id = _book(cover_type="image/png", cover_key="covers/1.png")
    response = client.get(f"/api/books/{book_id}/cover", headers=auth)
    assert response.status_code == 200
    assert response.content == PNG


def test_cover_missing(client, auth, fake_storage):
    assert client.get(f"/api/books/{_book()}/cover", headers=auth).status_code == 404
    assert client.get("/api/books/999999/cover", headers=auth).status_code == 404
    lost = _book(cover_type="image/png", cover_key="covers/none.png")
    assert client.get(f"/api/books/{lost}/cover", headers=auth).status_code == 404


def test_cover_requires_token(client):
    book_id = _book(cover=PNG, cover_type="image/png")
    assert client.get(f"/api/books/{book_id}/cover").status_code == 401
    assert client.put(f"/api/books/{book_id}/cover", content=PNG,
                      headers={"Content-Type": "image/png"}).status_code == 401


def test_upload_goes_to_storage(client, auth, fake_storage):
    book_id = _book(cover=b"old", cover_type="image/png")
    response = client.put(f"/api/books/{book_id}/cover", content=PNG,
                          headers={**auth, "Content-Type": "image/png"})
    assert response.status_code == 204
    assert fake_storage[f"covers/{book_id}.png"] == PNG
    with connect() as conn:
        row = conn.execute("SELECT cover, cover_key FROM book WHERE id = %s", (book_id,)).fetchone()
    assert row["cover"] is None and row["cover_key"] == f"covers/{book_id}.png"
    assert client.get(f"/api/books/{book_id}/cover", headers=auth).content == PNG


def test_upload_rejects_wrong_type_and_unknown_book(client, auth, fake_storage):
    book_id = _book()
    wrong = client.put(f"/api/books/{book_id}/cover", content=b"text",
                       headers={**auth, "Content-Type": "text/plain"})
    assert wrong.status_code == 415
    missing = client.put("/api/books/999999/cover", content=PNG,
                         headers={**auth, "Content-Type": "image/png"})
    assert missing.status_code == 404
