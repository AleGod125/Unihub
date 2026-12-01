# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

- Frontend: Angular (`frontend/`).
- Backend: Python + Flask (`backend/`).
- Pinned by the user. No database, auth provider, or external services yet.

## What UniHub is

A centralized academic and student management platform for universities in Colombia. It replaces the fragmentation between the academic system (enrollment, schedules, grades, payments), the LMS (assignments, material), video meetings, email, and other tools with one single entry point for university life. The long-term vision is a "university operating system", not another LMS.

## Structure it models

Universidad → Facultad → Programa → Plan de estudios → Materias → Grupos → Profesores → Estudiantes → Actividades → Calificaciones. Data is relational and every view is scoped by role.

## Roles

Rector (whole institution) → Decano (faculty) → Director de programa (program) → Profesor (own groups) → Estudiante (own information). Each role has its own environment and permissions; visibility narrows down the hierarchy.

## Data and metrics

Academic data feeds indicators (performance, difficult subjects, attendance, grade evolution, participation, activity completion) and early-warning follow-up. Metrics are support tools for the institution, never automatic decisions about students.

## Commercial model

One plan only: **UniHub Standard**, $30.000 COP per student per semester, charged to the institution by student count (not per individual user). It includes the whole platform for all five roles; never create basic/premium tiers or limit features between roles.

- Semester cost = $30.000 × students. Monthly equivalent = semester ÷ 6. Annual = semester × 2.
- Example, 5.000 students: monthly $25.000.000, semester $150.000.000, annual $300.000.000 COP.
- $30.000 is the current reference price; it may be revised after a real cost study (infrastructure, implementation, support, value).

## Future vision (do not present or build yet)

AI-assisted class creation, bulk import of people/data from Excel/CSV, automated scheduling with constraints, automation of repetitive academic/administrative processes, and AI analysis to surface institutional patterns. These are ideas only: never present them as available features and never implement them until the user asks.

## Audience of the public site

Both: universities evaluating the platform (rectors, directors, IT), and members of a university already using it who come to sign in. Copy is in Spanish (Colombia).

## Brand

No existing brand assets. Identity is created from scratch. Royal blue ("azul rey") is a suggested primary but not mandatory. Must feel modern, technological, professional, clean, university, trustworthy, dynamic; never a generic admin template.

## Current scope (open decisions left to the user)

Phase 2 (2026-10): real infrastructure. Flask API + PostgreSQL in Docker, Alembic migrations, relational model of the whole institution, roles with permission + scope enforcement in the API, institutional email generation and domain validation, first sign-in activation (activation code + chosen password), 500 synthetic students for CUL (cul.edu.co), and the first functional workspace: Rectoría (metrics with period comparison, faculties and dean appointment, programs and pénsum, people performance, students directory, global finances).

Not built yet, by decision: dashboards for decano, director, profesor and estudiante (their accounts can sign in and see a "pending workspace" page), chat, meetings, assignments/evaluations UI, AI, scheduling, Excel import, external integrations, payment gateway. The user decides what gets built next.

## Institution configured

CUL — Corporación Universitaria Latinoamericana, domain cul.edu.co. All people in the database are synthetic (profiles.is_synthetic). Tuition values are the national private-university average per program (researched 2026), not CUL's own prices.
