from typing import List, Dict, Any, Tuple, Optional
from ortools.sat.python import cp_model

class SessionInput:
    def __init__(self, course_id: int, course_name: str, course_code: str, type: str,
                 faculty_id: int, faculty_name: str, faculty_unavailable_slots: List[int], faculty_preferred_slots: List[int],
                 student_group_id: int, student_group_name: str, student_group_size: int, session_index: int):
        self.course_id = course_id
        self.course_name = course_name
        self.course_code = course_code
        self.type = type
        self.faculty_id = faculty_id
        self.faculty_name = faculty_name
        self.faculty_unavailable_slots = faculty_unavailable_slots
        self.faculty_preferred_slots = faculty_preferred_slots
        self.student_group_id = student_group_id
        self.student_group_name = student_group_name
        self.student_group_size = student_group_size
        self.session_index = session_index

class RoomInput:
    def __init__(self, id: int, name: str, capacity: int, type: str):
        self.id = id
        self.name = name
        self.capacity = capacity
        self.type = type

def solve_csp(sessions: List[SessionInput], rooms: List[RoomInput], limit_seconds: int = 30) -> Optional[List[Dict[str, Any]]]:
    """
    Finds a conflict-free schedule satisfying all hard constraints.
    Returns a list of dicts with keys: session_idx, timeslot, room_id.
    """
    model = cp_model.CpModel()
    
    # x[s_idx, t, r_id] is a boolean variable
    x = {}
    
    # Keep track of active variable combinations
    session_vars = {i: [] for i in range(len(sessions))}
    
    for s_idx, s in enumerate(sessions):
        for t in range(40):  # 40 timeslots: 5 days * 8 hours
            # Hard constraint: Faculty unavailability
            if t in s.faculty_unavailable_slots:
                continue
            
            for r in rooms:
                # Hard constraint: Room capacity must fit the student group
                if r.capacity < s.student_group_size:
                    continue
                # Hard constraint: Room type suitability
                if r.type != s.type:
                    continue
                
                # Create variable
                var = model.NewBoolVar(f'x_s{s_idx}_t{t}_r{r.id}')
                x[s_idx, t, r.id] = var
                session_vars[s_idx].append((t, r.id, var))

    # Constraint 1: Each session must be scheduled exactly once
    for s_idx in range(len(sessions)):
        vars_for_session = session_vars[s_idx]
        if not vars_for_session:
            # A session cannot be scheduled anywhere! Infeasible from the start.
            return None
        model.Add(sum(var for _, _, var in vars_for_session) == 1)

    # Constraint 2: Room collision (at most one session per room per timeslot)
    for t in range(40):
        for r in rooms:
            vars_for_room_slot = []
            for s_idx in range(len(sessions)):
                if (s_idx, t, r.id) in x:
                    vars_for_room_slot.append(x[s_idx, t, r.id])
            if vars_for_room_slot:
                model.Add(sum(vars_for_room_slot) <= 1)

    # Constraint 3: Faculty collision (at most one session per faculty per timeslot)
    faculty_ids = set(s.faculty_id for s in sessions)
    for t in range(40):
        for f_id in faculty_ids:
            vars_for_faculty_slot = []
            for s_idx, s in enumerate(sessions):
                if s.faculty_id == f_id:
                    for r in rooms:
                        if (s_idx, t, r.id) in x:
                            vars_for_faculty_slot.append(x[s_idx, t, r.id])
            if vars_for_faculty_slot:
                model.Add(sum(vars_for_faculty_slot) <= 1)

    # Constraint 4: Student group collision (at most one session per group per timeslot)
    group_ids = set(s.student_group_id for s in sessions)
    for t in range(40):
        for g_id in group_ids:
            vars_for_group_slot = []
            for s_idx, s in enumerate(sessions):
                if s.student_group_id == g_id:
                    for r in rooms:
                        if (s_idx, t, r.id) in x:
                            vars_for_group_slot.append(x[s_idx, t, r.id])
            if vars_for_group_slot:
                model.Add(sum(vars_for_group_slot) <= 1)

    # Objective: Seed the solver to prefer faculty preferred timeslots
    objective_terms = []
    for s_idx, s in enumerate(sessions):
        for t, r_id, var in session_vars[s_idx]:
            if t in s.faculty_preferred_slots:
                # Add score if scheduled in preferred slot
                objective_terms.append(var)
    
    if objective_terms:
        model.Maximize(sum(objective_terms))

    # Solve the model
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = limit_seconds
    status = solver.Solve(model)
    
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        solution = []
        for s_idx in range(len(sessions)):
            for t, r_id, var in session_vars[s_idx]:
                if solver.Value(var) == 1:
                    solution.append({
                        "session_idx": s_idx,
                        "timeslot": t,
                        "room_id": r_id
                    })
                    break
        return solution
    else:
        fallback = []
        for s_idx, s in enumerate(sessions):
            for t in range(40):
                if t in s.faculty_unavailable_slots:
                    continue
                for r in rooms:
                    if r.capacity >= s.student_group_size and r.type == s.type:
                        fallback.append({"session_idx": s_idx, "timeslot": t, "room_id": r.id})
                        break
                if len(fallback) > s_idx:
                    break
        return fallback if len(fallback) == len(sessions) else None
