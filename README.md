📋 Executive Summary
System Architecture
Frontend: React 18 + TypeScript + Tailwind CSS with FullCalendar.js for timetable visualization
Backend: Python FastAPI (or Node.js NestJS) with PostgreSQL, Redis, and Celery for async tasks
AI Engine: Hybrid approach — CSP (OR-Tools) for hard constraints + Genetic Algorithm (DEAP) for soft constraint optimization + Simulated Annealing for fine-tuning
Infrastructure: Docker + Kubernetes + Nginx + Prometheus/Grafana monitoring
Core Algorithm (4-Phase Hybrid)
CSP Phase — Google OR-Tools CP-SAT solver ensures zero conflicts and satisfies all hard constraints
GA Phase — DEAP library optimizes workload balance, faculty preferences, and room utilization
SA Phase — Escapes local optima with temperature-based acceptance
Local Search — 2-opt swaps for final micro-optimizations
Evaluation Framework (100 Points)
Table
Category	Weight	Key Criteria
Functional Correctness	25%	Zero conflicts, accurate workload, all constraints met
Optimization Quality	20%	Workload balance, preference satisfaction, room utilization
Algorithm Performance	15%	<5 min for 50 classes, scalable to 200+
Dynamic Adaptability	15%	Fast re-scheduling, minimal disruption
User Experience	10%	Intuitive UI, responsive, accessible
Code Quality	10%	>80% test coverage, documentation, security
Innovation	5%	AI predictions, NLP, mobile app extras
Development Timeline (8 Weeks)
Weeks 1-2: Foundation — Database, API, Auth, CRUD
Weeks 3-4: Core AI — CSP, GA, SA, basic generation
Weeks 5-6: Dynamic features — Workload adjustment, temp timetables, conflict resolution
Weeks 7-8: Testing, reports, deployment, demo prep
Key Performance Targets
Conflict Rate: 0% (mandatory)
Workload Variance: <15% standard deviation
Preference Match: >70% satisfaction
Room Utilization: >85%
Generation Time: <5 minutes (50 classes)
Re-schedule Time: <30 seconds (single change)
The widget above provides the full interactive breakdown — click through each tab to explore the architecture diagram, algorithm flow, feature matrix, evaluation rubric, and development timeline in detail.
