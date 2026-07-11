# HackArena

## Executive Summary

HackArena is an AI-powered timetable generation and optimization platform designed to automate academic scheduling with high reliability and minimal manual intervention. The system combines constraint satisfaction, optimization, and intelligent re-scheduling to produce conflict-free timetables that balance faculty preferences, resource usage, and student workload.

## System Architecture

### Frontend
- React 18 + TypeScript
- Tailwind CSS
- FullCalendar.js for timetable visualization

### Backend
- Python FastAPI or Node.js NestJS
- PostgreSQL for structured data
- Redis for caching and queue management
- Celery for asynchronous tasks

### AI Engine
- Hybrid approach combining:
  - CSP with OR-Tools for hard constraints
  - Genetic Algorithm with DEAP for soft constraint optimization
  - Simulated Annealing for fine-tuning

### Infrastructure
- Docker for containerization
- Kubernetes for orchestration
- Nginx for reverse proxying
- Prometheus and Grafana for monitoring

## Core Algorithm (4-Phase Hybrid)

1. CSP Phase
   - Google OR-Tools CP-SAT solver ensures zero conflicts and satisfies all hard constraints.

2. GA Phase
   - DEAP library optimizes workload balance, faculty preferences, and room utilization.

3. SA Phase
   - Escapes local optima using temperature-based acceptance.

4. Local Search
   - 2-opt swaps for final micro-optimizations.

## Evaluation Framework (100 Points)

| Category | Weight | Key Criteria |
| --- | ---: | --- |
| Functional Correctness | 25% | Zero conflicts, accurate workload, all constraints met |
| Optimization Quality | 20% | Workload balance, preference satisfaction, room utilization |
| Algorithm Performance | 15% | Less than 5 minutes for 50 classes, scalable to 200+ |
| Dynamic Adaptability | 15% | Fast re-scheduling, minimal disruption |
| User Experience | 10% | Intuitive UI, responsive, accessible |
| Code Quality | 10% | More than 80% test coverage, documentation, security |
| Innovation | 5% | AI predictions, NLP, mobile app extras |

## Development Timeline (8 Weeks)

- Weeks 1-2: Foundation
  - Database, API, authentication, CRUD operations
- Weeks 3-4: Core AI
  - CSP, GA, SA, basic timetable generation
- Weeks 5-6: Dynamic features
  - Workload adjustment, temporary timetables, conflict resolution
- Weeks 7-8: Testing and deployment
  - Validation, reports, demo preparation

## Key Performance Targets

- Conflict Rate: 0% (mandatory)
- Workload Variance: Less than 15% standard deviation
- Preference Match: More than 70% satisfaction
- Room Utilization: More than 85%
- Generation Time: Less than 5 minutes for 50 classes
- Re-schedule Time: Less than 30 seconds for a single change
