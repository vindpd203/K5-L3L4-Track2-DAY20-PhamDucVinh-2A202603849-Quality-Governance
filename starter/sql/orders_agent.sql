CREATE OR REPLACE VIEW serving.orders_agent AS
SELECT o.order_id, c.region, o.status AS order_status, o.amount_vnd,
       -- first char, ***@, domain: nam@orders.invalid -> n***@orders.invalid
       CASE WHEN c.email LIKE '%@%'
            THEN left(c.email, 1) || '***@' || split_part(c.email, '@', 2) END AS masked_email,
       o.delivery_note AS delivery_note
FROM silver.orders o
JOIN customers c USING (customer_id)
