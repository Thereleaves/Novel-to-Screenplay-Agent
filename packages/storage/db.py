"""SQLite 引擎与会话管理。"""
from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


_engine = None
_SessionLocal: sessionmaker | None = None

_SQLITE_PATH_RE = re.compile(r"^sqlite(?:\+[a-z0-9]+)?:///(.+)$")


def init_db(database_url: str) -> None:
    """初始化引擎并建表（幂等）。"""
    global _engine, _SessionLocal
    # SQLite 不会自动创建 DB 文件所在目录，先确保父目录存在。
    m = _SQLITE_PATH_RE.match(database_url)
    if m:
        db_path = m.group(1)
        if db_path and db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    _engine = create_engine(database_url, connect_args=connect_args)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)

    from packages.storage import models  # noqa: F401  注册所有表

    Base.metadata.create_all(_engine)


def get_session():
    """独立会话工厂（非 FastAPI 上下文使用）。"""
    if _SessionLocal is None:
        raise RuntimeError("数据库未初始化，请先调用 init_db()")
    return _SessionLocal()


def get_db():
    """FastAPI 依赖：每请求一个会话。"""
    if _SessionLocal is None:
        raise RuntimeError("数据库未初始化，请先调用 init_db()")
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()
