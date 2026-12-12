-- План страницы из середины журнала в исходном виде (ДЗ 3, раздел 2.2).
-- Запуск: Get-Content scripts\explain_before.sql | docker compose exec -T db psql -U app -d andrey_viter
-- Схема и параметры такие же, как у запроса сервиса: страница 1875 по 20 строк, OFFSET 37480.
SET search_path TO andrey_viter;

EXPLAIN (ANALYZE, BUFFERS)
SELECT l.id, l.issued_at, l.due_date, l.returned_at, l.fine,
       r.id AS reader_id, r.full_name, r.card_number,
       c.id AS copy_id, c.inventory_number,
       b.id AS book_id, b.title, b.author
FROM loan l
JOIN reader r ON r.id = l.reader_id
JOIN book_copy c ON c.id = l.copy_id
JOIN book b ON b.id = c.book_id
WHERE TRUE
ORDER BY l.issued_at DESC, l.id DESC
LIMIT 20 OFFSET 37480;
