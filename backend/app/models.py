from sqlalchemy import Column, Integer, String, ForeignKey, JSON
from sqlalchemy.orm import relationship
from .database import Base

class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    capacity = Column(Integer, nullable=False)
    type = Column(String, nullable=False)  # "Lecture" or "Lab"
    department = Column(String, nullable=True)

class Faculty(Base):
    __tablename__ = "faculty"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    department = Column(String, nullable=True)
    unavailable_slots = Column(JSON, default=list)  # List of timeslot indices (0-39)
    preferred_slots = Column(JSON, default=list)    # List of preferred timeslot indices (0-39)

    courses = relationship("Course", back_populates="faculty")

class StudentGroup(Base):
    __tablename__ = "student_groups"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    size = Column(Integer, nullable=False)
    department = Column(String, nullable=True)

    courses = relationship("Course", back_populates="student_group")

class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    code = Column(String, unique=True, index=True, nullable=False)
    weekly_hours = Column(Integer, nullable=False)
    type = Column(String, nullable=False)  # "Lecture" or "Lab"
    
    faculty_id = Column(Integer, ForeignKey("faculty.id"), nullable=False)
    student_group_id = Column(Integer, ForeignKey("student_groups.id"), nullable=False)

    faculty = relationship("Faculty", back_populates="courses")
    student_group = relationship("StudentGroup", back_populates="courses")
    sessions = relationship("ScheduleSession", back_populates="course", cascade="all, delete-orphan")

class ScheduleSession(Base):
    __tablename__ = "schedule_sessions"

    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    session_index = Column(Integer, nullable=False)  # e.g., 1st, 2nd hour of the course
    timeslot = Column(Integer, nullable=False)       # 0 to 39 (e.g. 5 days * 8 slots)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False)

    course = relationship("Course", back_populates="sessions")
    room = relationship("Room")
