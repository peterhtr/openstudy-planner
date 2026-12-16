# Project Blueprint (simplified)

**Status:** planning document. Only the items listed under "Implemented so far" at the end exist; everything else below is planned.

## Goal and audience
A simple, open-source study and practice tool for high school students and independent learners. Starts with Mathematics.

## MVP scope (v0.1.0)
1. Dashboard: subject overview, progress indicators, navigation.
2. Mathematics / Linear Equations: introduction, key concepts, worked examples, multiple-choice exercises with deterministic answer keys and explanations, retry.
3. Study planner: task create / list / edit / complete / delete, priority ordering.
4. Progress tracking: attempts stored locally, correct/incorrect counts, completion indicator, simple history.

## Out of scope
Authentication, public student sign-up, payments, school management, multi-user admin, integrated AI, external services.

## Requirements
- **Functional:** the items above.
- **Non-functional:** simple, modular, tested, documented, accessible (keyboard, contrast), responsive, low cost, no real personal data.

## Architecture (proposed)
React + TypeScript + Vite frontend talking REST to a FastAPI backend; SQLite via SQLAlchemy.

## Data model (proposed)
- `tasks(id, title, notes, priority, due_date, completed, created_at)`
- `attempts(id, lesson_slug, exercise_id, choice_index, correct, created_at)`

## Endpoints (proposed)
`GET /api/lessons`, `GET /api/lessons/{slug}`, `POST /api/exercises/{id}/answer`, `GET|DELETE /api/progress`, `GET|POST /api/tasks`, `PATCH|DELETE /api/tasks/{id}`.

## Acceptance criteria
Reproducible install and run; exercise and task flows work; tests and build pass with recorded results; no secrets, personal data or third-party material; limitations documented.

## Constraints
Original content only; independent of any other commercial project; no fabricated history.

## Implemented so far
- `openstudy.linear_equations`: exact solver for `a*x + b = 0` (standard library only).
- Local study-session core in the terminal: create and list tasks, start, voluntary pause with an optional next step and break length, resume, complete, with JSON storage outside the repository. Pure Python, no timers, no external services.

The planned stack above (React, FastAPI, SQLite) is unchanged. Moving from JSON files to a database and API is a later decision that will need migrations and tests. The session rules are kept in a separate module so an API can reuse them.
