from __future__ import annotations

from typing import Any, Dict, List

from app.data.sample_data import SAMPLE_COURSES, SAMPLE_DAYS, SAMPLE_ROOMS, SAMPLE_TIMES


class SchedulerService:
    @staticmethod
    def generate_schedule(course_count: int = 6) -> Dict[str, Any]:
        selected_courses = sorted(SAMPLE_COURSES, key=lambda item: item["priority"], reverse=True)[:course_count]
        teacher_bookings: Dict[str, set[str]] = {teacher: set() for teacher in {course["teacher"] for course in selected_courses}}
        room_bookings: Dict[str, set[str]] = {room: set() for room in SAMPLE_ROOMS}

        assignments: List[Dict[str, Any]] = []

        for course in selected_courses:
            placed = False
            preferred_order = [course["preferred_day"], *[day for day in SAMPLE_DAYS if day != course["preferred_day"]]]

            for day in preferred_order:
                for slot in SAMPLE_TIMES:
                    room = next(
                        (room_name for room_name in SAMPLE_ROOMS if (day, slot) not in room_bookings[room_name]),
                        None,
                    )
                    if not room:
                        continue
                    if (day, slot) in teacher_bookings[course["teacher"]]:
                        continue

                    teacher_bookings[course["teacher"]].add((day, slot))
                    room_bookings[room].add((day, slot))
                    assignments.append(
                        {
                            "id": f"{course['code']}-{day}-{slot}",
                            "course": course["name"],
                            "code": course["code"],
                            "teacher": course["teacher"],
                            "room": room,
                            "day": day,
                            "time": slot,
                            "score": course["priority"] + (10 if day == course["preferred_day"] else 0),
                        }
                    )
                    placed = True
                    break
                if placed:
                    break

            if not placed:
                assignments.append(
                    {
                        "id": f"{course['code']}-overflow",
                        "course": course["name"],
                        "code": course["code"],
                        "teacher": course["teacher"],
                        "room": "TBD",
                        "day": "Pending",
                        "time": "Pending",
                        "score": course["priority"],
                    }
                )

        return {
            "summary": {
                "courseCount": len(selected_courses),
                "roomCount": len(SAMPLE_ROOMS),
                "generatedAt": "now",
                "conflictFree": len(assignments) == len(selected_courses),
            },
            "timetable": assignments,
        }
