"""Neon PostgreSQL database connection and job CRUD operations."""

import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Generator, List, Optional

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, create_engine, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from config import DATABASE_URL

logger = logging.getLogger(__name__)

Base = declarative_base()


class JobModel(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(Text, nullable=True)
    company = Column(Text, nullable=True)
    location = Column(Text, nullable=True)
    link = Column(Text, unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    applied = Column(Boolean, default=False, nullable=False)
    date_found = Column(DateTime, default=datetime.utcnow, nullable=True)


class ScheduleSlotModel(Base):
    """User-configurable local times (in SCHEDULER_TZ) when /v1/run/schedule-tick may run the daily job."""

    __tablename__ = "schedule_slots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    hour = Column(Integer, nullable=False)
    minute = Column(Integer, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    label = Column(Text, nullable=True)


class SchedulerFireModel(Base):
    """One row per minute-bucket to dedupe tick runs (idempotent scheduler)."""

    __tablename__ = "scheduler_fires"

    minute_bucket = Column(String(32), primary_key=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=True)


_engine = None
_SessionLocal = None


def connect_db() -> None:
    """Create engine and session factory. Call once at startup."""
    global _engine, _SessionLocal
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is not set in .env")
    _engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
    )
    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    logger.info("Database connection configured.")


def get_engine():
    """Return the SQLAlchemy engine. connect_db() must be called first."""
    if _engine is None:
        connect_db()
    return _engine


def get_session() -> Session:
    """Return a new session. connect_db() must be called first."""
    if _SessionLocal is None:
        connect_db()
    return _SessionLocal()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Context manager for a database session."""
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def create_table() -> None:
    """Create the jobs table if it does not exist (non-migration mode)."""
    get_engine()
    Base.metadata.create_all(bind=_engine)
    logger.info("Table 'jobs' ensured.")


def insert_job(
    title: str,
    company: str,
    location: str,
    link: str,
    description: str = "",
) -> Optional[int]:
    """
    Insert a job. If link already exists, skip (no duplicate).
    Returns job id if inserted, None if duplicate.
    """
    with session_scope() as session:
        existing = session.query(JobModel).filter(JobModel.link == link).first()
        if existing:
            return None
        job = JobModel(
            title=title,
            company=company,
            location=location,
            link=link,
            description=description or "",
            applied=False,
            date_found=datetime.utcnow(),
        )
        session.add(job)
        session.flush()
        return job.id


def get_unapplied_jobs(limit: int = 500):
    """Return all jobs where applied=False."""
    with session_scope() as session:
        jobs = (
            session.query(JobModel)
            .filter(JobModel.applied == False)  # noqa: E712
            .order_by(JobModel.date_found.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": j.id,
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "link": j.link,
                "description": j.description,
                "applied": j.applied,
                "date_found": j.date_found,
            }
            for j in jobs
        ]


def mark_job_applied(job_id: int) -> bool:
    """Set applied=True for the given job id. Returns True if updated."""
    with session_scope() as session:
        job = session.query(JobModel).filter(JobModel.id == job_id).first()
        if not job:
            return False
        job.applied = True
        return True


def get_jobs(limit: int = 200, applied: Optional[bool] = None):
    """Return jobs ordered by date_found desc. If applied is None, return all."""
    with session_scope() as session:
        q = session.query(JobModel)
        if applied is True:
            q = q.filter(JobModel.applied.is_(True))
        elif applied is False:
            # Treat NULL as not applied (legacy rows / odd imports)
            q = q.filter(or_(JobModel.applied.is_(False), JobModel.applied.is_(None)))
        q = q.order_by(JobModel.date_found.desc().nullslast(), JobModel.id.desc())
        rows = q.limit(limit).all()
        return [
            {
                "id": j.id,
                "title": j.title,
                "company": j.company,
                "location": j.location,
                "link": j.link,
                "description": j.description,
                "applied": bool(j.applied) if j.applied is not None else False,
                "date_found": j.date_found.isoformat() if j.date_found else None,
            }
            for j in rows
        ]


def get_job_by_id(job_id: int) -> Optional[dict]:
    with session_scope() as session:
        j = session.query(JobModel).filter(JobModel.id == job_id).first()
        if not j:
            return None
        return {
            "id": j.id,
            "title": j.title,
            "company": j.company,
            "location": j.location,
            "link": j.link,
            "description": j.description,
            "applied": j.applied,
            "date_found": j.date_found.isoformat() if j.date_found else None,
        }


def list_schedule_slots() -> List[dict]:
    with session_scope() as session:
        rows = session.query(ScheduleSlotModel).order_by(ScheduleSlotModel.id.asc()).all()
        return [
            {"id": r.id, "hour": r.hour, "minute": r.minute, "enabled": r.enabled, "label": r.label or ""}
            for r in rows
        ]


def replace_schedule_slots(slots: List[dict]) -> List[dict]:
    """Replace all schedule rows with the given list (each: hour, minute, enabled, label?)."""
    with session_scope() as session:
        session.query(ScheduleSlotModel).delete()
        for s in slots:
            h = int(s["hour"])
            m = int(s["minute"])
            if h < 0 or h > 23 or m < 0 or m > 59:
                raise ValueError("hour must be 0-23 and minute 0-59")
            session.add(
                ScheduleSlotModel(
                    hour=h,
                    minute=m,
                    enabled=bool(s.get("enabled", True)),
                    label=(s.get("label") or "")[:200] or None,
                )
            )
    return list_schedule_slots()


def try_acquire_scheduler_bucket(bucket: str) -> bool:
    """
    Insert minute_bucket if missing. Returns True if this process acquired the bucket (should run job).
    """
    bucket = (bucket or "")[:32]
    try:
        with session_scope() as session:
            session.add(SchedulerFireModel(minute_bucket=bucket, created_at=datetime.utcnow()))
        return True
    except IntegrityError:
        return False
