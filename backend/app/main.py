import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from .database import engine, Base, get_db
from .models import Room, Faculty, StudentGroup, Course, ScheduleSession
from .schemas import (
    RoomCreate, RoomOut, FacultyCreate, FacultyOut,
    StudentGroupCreate, StudentGroupOut, CourseCreate, CourseOut,
    TimetableResponse, RescheduleRequest, GenerationConfig
)
from .scheduler.engine import run_optimization_pipeline, reschedule_with_minimal_disruption

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="HackArena Timetable Scheduling API")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- HEALTH & SCHEDULE ENDPOINTS ---
@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "hackarena-api",
        "message": "The timetable engine is running."
    }

@app.post("/api/schedule/generate")
def generate_schedule_from_ui(db: Session = Depends(get_db)):
    try:
        if not db.query(Room).first() or not db.query(Course).first():
            seed_database(db)

        config = GenerationConfig().dict()
        try:
            res = run_optimization_pipeline(db, config)
        except Exception as exc:
            return {"error": str(exc)}
        if res is None:
            raise HTTPException(status_code=400, detail="No rooms or courses found. Please seed or add data first.")
        return res
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

# --- DB SEEDING ---
@app.post("/api/seed", status_code=201)
def seed_database(db: Session = Depends(get_db)):
    """
    Clears current database records and inserts a high-quality sample dataset
    of 5 rooms, 6 faculty, 4 student groups, and 14 courses yielding 52 class sessions.
    """
    # Delete existing data in reverse order of dependencies
    db.query(ScheduleSession).delete()
    db.query(Course).delete()
    db.query(StudentGroup).delete()
    db.query(Faculty).delete()
    db.query(Room).delete()
    db.commit()

    # 1. Rooms
    rooms = [
        Room(name="Room 101 (Lec, Cap: 60)", capacity=60, type="Lecture", department="CS"),
        Room(name="Room 102 (Lec, Cap: 45)", capacity=45, type="Lecture", department="Math"),
        Room(name="Room 103 (Lec, Cap: 80)", capacity=80, type="Lecture", department="Physics"),
        Room(name="CS Lab A (Lab, Cap: 35)", capacity=35, type="Lab", department="CS"),
        Room(name="Science Lab B (Lab, Cap: 40)", capacity=40, type="Lab", department="Science"),
    ]
    for r in rooms:
        db.add(r)
    db.commit()

    # 2. Faculty
    # We will also add some preferred and unavailable slots to make the problem interesting
    # Timeslots: 0 to 39
    faculty = [
        Faculty(
            name="Dr. Alan Turing",
            department="CS",
            unavailable_slots=[0, 8, 16],  # Mon/Tue/Wed first hours
            preferred_slots=[2, 3, 10, 11]  # Mon/Tue mid-days
        ),
        Faculty(
            name="Dr. Grace Hopper",
            department="CS",
            unavailable_slots=[32, 33, 34, 35],  # Friday afternoon
            preferred_slots=[4, 5, 12, 13]
        ),
        Faculty(
            name="Dr. Ada Lovelace",
            department="Math",
            unavailable_slots=[4, 12],
            preferred_slots=[1, 2, 9, 10]
        ),
        Faculty(
            name="Prof. Claude Shannon",
            department="CS",
            unavailable_slots=[],
            preferred_slots=[18, 19, 20, 21]
        ),
        Faculty(
            name="Dr. Richard Feynman",
            department="Physics",
            unavailable_slots=[24, 25, 26, 27],  # Thursday morning
            preferred_slots=[5, 6, 13, 14]
        ),
        Faculty(
            name="Prof. Marie Curie",
            department="Chemistry",
            unavailable_slots=[5, 13, 21],
            preferred_slots=[2, 3, 10, 11]
        ),
    ]
    for f in faculty:
        db.add(f)
    db.commit()

    # 3. Student Groups
    groups = [
        StudentGroup(name="CS-Year1", size=45, department="CS"),
        StudentGroup(name="CS-Year2", size=55, department="CS"),
        StudentGroup(name="Physics-Year1", size=35, department="Physics"),
        StudentGroup(name="Chemistry-Year1", size=30, department="Chemistry"),
    ]
    for g in groups:
        db.add(g)
    db.commit()

    # Fetch names to get IDs
    turing = db.query(Faculty).filter_by(name="Dr. Alan Turing").first()
    hopper = db.query(Faculty).filter_by(name="Dr. Grace Hopper").first()
    lovelace = db.query(Faculty).filter_by(name="Dr. Ada Lovelace").first()
    shannon = db.query(Faculty).filter_by(name="Prof. Claude Shannon").first()
    feynman = db.query(Faculty).filter_by(name="Dr. Richard Feynman").first()
    curie = db.query(Faculty).filter_by(name="Prof. Marie Curie").first()

    cs_y1 = db.query(StudentGroup).filter_by(name="CS-Year1").first()
    cs_y2 = db.query(StudentGroup).filter_by(name="CS-Year2").first()
    physics_y1 = db.query(StudentGroup).filter_by(name="Physics-Year1").first()
    chem_y1 = db.query(StudentGroup).filter_by(name="Chemistry-Year1").first()

    # 4. Courses (Total hours = 52 sessions)
    courses = [
        # CS Year 1 (Total hours: 12)
        Course(name="Introduction to CS", code="CS101", weekly_hours=4, type="Lecture", faculty_id=turing.id, student_group_id=cs_y1.id),
        Course(name="Discrete Mathematics", code="MATH101", weekly_hours=4, type="Lecture", faculty_id=lovelace.id, student_group_id=cs_y1.id),
        Course(name="Programming Lab I", code="CS102L", weekly_hours=4, type="Lab", faculty_id=hopper.id, student_group_id=cs_y1.id),
        
        # CS Year 2 (Total hours: 14)
        Course(name="Data Structures", code="CS201", weekly_hours=4, type="Lecture", faculty_id=turing.id, student_group_id=cs_y2.id),
        Course(name="Algorithms Lab", code="CS202L", weekly_hours=4, type="Lab", faculty_id=hopper.id, student_group_id=cs_y2.id),
        Course(name="Information Theory", code="CS203", weekly_hours=3, type="Lecture", faculty_id=shannon.id, student_group_id=cs_y2.id),
        Course(name="Advanced Calculus", code="MATH201", weekly_hours=3, type="Lecture", faculty_id=lovelace.id, student_group_id=cs_y2.id),

        # Physics Year 1 (Total hours: 12)
        Course(name="Classical Mechanics", code="PHYS101", weekly_hours=4, type="Lecture", faculty_id=feynman.id, student_group_id=physics_y1.id),
        Course(name="Physics Lab I", code="PHYS102L", weekly_hours=4, type="Lab", faculty_id=feynman.id, student_group_id=physics_y1.id),
        Course(name="Linear Algebra", code="MATH102", weekly_hours=4, type="Lecture", faculty_id=lovelace.id, student_group_id=physics_y1.id),

        # Chemistry Year 1 (Total hours: 14)
        Course(name="General Chemistry", code="CHEM101", weekly_hours=4, type="Lecture", faculty_id=curie.id, student_group_id=chem_y1.id),
        Course(name="Chemistry Lab I", code="CHEM102L", weekly_hours=4, type="Lab", faculty_id=curie.id, student_group_id=chem_y1.id),
        Course(name="Basic Physics", code="PHYS103", weekly_hours=3, type="Lecture", faculty_id=feynman.id, student_group_id=chem_y1.id),
        Course(name="Calculus I", code="MATH103", weekly_hours=3, type="Lecture", faculty_id=lovelace.id, student_group_id=chem_y1.id),
    ]

    for c in courses:
        db.add(c)
    db.commit()

    return {"message": "Database seeded successfully with 5 rooms, 6 faculty, 4 groups, and 14 courses (52 sessions)."}


