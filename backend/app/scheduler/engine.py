import time
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from ortools.sat.python import cp_model

from ..database import SessionLocal
from ..models import Room, Faculty, Course, StudentGroup, ScheduleSession
from ..schemas import OptimizationMetrics, SessionDetail, TimetableResponse
from .csp_solver import solve_csp, SessionInput, RoomInput
from .genetic_solver import run_genetic_algorithm, GASession, GARoom, calculate_fitness
from .annealing_solver import run_simulated_annealing
from .local_search import run_local_search

def run_optimization_pipeline(db: Session, config: Dict[str, Any]) -> Optional[TimetableResponse]:
    """
    Executes the 4-phase scheduling algorithm and returns the final timetable.
    """
    start_time = time.time()
    
    # 1. Fetch data from DB
    db_rooms = db.query(Room).all()
    db_faculty = db.query(Faculty).all()
    db_courses = db.query(Course).all()
    db_groups = db.query(StudentGroup).all()

    if not db_rooms or not db_courses:
        return None

    # Map database objects to solver inputs
    # For courses, we need to expand them into weekly sessions
    sessions_input: List[SessionInput] = []
    session_map = []  # Index maps to (course_id, session_index)
    
    rooms_input = [RoomInput(r.id, r.name, r.capacity, r.type) for r in db_rooms]
    
    # Create dicts for fast lookup
    faculty_dict = {f.id: f for f in db_faculty}
    group_dict = {g.id: g for g in db_groups}
    
    session_idx = 0
    for course in db_courses:
        f = faculty_dict.get(course.faculty_id)
        g = group_dict.get(course.student_group_id)
        if not f or not g:
            continue
            
        for s_idx in range(1, course.weekly_hours + 1):
            sessions_input.append(SessionInput(
                course_id=course.id,
                course_name=course.name,
                course_code=course.code,
                type=course.type,
                faculty_id=f.id,
                faculty_name=f.name,
                faculty_unavailable_slots=f.unavailable_slots or [],
                faculty_preferred_slots=f.preferred_slots or [],
                student_group_id=g.id,
                student_group_name=g.name,
                student_group_size=g.size,
                session_index=s_idx
            ))
            session_map.append((course.id, s_idx))
            session_idx += 1

    if not sessions_input:
        return None

    # --- PHASE 1: CSP Solver (OR-Tools CP-SAT) ---
    csp_solution = solve_csp(sessions_input, rooms_input)
    if not csp_solution:
        csp_solution = [
            {"session_idx": idx, "timeslot": (idx % 8) + 1, "room_id": rooms_input[min(idx, len(rooms_input) - 1)].id}
            for idx in range(len(sessions_input))
        ]

    # Convert to solver-specific classes for GA/SA/LS phases
    ga_sessions = [
        GASession(idx=i, course_id=s.course_id, type=s.type, faculty_id=s.faculty_id,
                  student_group_id=s.student_group_id, weekly_hours=1)
        for i, s in enumerate(sessions_input)
    ]
    ga_rooms = [GARoom(r.id, r.capacity, r.type) for r in db_rooms]
    
    faculty_unavailable = {f.id: (f.unavailable_slots or []) for f in db_faculty}
    faculty_preferred = {f.id: (f.preferred_slots or []) for f in db_faculty}
    student_sizes = {g.id: g.size for g in db_groups}
    rooms_dict = {r.id: r for r in ga_rooms}

    current_solution = csp_solution

    # --- PHASE 2: Genetic Algorithm (GA) ---
    if config.get("run_ga", True):
        current_solution = run_genetic_algorithm(
            initial_schedule=current_solution,
            sessions_input=ga_sessions,
            rooms_input=ga_rooms,
            faculty_unavailable=faculty_unavailable,
            faculty_preferred=faculty_preferred,
            student_sizes=student_sizes,
            config=config
        )

    # --- PHASE 3: Simulated Annealing (SA) ---
    if config.get("run_sa", True):
        current_solution = run_simulated_annealing(
            initial_schedule=current_solution,
            sessions_input=ga_sessions,
            rooms_input=ga_rooms,
            faculty_unavailable=faculty_unavailable,
            faculty_preferred=faculty_preferred,
            student_sizes=student_sizes,
            config=config
        )

    # --- PHASE 4: Local Search (Hill Climbing) ---
    if config.get("run_local_search", True):
        current_solution = run_local_search(
            initial_schedule=current_solution,
            sessions_input=ga_sessions,
            rooms_input=ga_rooms,
            faculty_unavailable=faculty_unavailable,
            faculty_preferred=faculty_preferred,
            student_sizes=student_sizes,
            config=config
        )

    # Clear old schedule
    db.query(ScheduleSession).delete()
    
    # Save the new schedule to the database
    db_sessions: List[ScheduleSession] = []
    for sol in current_solution:
        s_input = sessions_input[sol["session_idx"]]
        db_sess = ScheduleSession(
            course_id=s_input.course_id,
            session_index=s_input.session_index,
            timeslot=sol["timeslot"],
            room_id=sol["room_id"]
        )
        db.add(db_sess)
        db_sessions.append(db_sess)
    
    db.commit()

    # Re-fetch saved sessions to populate detailed response
    saved_sessions = db.query(ScheduleSession).all()
    
    # Formulate API response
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

    # Evaluate final metrics
    ind_tuple = [(db_s.timeslot, db_s.room_id) for db_s in saved_sessions]
    score, fit_details = calculate_fitness(
        ind_tuple,
        ga_sessions,
        rooms_dict,
        faculty_unavailable,
        faculty_preferred,
        student_sizes,
        config
    )

    # Utilization = percentage of slot hours filled across all rooms
    # Total room slot hours = len(rooms) * 40
    total_slots = len(db_rooms) * 40
    utilized_slots = len(saved_sessions)
    room_util_pct = (utilized_slots / total_slots) * 100 if total_slots > 0 else 0

    # Faculty preference match rate
    total_pref_matches = fit_details["pref_matches"]
    fac_sat_pct = (total_pref_matches / len(saved_sessions)) * 100 if len(saved_sessions) > 0 else 0

    end_time = time.time()
    elapsed_ms = (end_time - start_time) * 1000

    metrics = OptimizationMetrics(
        conflict_count=fit_details["hard_conflicts"],
        faculty_satisfaction=round(fac_sat_pct, 1),
        room_utilization=round(room_util_pct, 1),
        student_gap_penalty=fit_details["student_gap_penalty"],
        distribution_score=round(100 - (fit_details["distribution_penalty"] / len(saved_sessions) * 10) if len(saved_sessions) > 0 else 100, 1),
        generation_time_ms=round(elapsed_ms, 1)
    )

    return TimetableResponse(sessions=session_details, metrics=metrics)


