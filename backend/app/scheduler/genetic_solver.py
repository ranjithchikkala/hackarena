import random
import time
from typing import List, Dict, Any, Tuple, Optional

class GASession:
    def __init__(self, idx: int, course_id: int, type: str, faculty_id: int, student_group_id: int, weekly_hours: int):
        self.idx = idx
        self.course_id = course_id
        self.type = type
        self.faculty_id = faculty_id
        self.student_group_id = student_group_id
        self.weekly_hours = weekly_hours

class GARoom:
    def __init__(self, id: int, capacity: int, type: str):
        self.id = id
        self.capacity = capacity
        self.type = type

def calculate_fitness(
    individual: List[Tuple[int, int]],  # List of (timeslot, room_id)
    sessions: List[GASession],
    rooms_dict: Dict[int, GARoom],
    faculty_unavailable: Dict[int, List[int]],
    faculty_preferred: Dict[int, List[int]],
    student_sizes: Dict[int, int],
    config: Dict[str, float]
) -> Tuple[float, Dict[str, Any]]:
    """
    Evaluates an individual schedule.
    Returns (fitness_score, detailed_metrics).
    """
    conflict_penalty = 10000
    
    # Weights from config
    w_pref = config.get("weight_faculty_pref", 1.0)
    w_consec = config.get("weight_consecutive_hours", 1.5)
    w_gaps = config.get("weight_student_gaps", 2.0)
    w_room_util = config.get("weight_room_utilization", 1.0)

    # 1. Collision counting (Hard Constraints)
    room_slot_bookings = {}       # (timeslot, room_id) -> list of session_idx
    faculty_slot_bookings = {}    # (timeslot, faculty_id) -> list of session_idx
    group_slot_bookings = {}      # (timeslot, group_id) -> list of session_idx
    
    hard_conflicts = 0
    faculty_pref_matches = 0
    
    for i, (t, r_id) in enumerate(individual):
        s = sessions[i]
        r = rooms_dict.get(r_id)

        # Check room capability & capacity
        if r is None or r.type != s.type or r.capacity < student_sizes.get(s.student_group_id, 0):
            hard_conflicts += 1

        # Check faculty unavailability
        if t in faculty_unavailable.get(s.faculty_id, []):
            hard_conflicts += 1

        # Bookings
        room_slot_bookings.setdefault((t, r_id), []).append(i)
        faculty_slot_bookings.setdefault((t, s.faculty_id), []).append(i)
        group_slot_bookings.setdefault((t, s.student_group_id), []).append(i)
        
        # Faculty preference match
        if t in faculty_preferred.get(s.faculty_id, []):
            faculty_pref_matches += 1

    # Overlap conflicts
    for bookings in room_slot_bookings.values():
        if len(bookings) > 1:
            hard_conflicts += (len(bookings) - 1)
            
    for bookings in faculty_slot_bookings.values():
        if len(bookings) > 1:
            hard_conflicts += (len(bookings) - 1)
            
    for bookings in group_slot_bookings.values():
        if len(bookings) > 1:
            hard_conflicts += (len(bookings) - 1)

    # 2. Soft Constraints
    # A. Faculty Consecutive Hours Penalty
    # We group faculty lectures/classes by day. Day = t // 8 (since 8 slots per day)
    consecutive_penalty = 0
    faculty_day_slots = {}  # (faculty_id, day) -> list of slots
    for i, (t, _) in enumerate(individual):
        s = sessions[i]
        day = t // 8
        faculty_day_slots.setdefault((s.faculty_id, day), []).append(t)
        
    for slots in faculty_day_slots.values():
        if len(slots) > 1:
            # Sort slots to check consecutive hours
            sorted_slots = sorted(slots)
            consec = 1
            for k in range(1, len(sorted_slots)):
                if sorted_slots[k] == sorted_slots[k-1] + 1:
                    consec += 1
                else:
                    if consec > 3:
                        consecutive_penalty += (consec - 3) * 15
                    consec = 1
            if consec > 3:
                consecutive_penalty += (consec - 3) * 15

    # B. Student Gaps Penalty
    # For each group and day, count gap slots (empty slots between first and last class of the day)
    student_gap_penalty = 0
    group_day_slots = {}  # (group_id, day) -> list of slots
    for i, (t, _) in enumerate(individual):
        s = sessions[i]
        day = t // 8
        group_day_slots.setdefault((s.student_group_id, day), []).append(t)
        
    for slots in group_day_slots.values():
        if len(slots) > 1:
            min_slot = min(slots)
            max_slot = max(slots)
            # Total slots span
            span = max_slot - min_slot + 1
            # Gap slots are those in span that are not in slots
            gaps = span - len(slots)
            student_gap_penalty += gaps * 10

    # C. Subject Distribution Penalty (Lec/Lab spread out)
    distribution_penalty = 0
    course_day_slots = {}  # (course_id, day) -> count of classes
    for i, (t, _) in enumerate(individual):
        s = sessions[i]
        if s.type == "Lecture":  # Only penalize multiple lectures of the same subject on the same day
            day = t // 8
            course_day_slots.setdefault((s.course_id, day), 0)
            course_day_slots[(s.course_id, day)] += 1
            
    for count in course_day_slots.values():
        if count > 1:
            distribution_penalty += (count - 1) * 20

    # D. Room Utilization Reward
    # Pack rooms to minimize spread
    # We reward rooms hosting multiple classes on the same day in contiguous slots.
    room_day_slots = {}  # (room_id, day) -> list of slots
    for i, (t, r_id) in enumerate(individual):
        day = t // 8
        room_day_slots.setdefault((r_id, day), []).append(t)
        
    room_utilization_reward = 0
    for slots in room_day_slots.values():
        # Reward having multiple classes in the same room
        if len(slots) > 1:
            room_utilization_reward += len(slots) * 5
            # Additional reward if slots are contiguous
            sorted_slots = sorted(slots)
            contig = 0
            for k in range(1, len(sorted_slots)):
                if sorted_slots[k] == sorted_slots[k-1] + 1:
                    contig += 1
            room_utilization_reward += contig * 10

    # Final fitness score
    score = (
        (faculty_pref_matches * 10 * w_pref)
        - (consecutive_penalty * w_consec)
        - (student_gap_penalty * w_gaps)
        - (distribution_penalty * 1.5)
        + (room_utilization_reward * w_room_util)
        - (hard_conflicts * conflict_penalty)
    )

    # Detailed metrics
    metrics = {
        "hard_conflicts": hard_conflicts,
        "pref_matches": faculty_pref_matches,
        "consecutive_penalty": consecutive_penalty,
        "student_gap_penalty": student_gap_penalty,
        "distribution_penalty": distribution_penalty,
        "room_utilization_reward": room_utilization_reward,
        "score": score
    }

    return score, metrics