# --- CRUD ENDPOINTS ---

# Rooms
@app.get("/api/rooms", response_model=List[RoomOut])
def get_rooms(db: Session = Depends(get_db)):
    return db.query(Room).all()

@app.post("/api/rooms", response_model=RoomOut)
def create_room(room: RoomCreate, db: Session = Depends(get_db)):
    db_room = Room(**room.dict())
    db.add(db_room)
    try:
        db.commit()
        db.refresh(db_room)
        return db_room
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Room name already exists")

@app.delete("/api/rooms/{room_id}")
def delete_room(room_id: int, db: Session = Depends(get_db)):
    db.query(Room).filter_by(id=room_id).delete()
    db.commit()
    return {"message": "Room deleted successfully"}

# Faculty
@app.get("/api/faculty", response_model=List[FacultyOut])
def get_faculty(db: Session = Depends(get_db)):
    return db.query(Faculty).all()

@app.post("/api/faculty", response_model=FacultyOut)
def create_faculty(fac: FacultyCreate, db: Session = Depends(get_db)):
    db_fac = Faculty(**fac.dict())
    db.add(db_fac)
    db.commit()
    db.refresh(db_fac)
    return db_fac

@app.delete("/api/faculty/{faculty_id}")
def delete_faculty(faculty_id: int, db: Session = Depends(get_db)):
    db.query(Faculty).filter_by(id=faculty_id).delete()
    db.commit()
    return {"message": "Faculty deleted successfully"}

# Student Groups
@app.get("/api/groups", response_model=List[StudentGroupOut])
def get_groups(db: Session = Depends(get_db)):
    return db.query(StudentGroup).all()

@app.post("/api/groups", response_model=StudentGroupOut)
def create_group(group: StudentGroupCreate, db: Session = Depends(get_db)):
    db_group = StudentGroup(**group.dict())
    db.add(db_group)
    try:
        db.commit()
        db.refresh(db_group)
        return db_group
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Group name already exists")

@app.delete("/api/groups/{group_id}")
def delete_group(group_id: int, db: Session = Depends(get_db)):
    db.query(StudentGroup).filter_by(id=group_id).delete()
    db.commit()
    return {"message": "Student group deleted successfully"}