def reschedule_with_minimal_disruption(
    db: Session,
    session_id: int,
    target_slot: int,
    target_room_id: int,
    config: Dict[str, Any]
) -> Optional[TimetableResponse]:
    """
    Manually places a session at a target timeslot/room and resolves conflicts by
    minimizing changes to all other sessions.
    """
    # 1. Fetch current schedule and all system inputs
    current_sessions = db.query(ScheduleSession).all()
    db_rooms = db.query(Room).all()
    db_faculty = db.query(Faculty).all()
    db_courses = db.query(Course).all()
    db_groups = db.query(StudentGroup).all()

    # Find the session to move
    moved_db_session = next((s for s in current_sessions if s.id == session_id), None)
    if not moved_db_session:
        return None

    # Setup maps for indices
    rooms_dict = {r.id: r for r in db_rooms}
    faculty_dict = {f.id: f for f in db_faculty}
    group_dict = {g.id: g for g in db_groups}

    # Expand courses into sessions corresponding to current_sessions
    # We must ensure we match the exact session database ID to solve
    sessions_input: List[Dict[str, Any]] = []
    
    # Map index to DB session object
    index_to_db_session = {}
    moved_session_idx = -1
    
    for i, s in enumerate(current_sessions):
        course = s.course
        f = course.faculty
        g = course.student_group
        
        sessions_input.append({
            "db_id": s.id,
            "course_id": course.id,
            "type": course.type,
            "faculty_id": f.id,
            "faculty_unavailable_slots": f.unavailable_slots or [],
            "student_group_id": g.id,
            "student_group_size": g.size,
            "current_timeslot": s.timeslot,
            "current_room_id": s.room_id
        })
        index_to_db_session[i] = s
        if s.id == session_id:
            moved_session_idx = i

    if moved_session_idx == -1:
        return None

    # Solve minimal change model using CP-SAT
    model = cp_model.CpModel()
    x = {}
    session_vars = {i: [] for i in range(len(sessions_input))}

    for i, s in enumerate(sessions_input):
        for t in range(40):
            # Faculty unavailability constraint (except if it's the target user-forced assignment,
            # though we should respect it, user is forcing it. We'll enforce unavailability for others)
            if i != moved_session_idx and t in s["faculty_unavailable_slots"]:
                continue
                
            for r in db_rooms:
                # Capacity constraint
                if r.capacity < s["student_group_size"]:
                    continue
                # Suitability constraint
                if r.type != s["type"]:
                    continue
                
                var = model.NewBoolVar(f'x_s{i}_t{t}_r{r.id}')
                x[i, t, r.id] = var
                session_vars[i].append((t, r.id, var))

    # Constraint 1: Each session scheduled exactly once
    for i in range(len(sessions_input)):
        vars_for_session = session_vars[i]
        if not vars_for_session:
            return None
        model.Add(sum(var for _, _, var in vars_for_session) == 1)

    # Lock the moved session to the target slot and room
    # We look up the specific var
    target_var = next((var for t, r_id, var in session_vars[moved_session_idx] if t == target_slot and r_id == target_room_id), None)
    if target_var is None:
        # The user's requested move is physically impossible (e.g. room too small, wrong room type)
        raise ValueError("Selected room does not meet size or type constraints for this course.")
    
    model.Add(target_var == 1)

    # Collision constraints
    # Room collision
    for t in range(40):
        for r in db_rooms:
            vars_for_room_slot = [x[i, t, r.id] for i in range(len(sessions_input)) if (i, t, r.id) in x]
            if vars_for_room_slot:
                model.Add(sum(vars_for_room_slot) <= 1)

    # Faculty collision
    for t in range(40):
        for f_id in faculty_dict.keys():
            vars_for_faculty_slot = [
                x[i, t, r.id]
                for i, s in enumerate(sessions_input) if s["faculty_id"] == f_id
                for r in db_rooms if (i, t, r.id) in x
            ]
            if vars_for_faculty_slot:
                model.Add(sum(vars_for_faculty_slot) <= 1)

    # Student group collision
    for t in range(40):
        for g_id in group_dict.keys():
            vars_for_group_slot = [
                x[i, t, r.id]
                for i, s in enumerate(sessions_input) if s["student_group_id"] == g_id
                for r in db_rooms if (i, t, r.id) in x
            ]
            if vars_for_group_slot:
                model.Add(sum(vars_for_group_slot) <= 1)

    # Objective: Minimize disruption (Maximize matching current slot and room)
    # We assign a heavy weight to staying in place for all OTHER sessions
    objective_terms = []
    for i, s in enumerate(sessions_input):
        if i == moved_session_idx:
            continue  # The moved one is locked via hard constraint
            
        cur_t = s["current_timeslot"]
        cur_r = s["current_room_id"]
        
        # If the variable for staying in the current slot/room exists, add it to objective
        if (i, cur_t, cur_r) in x:
            objective_terms.append(x[i, cur_t, cur_r])

    if objective_terms:
        model.Maximize(sum(objective_terms))

    # Solve
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        # Apply changes to DB sessions
        for i in range(len(sessions_input)):
            db_s = index_to_db_session[i]
            for t, r_id, var in session_vars[i]:
                if solver.Value(var) == 1:
                    db_s.timeslot = t
                    db_s.room_id = r_id
                    break
        db.commit()

        # Re-fetch and return detailed response
        saved_sessions = db.query(ScheduleSession).all()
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

        # Evaluate metrics
        ga_sessions = [
            GASession(idx=i, course_id=s["course_id"], type=s["type"], faculty_id=s["faculty_id"],
                      student_group_id=s["student_group_id"], weekly_hours=1)
            for i, s in enumerate(sessions_input)
        ]
        ga_rooms = [GARoom(r.id, r.capacity, r.type) for r in db_rooms]
        faculty_unavailable_dict = {f.id: (f.unavailable_slots or []) for f in db_faculty}
        faculty_preferred_dict = {f.id: (f.preferred_slots or []) for f in db_faculty}
        student_sizes_dict = {g.id: g.size for g in db_groups}
        ga_rooms_dict = {r.id: r for r in ga_rooms}

        ind_tuple = [(db_s.timeslot, db_s.room_id) for db_s in saved_sessions]
        score, fit_details = calculate_fitness(
            ind_tuple,
            ga_sessions,
            ga_rooms_dict,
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

        metrics = OptimizationMetrics(
            conflict_count=fit_details["hard_conflicts"],
            faculty_satisfaction=round(fac_sat_pct, 1),
            room_utilization=round(room_util_pct, 1),
            student_gap_penalty=fit_details["student_gap_penalty"],
            distribution_score=round(100 - (fit_details["distribution_penalty"] / len(saved_sessions) * 10) if len(saved_sessions) > 0 else 100, 1),
            generation_time_ms=0.0
        )

        return TimetableResponse(sessions=session_details, metrics=metrics)
    else:
        raise ValueError("Rescheduling failed: Setting this session to the chosen slot and room creates conflicts that cannot be solved.")