def run_genetic_algorithm(
    initial_schedule: List[Dict[str, Any]],  # Output of CSP
    sessions_input: List[GASession],
    rooms_input: List[GARoom],
    faculty_unavailable: Dict[int, List[int]],
    faculty_preferred: Dict[int, List[int]],
    student_sizes: Dict[int, int],
    config: Dict[str, float],
    generations: int = 100,
    pop_size: int = 50,
    crossover_prob: float = 0.8,
    mutation_prob: float = 0.2
) -> List[Dict[str, Any]]:
    """
    Runs GA to optimize soft constraints.
    """
    rooms_dict = {r.id: r for r in rooms_input}
    
    # Helper to construct individual from a list of dicts
    def to_ind(sched: List[Dict[str, Any]]) -> List[Tuple[int, int]]:
        # Sort by session_idx to ensure order
        sorted_sched = sorted(sched, key=lambda x: x["session_idx"])
        return [(x["timeslot"], x["room_id"]) for x in sorted_sched]
    
    # Helper to construct schedule list of dicts from individual
    def to_sched(ind: List[Tuple[int, int]]) -> List[Dict[str, Any]]:
        return [{"session_idx": idx, "timeslot": t, "room_id": r_id} for idx, (t, r_id) in enumerate(ind)]

    # Initial individual from CSP
    base_ind = to_ind(initial_schedule)
    
    # Precompute possible slots and rooms for each session to speed up mutation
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

    # Populate
    population = [base_ind]
    # Initialize rest of population with perturbed versions of base_ind
    for _ in range(pop_size - 1):
        perturbed = list(base_ind)
        # Mutate 1 to 5 random sessions
        num_mutations = random.randint(1, min(5, len(base_ind)))
        for _ in range(num_mutations):
            s_idx = random.randrange(len(base_ind))
            perturbed[s_idx] = random.choice(session_valid_choices[s_idx])
        population.append(perturbed)

    best_ind = base_ind
    best_fit, _ = calculate_fitness(best_ind, sessions_input, rooms_dict, faculty_unavailable, faculty_preferred, student_sizes, config)

    for gen in range(generations):
        # Evaluate fitness
        fits_and_metrics = [
            (calculate_fitness(ind, sessions_input, rooms_dict, faculty_unavailable, faculty_preferred, student_sizes, config), ind)
            for ind in population
        ]
        
        # Sort population by fitness score descending
        fits_and_metrics.sort(key=lambda x: x[0][0], reverse=True)
        
        current_best_fit = fits_and_metrics[0][0][0]
        current_best_ind = fits_and_metrics[0][1]
        
        if current_best_fit > best_fit:
            best_fit = current_best_fit
            best_ind = current_best_ind

        # Tournament selection helper
        def tournament_select() -> List[Tuple[int, int]]:
            candidates = random.sample(fits_and_metrics, 3)
            candidates.sort(key=lambda x: x[0][0], reverse=True)
            return list(candidates[0][1])  # Copy the individual

        # Breed next generation
        next_population = [list(best_ind)]  # Elitism: keep best overall
        
        while len(next_population) < pop_size:
            parent1 = tournament_select()
            parent2 = tournament_select()
            
            # Crossover
            if random.random() < crossover_prob:
                crossover_point = random.randint(1, len(base_ind) - 1)
                child1 = parent1[:crossover_point] + parent2[crossover_point:]
                child2 = parent2[:crossover_point] + parent1[crossover_point:]
            else:
                child1, child2 = parent1, parent2

            # Mutation
            for child in (child1, child2):
                if len(next_population) < pop_size:
                    mutated_child = list(child)
                    if random.random() < mutation_prob:
                        s_idx = random.randrange(len(mutated_child))
                        mutated_child[s_idx] = random.choice(session_valid_choices[s_idx])
                    next_population.append(mutated_child)

        population = next_population

    return to_sched(best_ind)
