from typing import List, Dict, Any, Tuple
from .genetic_solver import GASession, GARoom, calculate_fitness

def run_local_search(
    initial_schedule: List[Dict[str, Any]],
    sessions_input: List[GASession],
    rooms_input: List[GARoom],
    faculty_unavailable: Dict[int, List[int]],
    faculty_preferred: Dict[int, List[int]],
    student_sizes: Dict[int, int],
    config: Dict[str, float],
    max_passes: int = 2
) -> List[Dict[str, Any]]:
    """
    Runs deterministic hill-climbing local search to optimize the schedule.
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

    improved = True
    passes = 0
    
    while improved and passes < max_passes:
        improved = False
        passes += 1
        
        for s_idx in range(len(current_ind)):
            best_choice = current_ind[s_idx]
            best_score = current_score
            
            # Try all valid choices for this session
            for choice in session_valid_choices[s_idx]:
                if choice == current_ind[s_idx]:
                    continue
                
                # Try swap
                old_val = current_ind[s_idx]
                current_ind[s_idx] = choice
                
                score, _ = calculate_fitness(current_ind, sessions_input, rooms_dict, faculty_unavailable, faculty_preferred, student_sizes, config)
                
                if score > best_score:
                    best_score = score
                    best_choice = choice
                
                # Revert
                current_ind[s_idx] = old_val
                
            # If we found an improvement, commit it
            if best_score > current_score:
                current_ind[s_idx] = best_choice
                current_score = best_score
                improved = True
                
    return to_sched(current_ind)
