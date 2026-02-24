from datetime import datetime, timedelta, time, date

import asyncpg

_pool: asyncpg.Pool | None = None

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  tg_id BIGINT UNIQUE NOT NULL,
  full_name TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS slots (
  id BIGSERIAL PRIMARY KEY,
  starts_at TIMESTAMP NOT NULL UNIQUE,
  ends_at   TIMESTAMP NOT NULL,
  status    TEXT NOT NULL DEFAULT 'open'  -- open/closed
);

CREATE TABLE IF NOT EXISTS bookings (
  id BIGSERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  slot_id BIGINT NOT NULL REFERENCES slots(id) ON DELETE CASCADE,
  status  TEXT NOT NULL DEFAULT 'active', -- active/cancelled
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- один активный слот не может быть занят двумя людьми:
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_booking_slot
ON bookings(slot_id) WHERE status='active';

-- у пользователя может быть только одна активная запись:
CREATE UNIQUE INDEX IF NOT EXISTS ux_active_booking_user
ON bookings(user_id) WHERE status='active';
"""


async def init(database_url: str) -> None:
    global _pool
    _pool = await asyncpg.create_pool(database_url, min_size=1, max_size=5)
    async with _pool.acquire() as conn:
        await conn.execute(SCHEMA_SQL)


async def close() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


def _p() -> asyncpg.Pool:
    if not _pool:
        raise RuntimeError("DB pool is not initialized")
    return _pool


async def upsert_user(tg_id: int, full_name: str | None) -> int:
    q = """
    INSERT INTO users(tg_id, full_name)
    VALUES($1, $2)
    ON CONFLICT (tg_id) DO UPDATE SET full_name = EXCLUDED.full_name
    RETURNING id;
    """
    async with _p().acquire() as conn:
        return await conn.fetchval(q, tg_id, full_name)


async def get_active_booking_by_tg(tg_id: int):
    q = """
    SELECT b.id AS booking_id, s.id AS slot_id, s.starts_at, s.ends_at
    FROM bookings b
    JOIN users u ON u.id = b.user_id
    JOIN slots s ON s.id = b.slot_id
    WHERE u.tg_id=$1 AND b.status='active'
    ORDER BY s.starts_at
    LIMIT 1;
    """
    async with _p().acquire() as conn:
        return await conn.fetchrow(q, tg_id)


async def cancel_active_booking(tg_id: int) -> bool:
    q = """
    UPDATE bookings b
    SET status='cancelled'
    FROM users u
    WHERE b.user_id=u.id AND u.tg_id=$1 AND b.status='active';
    """
    async with _p().acquire() as conn:
        res = await conn.execute(q, tg_id)
        # asyncpg returns like "UPDATE 1"
        return res.split()[-1] != "0"


async def list_free_slots(day: date):
    q = """
    SELECT s.id, s.starts_at, s.ends_at
    FROM slots s
    LEFT JOIN bookings b ON b.slot_id=s.id AND b.status='active'
    WHERE s.status='open'
      AND b.id IS NULL
      AND s.starts_at >= $1
      AND s.starts_at <  $2
    ORDER BY s.starts_at;
    """
    start = datetime.combine(day, time(0, 0))
    end = start + timedelta(days=1)
    async with _p().acquire() as conn:
        return await conn.fetch(q, start, end)


async def create_booking(
    tg_id: int, full_name: str | None, slot_id: int
) -> str:
    """
    return: ok | user_has_booking | slot_taken | slot_closed | not_found
    """
    async with _p().acquire() as conn:
        async with conn.transaction():
            user_id = await conn.fetchval(
                "SELECT id FROM users WHERE tg_id=$1;", tg_id
            )
            if not user_id:
                user_id = await conn.fetchval(
                    """
                    INSERT INTO users(tg_id, full_name)
                    VALUES($1, $2)
                    RETURNING id;
                    """,
                    tg_id,
                    full_name,
                )

            slot = await conn.fetchrow(
                "SELECT id, status FROM slots WHERE id=$1;", slot_id
            )
            if not slot:
                return "not_found"
            if slot["status"] != "open":
                return "slot_closed"

            has = await conn.fetchval(
                "SELECT 1 FROM bookings WHERE user_id=$1 AND status='active' LIMIT 1;",
                user_id,
            )
            if has:
                return "user_has_booking"

            try:
                await conn.execute(
                    "INSERT INTO bookings(user_id, slot_id, status) VALUES($1, $2, 'active');",
                    user_id,
                    slot_id,
                )
                return "ok"
            except asyncpg.exceptions.UniqueViolationError:
                return "slot_taken"


async def generate_slots(
    day: date, start_hm="10:00", end_hm="18:00", step_min=30
) -> int:
    sh, sm = map(int, start_hm.split(":"))
    eh, em = map(int, end_hm.split(":"))
    start_dt = datetime.combine(day, time(sh, sm))
    end_dt = datetime.combine(day, time(eh, em))

    cnt = 0
    async with _p().acquire() as conn:
        cur = start_dt
        while cur < end_dt:
            nxt = cur + timedelta(minutes=step_min)
            res = await conn.execute(
                """
                INSERT INTO slots(starts_at, ends_at, status)
                VALUES($1, $2, 'open')
                ON CONFLICT (starts_at) DO NOTHING;
                """,
                cur,
                nxt,
            )
            # res like "INSERT 0 1" or "INSERT 0 0"
            if res.endswith("1"):
                cnt += 1
            cur = nxt
    return cnt


async def list_bookings(day: date):
    q = """
    SELECT s.starts_at, u.full_name, u.tg_id
    FROM bookings b
    JOIN slots s ON s.id=b.slot_id
    JOIN users u ON u.id=b.user_id
    WHERE b.status='active'
      AND s.starts_at >= $1 AND s.starts_at < $2
    ORDER BY s.starts_at;
    """
    start = datetime.combine(day, time(0, 0))
    end = start + timedelta(days=1)
    async with _p().acquire() as conn:
        return await conn.fetch(q, start, end)
