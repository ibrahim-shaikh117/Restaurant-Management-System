
DROP TABLE IF EXISTS
    ledger_entries,
    suppliers,
    bills,
    order_items,
    orders,
    restaurant_tables,
    restaurant_table,   -- old singular name
    menu_items,
    menu_item,          -- old singular name
    menu_categories,
    users
CASCADE;

-- ------------------------------------------------------------
-- 1. users  (admin / waiter / kitchen)
-- ------------------------------------------------------------
CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL
                  CHECK (role IN ('admin', 'waiter', 'kitchen')),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_by    INT REFERENCES users(id),          -- NULL for the first admin
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ------------------------------------------------------------
-- 2. menu_categories
-- ------------------------------------------------------------
CREATE TABLE menu_categories (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL UNIQUE,
    sort_order INT NOT NULL DEFAULT 0,
    is_active  BOOLEAN NOT NULL DEFAULT TRUE
);


-- ------------------------------------------------------------
-- 3. menu_items
-- ------------------------------------------------------------
CREATE TABLE menu_items (
    id           SERIAL PRIMARY KEY,
    category_id  INT NOT NULL
                 REFERENCES menu_categories(id) ON DELETE RESTRICT,
    name         TEXT NOT NULL,
    price        NUMERIC(10,2) NOT NULL CHECK (price >= 0),
    is_available BOOLEAN NOT NULL DEFAULT TRUE,      -- kitchen flips this
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,      -- admin hides, never deletes
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (category_id, name)
);


-- ------------------------------------------------------------
-- 4. restaurant_tables
-- ------------------------------------------------------------
CREATE TABLE restaurant_tables (
    id           SERIAL PRIMARY KEY,
    table_number TEXT NOT NULL UNIQUE,
    seats        INT NOT NULL CHECK (seats > 0),
    status       TEXT NOT NULL DEFAULT 'free'
                 CHECK (status IN ('free', 'occupied', 'billing')),
    is_vip       BOOLEAN NOT NULL DEFAULT FALSE,
    qr_token     TEXT UNIQUE,                        -- used on Day 8
    is_active    BOOLEAN NOT NULL DEFAULT TRUE
);


-- ------------------------------------------------------------
-- 5. orders
-- ------------------------------------------------------------
CREATE TABLE orders (
    id         SERIAL PRIMARY KEY,
    table_id   INT NOT NULL
               REFERENCES restaurant_tables(id) ON DELETE RESTRICT,
    waiter_id  INT REFERENCES users(id),             -- NULL for VIP guest orders
    source     TEXT NOT NULL DEFAULT 'waiter'
               CHECK (source IN ('waiter', 'customer')),
    status     TEXT NOT NULL DEFAULT 'open'
               CHECK (status IN ('open', 'billed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at  TIMESTAMPTZ
);

-- Only ONE open order per table at a time
CREATE UNIQUE INDEX one_open_order_per_table
    ON orders (table_id)
    WHERE status = 'open';


-- ------------------------------------------------------------
-- 6. order_items
-- ------------------------------------------------------------
CREATE TABLE order_items (
    id                SERIAL PRIMARY KEY,
    order_id          INT NOT NULL
                      REFERENCES orders(id) ON DELETE RESTRICT,
    menu_item_id      INT NOT NULL
                      REFERENCES menu_items(id) ON DELETE RESTRICT,
    qty               INT NOT NULL CHECK (qty > 0),
    unit_price        NUMERIC(10,2) NOT NULL CHECK (unit_price >= 0),  -- copied at order time
    status            TEXT NOT NULL DEFAULT 'pending'
                      CHECK (status IN ('pending', 'cooking', 'ready', 'served', 'cancelled')),
    status_changed_by INT REFERENCES users(id),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    status_changed_at TIMESTAMPTZ
);


-- ------------------------------------------------------------
-- 7. bills  (one bill per order)
-- ------------------------------------------------------------
CREATE TABLE bills (
    id             SERIAL PRIMARY KEY,
    order_id       INT NOT NULL UNIQUE
                   REFERENCES orders(id) ON DELETE RESTRICT,
    subtotal       NUMERIC(10,2) NOT NULL CHECK (subtotal >= 0),
    discount       NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (discount >= 0),
    tax_amount     NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total          NUMERIC(10,2) NOT NULL CHECK (total >= 0),
    payment_method TEXT CHECK (payment_method IN ('cash', 'card', 'upi')),
    created_by     INT NOT NULL REFERENCES users(id),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    paid_at        TIMESTAMPTZ
);


-- ------------------------------------------------------------
-- 8. suppliers
-- ------------------------------------------------------------
CREATE TABLE suppliers (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL,
    phone      TEXT,
    supplies   TEXT,                                 -- e.g. 'Meat', 'Vegetables'
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ------------------------------------------------------------
-- 9. ledger_entries
-- ------------------------------------------------------------
CREATE TABLE ledger_entries (
    id          SERIAL PRIMARY KEY,
    supplier_id INT REFERENCES suppliers(id) ON DELETE RESTRICT,
    entry_type  TEXT NOT NULL
                CHECK (entry_type IN ('purchase', 'payment', 'expense')),
    amount      NUMERIC(10,2) NOT NULL CHECK (amount > 0),
    note        TEXT,
    entry_date  DATE NOT NULL DEFAULT CURRENT_DATE,
    created_by  INT NOT NULL REFERENCES users(id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- purchases and payments must name a supplier; only expenses may skip it
    CHECK (entry_type = 'expense' OR supplier_id IS NOT NULL)
);


-- ------------------------------------------------------------
-- Indexes 
-- ------------------------------------------------------------
CREATE INDEX idx_order_items_status_created ON order_items (status, created_at);
CREATE INDEX idx_order_items_order          ON order_items (order_id);
CREATE INDEX idx_orders_table               ON orders (table_id);
CREATE INDEX idx_ledger_supplier_date       ON ledger_entries (supplier_id, entry_date);
CREATE INDEX idx_bills_created              ON bills (created_at);
CREATE UNIQUE INDEX only_one_admin          ON users (role) WHERE role = 'admin';


-- -------Billing tables and alter bills table

CREATE TABLE restaurant_settings (
    id                  INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    restaurant_name     TEXT NOT NULL,
    address             TEXT,
    phone               TEXT,
    default_tax_percent NUMERIC(5,2) NOT NULL DEFAULT 5
                        CHECK (default_tax_percent >= 0 AND default_tax_percent <= 100)
);

ALTER TABLE bills
    ADD COLUMN tax_percent NUMERIC(5,2) NOT NULL DEFAULT 0
    CHECK (tax_percent >= 0 AND tax_percent <= 100);


-- --------------View Creation For Dashboard------
CREATE VIEW billed_lines AS
SELECT b.id AS bill_id,
       b.created_at AS billed_at,
       oi.menu_item_id,
       mi.name AS item_name,
       mc.id AS category_id,
       mc.name AS category_name,
       oi.qty,
       oi.unit_price,
       oi.qty * oi.unit_price AS line_total
FROM bills b
JOIN order_items oi ON oi.order_id = b.order_id AND oi.status <> 'cancelled'
JOIN menu_items mi ON mi.id = oi.menu_item_id
JOIN menu_categories mc ON mc.id = mi.category_id;