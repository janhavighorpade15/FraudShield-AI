"""Local SQLAlchemy persistence. SQLite default; PostgreSQL supported by DATABASE_URL."""
from datetime import datetime,timezone
from sqlalchemy import create_engine,String,Float,Integer,ForeignKey,JSON,Text,select,Index,delete
from sqlalchemy.orm import DeclarativeBase,Mapped,mapped_column,sessionmaker

def now():return datetime.now(timezone.utc).isoformat()

class Base(DeclarativeBase):pass

class TransactionRow(Base):
    __tablename__="transactions"
    seq:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    transaction_id:Mapped[str]=mapped_column(String(100),unique=True,index=True)
    sender:Mapped[str]=mapped_column(String(100),index=True)
    recipient:Mapped[str]=mapped_column(String(100),index=True)
    time:Mapped[float]=mapped_column(Float,index=True)
    risk_score:Mapped[float]=mapped_column(Float,index=True)
    flagged:Mapped[int]=mapped_column(Integer,index=True)
    payload:Mapped[dict]=mapped_column(JSON)
    __table_args__=(Index("ix_sender_time","sender","time"),)

class CaseRow(Base):
    __tablename__="cases"
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    transaction_id:Mapped[str]=mapped_column(ForeignKey("transactions.transaction_id"),unique=True,index=True)
    status:Mapped[str]=mapped_column(String(20),default="pending",index=True)
    notes:Mapped[str]=mapped_column(Text,default="")
    created:Mapped[str]=mapped_column(String(50),default=now)
    updated:Mapped[str]=mapped_column(String(50),default=now)

class AuditRow(Base):
    __tablename__="audit"
    id:Mapped[int]=mapped_column(primary_key=True)
    action:Mapped[str]=mapped_column(String(40))
    detail:Mapped[dict]=mapped_column(JSON)
    created:Mapped[str]=mapped_column(String(50),default=now)

class AccountRow(Base):
    __tablename__="accounts"
    account_id:Mapped[str]=mapped_column(String(100),primary_key=True)
    outgoing_count:Mapped[int]=mapped_column(Integer,default=0)
    total_amount:Mapped[float]=mapped_column(Float,default=0.0)
    max_risk:Mapped[float]=mapped_column(Float,default=0.0)
    last_seen:Mapped[float]=mapped_column(Float,default=0.0)

class MetadataRow(Base):
    __tablename__="model_metadata"
    key:Mapped[str]=mapped_column(String(30),primary_key=True)
    value:Mapped[dict]=mapped_column(JSON)

class Store:
    def __init__(self,url):
        self.engine=create_engine(url,connect_args={"check_same_thread":False} if url.startswith("sqlite:") else {})
        Base.metadata.create_all(self.engine)
        self.Session=sessionmaker(bind=self.engine,expire_on_commit=False)
    def records(self):
        with self.Session() as s:return [r.payload for r in s.scalars(select(TransactionRow).order_by(TransactionRow.seq))]
    def get(self,transaction_id):
        with self.Session() as s:
            r=s.scalar(select(TransactionRow).where(TransactionRow.transaction_id==transaction_id))
            return r.payload if r else None
    def query(self,limit=100,offset=0,flagged=None,search="",band=None):
        # Filtering JSON risk band via scalar conditions is database-neutral.
        q=select(TransactionRow)
        if flagged is not None:q=q.where(TransactionRow.flagged==int(flagged))
        if search:
            pattern="%"+search.replace("%","\\%").replace("_","\\_")+"%"
            q=q.where(TransactionRow.transaction_id.ilike(pattern,escape="\\")|TransactionRow.sender.ilike(pattern,escape="\\")|TransactionRow.recipient.ilike(pattern,escape="\\"))
        with self.Session() as s:
            rows=[r.payload for r in s.scalars(q.order_by(TransactionRow.seq.desc()))]
            if band:rows=[r for r in rows if r["risk_band"]==band]
            return rows[offset:offset+limit]
    def add_records(self,records):
        with self.Session.begin() as s:
            for r in records:
                t=r["transaction"]
                s.add(TransactionRow(transaction_id=t["transaction_id"],sender=t["sender"],recipient=t["recipient"],time=t["time"],risk_score=r["risk_score"],flagged=int(r["flagged"]),payload=r))
                a=s.get(AccountRow,t["sender"])
                if a is None:
                    a=AccountRow(account_id=t["sender"],outgoing_count=0,total_amount=0,max_risk=0,last_seen=t["time"]);s.add(a)
                a.outgoing_count+=1;a.total_amount+=t["amount"];a.max_risk=max(a.max_risk,r["risk_score"]);a.last_seen=t["time"]
            s.add(AuditRow(action="score_batch",detail={"count":len(records)}))
    def get_case(self,id):
        with self.Session() as s:
            c=s.get(CaseRow,id)
            return self._case(c) if c else None
    @staticmethod
    def _case(c):return {k:getattr(c,k) for k in ("id","transaction_id","status","notes","created","updated")}
    def cases(self):
        with self.Session() as s:return [self._case(c) for c in s.scalars(select(CaseRow).order_by(CaseRow.id.desc()))]
    def create_case(self,transaction_id,notes):
        with self.Session.begin() as s:
            if not s.scalar(select(TransactionRow).where(TransactionRow.transaction_id==transaction_id)):raise KeyError("Transaction not found")
            c=s.scalar(select(CaseRow).where(CaseRow.transaction_id==transaction_id))
            if c:return self._case(c)
            c=CaseRow(transaction_id=transaction_id,notes=notes,status="pending");s.add(c);s.flush()
            s.add(AuditRow(action="case_create",detail={"case_id":c.id,"transaction_id":transaction_id}))
            return self._case(c)
    def update_case(self,id,status,notes):
        with self.Session.begin() as s:
            c=s.get(CaseRow,id)
            if not c:raise KeyError("Case not found")
            c.status=status;c.notes=notes;c.updated=now()
            s.add(AuditRow(action="case_update",detail={"case_id":id,"status":status}))
            return self._case(c)
    def model_metadata(self,value):
        with self.Session.begin() as s:
            row=s.get(MetadataRow,"active")
            if row and row.value["artifact_sha256"]!=value["artifact_sha256"] and s.scalar(select(TransactionRow.seq).limit(1)) is not None:
                raise ValueError("Database contains scores from a different model. Use a fresh DATABASE_URL or explicitly reset with previous model.")
            if row:row.value=value
            else:s.add(MetadataRow(key="active",value=value))
    def reset(self):
        with self.Session.begin() as s:
            for cls in (CaseRow,TransactionRow,AccountRow,AuditRow):s.execute(delete(cls))
            s.add(AuditRow(action="simulation_reset",detail={}))
