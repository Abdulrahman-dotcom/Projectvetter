-- Allow marking prior unresolved chapter notes as 'superseded' when a new version
-- is uploaded, and add an owner-only UPDATE RLS policy on public.issues.
-- NOTE: No tables or user data are deleted or truncated.

do $$
declare
    v_conname text;
begin
    select c.conname into v_conname
    from pg_constraint c
    where c.conrelid = 'public.issues'::regclass
      and c.contype = 'c'
      and pg_get_constraintdef(c.oid) like '%status%'
      and pg_get_constraintdef(c.oid) not like '%superseded%'
    limit 1;

    if v_conname is not null then
        execute format('alter table public.issues drop constraint %I', v_conname);
    end if;

    if not exists (
        select 1
        from pg_constraint
        where conrelid = 'public.issues'::regclass
          and conname = 'chk_issues_status_allowed'
    ) then
        alter table public.issues
            add constraint chk_issues_status_allowed
            check (status in ('open', 'resolved', 'superseded'));
    end if;
end $$;

create policy "issues_update_own" on public.issues
    for update
    to authenticated
    using (
        exists (
            select 1 from public.vetting_reports r
            where r.id = issues.report_id and r.user_id = (select auth.uid())
        )
    )
    with check (
        exists (
            select 1 from public.vetting_reports r
            where r.id = issues.report_id and r.user_id = (select auth.uid())
        )
    );
