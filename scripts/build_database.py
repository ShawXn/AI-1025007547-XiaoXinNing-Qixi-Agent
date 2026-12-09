from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "business.db"
SCHEMA_PATH = ROOT / "data" / "schema.sql"

SEED = 20261207
START_DATE = date(2025, 1, 1)
END_DATE = date(2026, 6, 30)

REGIONS = [
    ("R01", "华东"),
    ("R02", "华南"),
    ("R03", "华北"),
    ("R04", "西南"),
]

CATEGORIES = [
    ("C01", "办公用品"),
    ("C02", "数码配件"),
    ("C03", "家居生活"),
    ("C04", "食品饮料"),
]

CHANNELS = [
    ("CH01", "线上商城"),
    ("CH02", "门店"),
    ("CH03", "企业采购"),
]

PRODUCTS = [
    ("P01", "SKU-OA-001", "轻办公键盘", "C01", 118.00, 219.00),
    ("P02", "SKU-OA-002", "桌面收纳套装", "C01", 42.00, 99.00),
    ("P03", "SKU-OA-003", "便携标签机", "C01", 156.00, 299.00),
    ("P04", "SKU-DG-001", "降噪耳机 Lite", "C02", 268.00, 499.00),
    ("P05", "SKU-DG-002", "氮化镓充电器", "C02", 74.00, 159.00),
    ("P06", "SKU-DG-003", "桌面扩展坞", "C02", 235.00, 429.00),
    ("P07", "SKU-HM-001", "恒温马克杯", "C03", 66.00, 149.00),
    ("P08", "SKU-HM-002", "护眼台灯", "C03", 129.00, 259.00),
    ("P09", "SKU-HM-003", "香氛加湿器", "C03", 98.00, 199.00),
    ("P10", "SKU-FD-001", "挂耳咖啡礼盒", "C04", 39.00, 89.00),
    ("P11", "SKU-FD-002", "坚果能量组合", "C04", 48.00, 109.00),
    ("P12", "SKU-FD-003", "低糖茶饮箱装", "C04", 52.00, 119.00),
]

TIERS = ["普通会员", "银卡会员", "金卡会员", "企业客户"]
CITIES = {
    "R01": ["上海", "杭州", "南京", "苏州"],
    "R02": ["广州", "深圳", "厦门", "佛山"],
    "R03": ["北京", "天津", "济南", "石家庄"],
    "R04": ["成都", "重庆", "昆明", "贵阳"],
}


def daterange(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def random_date(start: date, end: date, rng: random.Random) -> date:
    days = (end - start).days
    return start + timedelta(days=rng.randint(0, days))


def season_factor(day: date) -> float:
    month_factor = {
        1: 0.80,
        2: 0.73,
        3: 1.02,
        4: 1.00,
        5: 1.08,
        6: 1.36,
        7: 0.92,
        8: 0.95,
        9: 1.04,
        10: 1.09,
        11: 1.48,
        12: 1.20,
    }
    return month_factor[day.month]


def create_dimensions(connection: sqlite3.Connection) -> None:
    connection.executemany("INSERT INTO regions VALUES (?, ?)", REGIONS)
    connection.executemany("INSERT INTO categories VALUES (?, ?)", CATEGORIES)
    connection.executemany("INSERT INTO channels VALUES (?, ?)", CHANNELS)
    connection.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)", PRODUCTS)


def create_customers(rng: random.Random) -> list[tuple[object, ...]]:
    customers = []
    for index in range(1, 361):
        region_id = REGIONS[(index - 1) % len(REGIONS)][0]
        tier = TIERS[min(3, int(rng.random() ** 1.7 * 4))]
        city = rng.choice(CITIES[region_id])
        join_date = random_date(date(2023, 1, 1), date(2026, 5, 31), rng)
        customers.append(
            (
                index,
                f"C-{index:04d}",
                f"客户{index:04d}",
                tier,
                city,
                region_id,
                join_date.isoformat(),
            )
        )
    return customers


