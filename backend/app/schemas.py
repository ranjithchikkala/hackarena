from pydantic import BaseModel, Field
from typing import List, Optional, Dict

class RoomBase(BaseModel):
    name: str
    capacity: int
    type: str  # "Lecture" or "Lab"
    department: Optional[str] = None

class RoomCreate(RoomBase):
    pass

class RoomOut(RoomBase):
    id: int

    class Config:
        from_attributes = True

class FacultyBase(BaseModel):
    name: str
    department: Optional[str] = None
    unavailable_slots: List[int] = Field(default_factory=list)
    preferred_slots: List[int] = Field(default_factory=list)

class FacultyCreate(FacultyBase):
    pass

class FacultyOut(FacultyBase):
    id: int

    class Config:
        from_attributes = True

class StudentGroupBase(BaseModel):
    name: str
    size: int
    department: Optional[str] = None

class StudentGroupCreate(StudentGroupBase):
    pass

class StudentGroupOut(StudentGroupBase):
    id: int

    class Config:
        from_attributes = True

class CourseBase(BaseModel):
    name: str
    code: str
    weekly_hours: int
    type: str  # "Lecture" or "Lab"
    faculty_id: int
    student_group_id: int

class CourseCreate(CourseBase):
    pass

class CourseOut(CourseBase):
    id: int
    faculty: Optional[FacultyOut] = None
    student_group: Optional[StudentGroupOut] = None

    class Config:
        from_attributes = True

# Scheduler Schemas
class SessionDetail(BaseModel):
    id: Optional[int] = None
    course_id: int
    course_name: str
    course_code: str
    course_type: str
    faculty_id: int
    faculty_name: str
    student_group_id: int
    student_group_name: str
    session_index: int
    timeslot: int
    room_id: int
    room_name: str

class OptimizationMetrics(BaseModel):
    conflict_count: int
    faculty_satisfaction: float  # Percentage of preference matched
    room_utilization: float       # Percentage of total capacity or slot hours used
    student_gap_penalty: int
    distribution_score: float     # Rate of well-spread subjects
    generation_time_ms: float

class GenerationConfig(BaseModel):
    weight_faculty_pref: float = 1.0
    weight_consecutive_hours: float = 1.5
    weight_student_gaps: float = 2.0
    weight_room_utilization: float = 1.0
    run_ga: bool = True
    run_sa: bool = True
    run_local_search: bool = True

class TimetableResponse(BaseModel):
    sessions: List[SessionDetail]
    metrics: OptimizationMetrics

class RescheduleRequest(BaseModel):
    session_id: int
    timeslot: int
    room_id: int
