import random
import math
from typing import List, Dict, Any, Tuple
from .genetic_solver import GASession, GARoom, calculate_fitness

def run_simulated_annealing(
    initial_schedule: List[Dict[str, Any]],
    sessions_input: List[GASession],
    rooms_input: List[GARoom],
    faculty_unavailable: Dict[int, List[int]],
    faculty_preferred: Dict[int, List[int]],
    student_sizes: Dict[int, int],
    config: Dict[str, float],
    steps: int = 1000,
    initial_temp: float = 100.0,
    cooling_rate: float = 0.99
) -> List[Dict[str, Any]]:
    """
    Runs Simulated Annealing to further fine-tune the schedule.
    """
    rooms_dict = {r.id: r for r in rooms_input}
    
    def to_ind(sched: List[Dict[str, Any]]) -> List[Tuple[int, int]]:
        sorted_sched = sorted(sched, key=lambda x: x["session_idx"])
        return [(x["timeslot"], x["room_id"]) for x in sorted_sched]
    
    def to_sched(ind: List[Tuple[int, int]]) -> List[Dict[str, Any]]:
        return [{"session_idx": idx, "timeslot": t, "room_id": r_id} for idx, (t, r_id) in enumerate(ind)]

    # Precompute possible choices for each session
    session_valid_choices = {}
    for s in sessions_input:
        choices = []
        for t in range(40):
            if t in faculty_unavailable.get(s.faculty_id, []):
                continue
            for r in rooms_input:
                if r.type == s.type and r.capacity >= student_sizes.get(s.student_group_id, 0):
                    choices.append((t, r.id))
        session_valid_choices[s.idx] = choices if choices else [(0, rooms_input[0].id)]

    current_ind = to_ind(initial_schedule)
    current_score, _ = calculate_fitness(current_ind, sessions_input, rooms_dict, faculty_unavailable, faculty_preferred, student_sizes, config)
    
    best_ind = list(current_ind)
    best_score = current_score
    
    temp = initial_temp
    
    for step in range(steps):
        if temp < 0.01:
            break
            
        # Select random session to mutate
        s_idx = random.randrange(len(current_ind))
        old_val = current_ind[s_idx]
        
        # Mutate
        new_val = random.choice(session_valid_choices[s_idx])
        if new_val == old_val:
            continue
            
        # Temporarily apply
        current_ind[s_idx] = new_val
        new_score, new_metrics = calculate_fitness(current_ind, sessions_input, rooms_dict, faculty_unavailable, faculty_preferred, student_sizes, config)
        
        # Calculate energy difference
        diff = new_score - current_score
        
        # Accept or reject
        accept = False
        if diff >= 0:
            accept = True
        else:
            # Avoid divide-by-zero or math overflow
            try:
                prob = math.exp(diff / temp)
                if random.random() < prob:
                    accept = True
            except OverflowError:
                accept = False
                
        if accept:
            current_score = new_score
            # If it's the best so far, record it
            if current_score > best_score:
                best_score = current_score
                best_ind = list(current_ind)
        else:
            # Revert change
            current_ind[s_idx] = old_val
            
        # Cool down
        temp *= cooling_rate
        
    return to_sched(best_ind)
