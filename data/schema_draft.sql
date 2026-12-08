-- 企析经营问数智能体：数据模型草案
-- 状态：第1天草案，后续将根据生成脚本和查询需求调整。

PRAGMA foreign_keys = ON;

CREATE TABLE regions (
    region_id TEXT PRIMARY KEY,
    region_name TEXT NOT NULL
);

CREATE TABLE categories (
    category_id TEXT PRIMARY KEY,
    category_name TEXT NOT NULL
);

CREATE TABLE channels (
    channel_id TEXT PRIMARY KEY,
    channel_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category_id TEXT NOT NULL REFERENCES categories(category_id),
    unit_cost REAL NOT NULL,
    list_price REAL NOT NULL
);

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    customer_name_masked TEXT NOT NULL,
    customer_tier TEXT NOT NULL,
    city TEXT NOT NULL,
    region_id TEXT NOT NULL REFERENCES regions(region_id),
    join_date TEXT NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    order_no TEXT NOT NULL UNIQUE,
    order_date TEXT NOT NULL,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    region_id TEXT NOT NULL REFERENCES regions(region_id),
    channel_id TEXT NOT NULL REFERENCES channels(channel_id)
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id TEXT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    discount_rate REAL NOT NULL,
    unit_cost REAL NOT NULL,
    gross_revenue REAL NOT NULL,
    gross_profit REAL NOT NULL
);

CREATE TABLE inventory_snapshots (
    snapshot_id INTEGER PRIMARY KEY,
    snapshot_date TEXT NOT NULL,
    product_id TEXT NOT NULL REFERENCES products(product_id),
    warehouse TEXT NOT NULL,
    stock_qty INTEGER NOT NULL,
    reorder_point INTEGER NOT NULL,
    in_transit_qty INTEGER NOT NULL
);

-- 后续计划索引：
-- orders(order_date), orders(region_id)
-- order_items(order_id), order_items(product_id)
-- inventory_snapshots(snapshot_date)

