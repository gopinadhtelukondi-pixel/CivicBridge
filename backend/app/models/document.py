#Defines the document table and its database columns.
from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship
from app.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)

    filename = Column(String(255), nullable=False)

    title = Column(String(255), nullable=True)

    description = Column(Text, nullable=True)

    category = Column(String(100), nullable=False)

    file_path = Column(String(500), nullable=False)

    status = Column(
        String(20),
        default="pending",
        nullable=False
    )

    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True, index=True)

    uploaded_by = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)

    rejection_reason = Column(Text, nullable=True)

    processing_status = Column(String(20), default="pending", nullable=False)

    version = Column(Integer, default=1, nullable=False)

    valid_from = Column(Date, nullable=True)

    valid_until = Column(Date, nullable=True)

    vector_ids = Column(Text, nullable=True)

    uploaded_at = Column(
        DateTime,
        server_default=func.now()
    )

    department = relationship("Department", back_populates="documents")
    uploader = relationship("User")
