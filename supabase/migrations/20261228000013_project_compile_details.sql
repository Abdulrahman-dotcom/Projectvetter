-- Task B: Project compile metadata columns (strictly additive; no DROP/DELETE/TRUNCATE).
-- Prefilled from project setup and editable on the Compile / Project Details screen.

alter table public.projects
    add column if not exists student_full_name text not null default '',
    add column if not exists matric_number text not null default '',
    add column if not exists faculty text not null default '',
    add column if not exists degree text not null default 'B.Sc.',
    add column if not exists submission_month text not null default '',
    add column if not exists submission_year text not null default '',
    add column if not exists dedication text not null default '',
    add column if not exists acknowledgements text not null default '',
    add column if not exists abstract text not null default '',
    add column if not exists signatories jsonb not null default '[]'::jsonb,
    add column if not exists compile_template text not null default 'academic_1_5';
