import datetime
import json
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = "sqlite:///./db.sqlite"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False}, echo=False)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    username = Column(String, primary_key=True, index=True)
    name = Column(String)
    email = Column(String)
    locked = Column(Boolean, default=False)
    last_reset_at = Column(DateTime, nullable=True)


class Ticket(Base):
    __tablename__ = "tickets"
    ticket_id = Column(String, primary_key=True, index=True)
    username = Column(String)
    title = Column(String)
    description = Column(Text)
    priority = Column(String)
    status = Column(String)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)


class Log(Base):
    __tablename__ = "logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(DateTime, default=datetime.datetime.utcnow)
    tool = Column(String)
    args_json = Column(Text)
    result_json = Column(Text)
    session_id = Column(String)


def init_db():
    Base.metadata.create_all(bind=engine)


# helper functions
def get_user(db, username: str):
    return db.get(User, username)


def add_log(db, tool: str, args: dict, result: dict, session_id: str = None):
    jargs = json.dumps(args, default=str)
    jres = json.dumps(result, default=str)
    log = Log(tool=tool, args_json=jargs, result_json=jres, session_id=session_id)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log

def create_ticket(db, username: str, title: str, description: str, priority: str):
    # ticket id: T-YYYYMMDDHHMMSS-XXXX
    ts = datetime.datetime.utcnow()
    suffix = ts.strftime("%f")[:4]
    ticket_id = f"T-{ts.strftime('%Y%m%d%H%M%S')}-{suffix}"
    ticket = Ticket(
        ticket_id=ticket_id,
        username=username,
        title=title,
        description=description,
        priority=priority,
        status="Open",
        created_at=ts,
        updated_at=ts,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket

def get_ticket(db, ticket_id: str):
    return db.get(Ticket, ticket_id)