# Courses
@app.get("/api/courses", response_model=List[CourseOut])
def get_courses(db: Session = Depends(get_db)):
    return db.query(Course).all()

@app.post("/api/courses", response_model=CourseOut)
def create_course(course: CourseCreate, db: Session = Depends(get_db)):
    db_course = Course(**course.dict())
    db.add(db_course)
    try:
        db.commit()
        db.refresh(db_course)
        return db_course
    except Exception:
        db.rollback()
        raise HTTPException(status_code=400, detail="Course code already exists")

@app.delete("/api/courses/{course_id}")
def delete_course(course_id: int, db: Session = Depends(get_db)):
    db.query(Course).filter_by(id=course_id).delete()
    db.commit()
    return {"message": "Course deleted successfully"}


# --- SOLVER & RESCHEDULE ENDPOINTS ---

@app.post("/api/generate", response_model=TimetableResponse)
def generate_timetable(config: GenerationConfig, db: Session = Depends(get_db)):
    try:
        res = run_optimization_pipeline(db, config.dict())
        if res is None:
            raise HTTPException(status_code=400, detail="No rooms or courses found. Please seed or add data first.")
        return res
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

@app.post("/api/reschedule", response_model=TimetableResponse)
def reschedule_session(req: RescheduleRequest, db: Session = Depends(get_db)):
    try:
        # Default config weights for rescheduling evaluation
        config = {
            "weight_faculty_pref": 1.0,
            "weight_consecutive_hours": 1.5,
            "weight_student_gaps": 2.0,
            "weight_room_utilization": 1.0
        }
        res = reschedule_with_minimal_disruption(db, req.session_id, req.timeslot, req.room_id, config)
        if res is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return res
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

@app.get("/api/current-schedule", response_model=TimetableResponse)
def get_current_schedule(db: Session = Depends(get_db)):
    saved_sessions = db.query(ScheduleSession).all()
    if not saved_sessions:
        raise HTTPException(status_code=404, detail="No timetable generated yet.")

    db_rooms = db.query(Room).all()
    db_faculty = db.query(Faculty).all()
    db_groups = db.query(StudentGroup).all()

    # Re-calculate metrics
    rooms_dict = {r.id: GARoom(r.id, r.capacity, r.type) for r in db_rooms}
    
    # Expand courses into sessions representing the saved schedule
    sessions_input: List[GASession] = []
    
    # Pre-map database courses and schedule
    for s in saved_sessions:
        course = s.course
        f = course.faculty
        g = course.student_group
        
        sessions_input.append(GASession(
            idx=len(sessions_input),
            course_id=course.id,
            type=course.type,
            faculty_id=f.id,
            student_group_id=g.id,
            weekly_hours=1
        ))

    faculty_unavailable_dict = {f.id: (f.unavailable_slots or []) for f in db_faculty}
    faculty_preferred_dict = {f.id: (f.preferred_slots or []) for f in db_faculty}
    student_sizes_dict = {g.id: g.size for g in db_groups}

    ind_tuple = [(db_s.timeslot, db_s.room_id) for db_s in saved_sessions]
    
    config = {
        "weight_faculty_pref": 1.0,
        "weight_consecutive_hours": 1.5,
        "weight_student_gaps": 2.0,
        "weight_room_utilization": 1.0
    }
    
    score, fit_details = calculate_fitness(
        ind_tuple,
        sessions_input,
        rooms_dict,
        faculty_unavailable_dict,
        faculty_preferred_dict,
        student_sizes_dict,
        config
    )

    total_slots = len(db_rooms) * 40
    utilized_slots = len(saved_sessions)
    room_util_pct = (utilized_slots / total_slots) * 100 if total_slots > 0 else 0

    total_pref_matches = fit_details["pref_matches"]
    fac_sat_pct = (total_pref_matches / len(saved_sessions)) * 100 if len(saved_sessions) > 0 else 0

    session_details: List[SessionDetail] = []
    for db_s in saved_sessions:
        course = db_s.course
        room = db_s.room
        faculty = course.faculty
        group = course.student_group
        
        session_details.append(SessionDetail(
            id=db_s.id,
            course_id=course.id,
            course_name=course.name,
            course_code=course.code,
            course_type=course.type,
            faculty_id=faculty.id,
            faculty_name=faculty.name,
            student_group_id=group.id,
            student_group_name=group.name,
            session_index=db_s.session_index,
            timeslot=db_s.timeslot,
            room_id=room.id,
            room_name=room.name
        ))

    metrics = OptimizationMetrics(
        conflict_count=fit_details["hard_conflicts"],
        faculty_satisfaction=round(fac_sat_pct, 1),
        room_utilization=round(room_util_pct, 1),
        student_gap_penalty=fit_details["student_gap_penalty"],
        distribution_score=round(100 - (fit_details["distribution_penalty"] / len(saved_sessions) * 10) if len(saved_sessions) > 0 else 100, 1),
        generation_time_ms=0.0
    )

    return TimetableResponse(sessions=session_details, metrics=metrics)