def create_orders(
    rng: random.Random,
    customers: list[tuple[object, ...]],
) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    orders = []
    order_items = []
    item_id = 1
    order_id = 1

    for day in daterange(START_DATE, END_DATE):
        yearly_growth = 1.12 if day.year == 2026 else 1.0
        base_orders = 4.6 * season_factor(day) * yearly_growth
        count = max(1, int(rng.gauss(base_orders, 1.4)))
        for _ in range(count):
            customer = rng.choice(customers)
            region_id = customer[5]
            channel_id = rng.choices(
                [channel[0] for channel in CHANNELS],
                weights=[0.52, 0.31, 0.17],
                k=1,
            )[0]
            order_no = f"SO{day:%Y%m%d}{order_id:05d}"
            orders.append(
                (order_id, order_no, day.isoformat(), customer[0], region_id, channel_id)
            )

            item_count = rng.choices([1, 2, 3, 4], weights=[0.35, 0.40, 0.19, 0.06], k=1)[0]
            for product in rng.sample(list(PRODUCTS), item_count):
                product_id, _, _, category_id, unit_cost, list_price = product
                quantity = rng.choices(
                    [1, 2, 3, 4, 5],
                    weights=[0.52, 0.27, 0.12, 0.06, 0.03],
                    k=1,
                )[0]
                discount = rng.choices(
                    [0, 0.03, 0.05, 0.08, 0.12],
                    weights=[0.28, 0.23, 0.23, 0.17, 0.09],
                    k=1,
                )[0]
                if category_id == "C04":
                    unit_cost *= 1.03
                elif category_id == "C02":
                    unit_cost *= 0.97
                realized_cost = round(unit_cost, 2)
                unit_price = round(list_price * (1 - discount), 2)
                revenue = round(unit_price * quantity, 2)
                profit = round((unit_price - realized_cost) * quantity, 2)
                order_items.append(
                    (
                        item_id,
                        order_id,
                        product_id,
                        quantity,
                        unit_price,
                        discount,
                        realized_cost,
                        revenue,
                        profit,
                    )
                )
                item_id += 1
            order_id += 1

    return orders, order_items


def create_inventory(rng: random.Random) -> list[tuple[object, ...]]:
    inventory = []
    snapshot_id = 1
    for month_offset in range(18):
        year = 2025 + (month_offset // 12)
        month = month_offset % 12 + 1
        next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        snapshot_date = next_month - timedelta(days=1)

        for product in PRODUCTS:
            product_id, _, _, category_id, _, _ = product
            demand_bias = {
                "C01": 1.05,
                "C02": 0.92,
                "C03": 1.10,
                "C04": 1.20,
            }[category_id]
            base = 220 * demand_bias * (1 + 0.018 * month_offset)
            product_multiplier = 0.82 + (int(product_id[1:]) % 5) * 0.07
            stock_qty = int(base * product_multiplier * rng.uniform(0.55, 1.45))
            reorder_point = int(base * product_multiplier * 0.72)
            if product_id in {"P04", "P08", "P11"} and month_offset >= 15:
                stock_qty = int(reorder_point * rng.uniform(0.48, 0.86))
            in_transit = int(max(0, (reorder_point - stock_qty) * rng.uniform(0.0, 1.2)))

            for warehouse in ("上海中心仓", "广州前置仓"):
                split = 0.62 if warehouse == "上海中心仓" else 0.38
                inventory.append(
                    (
                        snapshot_id,
                        snapshot_date.isoformat(),
                        product_id,
                        warehouse,
                        int(stock_qty * split),
                        int(reorder_point * split),
                        int(in_transit * split),
                    )
                )
                snapshot_id += 1
    return inventory


def build() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    rng = random.Random(SEED)
    connection = sqlite3.connect(DB_PATH)
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    create_dimensions(connection)
    customers = create_customers(rng)
    connection.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)", customers)

    orders, order_items = create_orders(rng, customers)
    connection.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", orders)
    connection.executemany(
        "INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        order_items,
    )

    inventory = create_inventory(rng)
    connection.executemany(
        "INSERT INTO inventory_snapshots VALUES (?, ?, ?, ?, ?, ?, ?)",
        inventory,
    )

    connection.executescript(
        """
        CREATE INDEX idx_orders_date ON orders(order_date);
        CREATE INDEX idx_orders_region ON orders(region_id);
        CREATE INDEX idx_items_order ON order_items(order_id);
        CREATE INDEX idx_items_product ON order_items(product_id);
        CREATE INDEX idx_inventory_date ON inventory_snapshots(snapshot_date);
        """
    )
    connection.commit()

    order_count = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    item_count = connection.execute("SELECT COUNT(*) FROM order_items").fetchone()[0]
    revenue = connection.execute("SELECT ROUND(SUM(gross_revenue), 2) FROM order_items").fetchone()[0]
    customer_count = connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    inventory_count = connection.execute("SELECT COUNT(*) FROM inventory_snapshots").fetchone()[0]
    connection.close()

    print(f"已生成: {DB_PATH}")
    print(f"订单={order_count} 明细={item_count} 客户={customer_count}")
    print(f"库存快照={inventory_count} 销售额={revenue:.2f}")


if __name__ == "__main__":
    build()
