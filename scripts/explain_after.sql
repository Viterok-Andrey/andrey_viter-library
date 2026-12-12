-- План той же страницы после правки (ДЗ 3, раздел 2.3): номера выдач выбираются по индексу,
-- соединения выполняются только для 20 строк страницы.
-- Запуск: Get-Content scripts\explain_after.sql | docker compose exec -T db psql -U app -d andrey_viter
SET search_path TO andrey_viter;

EXPLAIN (ANALYZE, BUFFERS)
SELECT l.id, l.issued_at, l.due_date, l.returned_at, l.fine,
       r.id AS reader_id, r.full_name, r.card_number,
       c.id AS copy_id, c.inventory_number,
       b.id AS book_id, b.title, b.author
FROM (
    SELECT l.id FROM loan l
    WHERE TRUE
    ORDER BY l.issued_at DESC, l.id DESC
    LIMIT 20 OFFSET 37480
) p
JOIN loan l ON l.id = p.id
JOIN reader r ON r.id = l.reader_id
JOIN book_copy c ON c.id = l.copy_id
JOIN book b ON b.id = c.book_id
ORDER BY l.issued_at DESC, l.id DESC;
