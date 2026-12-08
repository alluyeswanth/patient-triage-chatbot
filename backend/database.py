"""SQLite database setup with SQLAlchemy 2.x."""
from collections.abc import Generator

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import get_settings, load_environment

load_environment()


class Base(DeclarativeBase):
    pass


def _make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


engine = _make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


from seed_data import SAMPLE_SPECIALISTS  # noqa: E402  (demo data, not real doctors)


def seed_specialists(session: Session) -> int:
    """Add any demo specialist whose doctor_id is not in the table yet.

    Safe to run on every start: existing rows are never duplicated. For rows
    created by an older version, missing experience / demo flags are filled in.
    Returns how many rows were added.
    """
    from models import Specialist

    existing = {s.doctor_id: s for s in session.scalars(select(Specialist))}
    added = 0
    for doc_id, name, specialty, qual, years, days, slots, desc, active in SAMPLE_SPECIALISTS:
        row = existing.get(doc_id)
        if row is not None:
            if row.experience_years is None:
                row.experience_years = years
            if row.is_demo is None:
                row.is_demo = True
            continue
        added += 1
        session.add(Specialist(
            doctor_id=doc_id, name=name, specialty=specialty, qualification=qual,
            experience_years=years, available_days=days, slot_times=slots,
            description=desc, active=active, is_demo=True,
        ))
    session.commit()
    return added


def add_missing_columns(bind) -> list[str]:
    """Tiny SQLite migration: add new columns to tables created by older versions.

    create_all() creates missing tables but never alters existing ones, so a
    database from an earlier version would otherwise crash on new columns.
    """
    added = []
    insp = inspect(bind)
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        existing = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name not in existing:
                col_type = col.type.compile(bind.dialect)
                with bind.begin() as conn:
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}'))
                added.append(f"{table.name}.{col.name}")
    return added


def init_db(bind=None) -> None:
    """Create tables, upgrade old databases, and seed demo data."""
    import models  # noqa: F401  (registers tables on Base.metadata)

    bind = bind or engine
    Base.metadata.create_all(bind=bind)
    add_missing_columns(bind)
    with Session(bind) as session:
        seed_specialists(session)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
