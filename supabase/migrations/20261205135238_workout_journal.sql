create schema if not exists training_private;
revoke all on schema training_private from public, anon, authenticated;
grant usage on schema training_private to authenticated;

create function training_private.valid_metric(
    value jsonb, minimum numeric, maximum numeric, integer_only boolean
) returns boolean language sql immutable set search_path = '' as $$
    select case
        when value is null or value = 'null'::jsonb then true
        when jsonb_typeof(value) <> 'number' then false
        else value::numeric between minimum and maximum
            and (not integer_only or value::numeric = trunc(value::numeric))
    end
$$;

create function training_private.valid_entries(entries jsonb)
returns boolean language sql immutable set search_path = '' as $$
    select case when jsonb_typeof(entries) is distinct from 'array' then false
    else jsonb_array_length(entries) between 1 and 50 and not exists (
        select 1 from jsonb_array_elements(entries) as items(item)
        where not case when jsonb_typeof(item) is distinct from 'object' then false
        else coalesce(
            jsonb_typeof(item -> 'exercise') = 'string'
            and char_length(btrim(item ->> 'exercise')) between 1 and 80
            and (item - array['exercise','reps','load_kg','duration_seconds','distance_m','effort']) = '{}'::jsonb
            and training_private.valid_metric(item -> 'reps', 1, 999, true)
            and training_private.valid_metric(item -> 'load_kg', 0, 2000, false)
            and training_private.valid_metric(item -> 'duration_seconds', 1, 86400, true)
            and training_private.valid_metric(item -> 'distance_m', 1, 500000, true)
            and training_private.valid_metric(item -> 'effort', 1, 10, true)
            and coalesce(item ->> 'reps', item ->> 'duration_seconds', item ->> 'distance_m') is not null
            and (item ->> 'load_kg' is null or item ->> 'reps' is not null),
            false
        ) end
    ) end
$$;

revoke all on function training_private.valid_metric(jsonb, numeric, numeric, boolean) from public, anon, authenticated;
revoke all on function training_private.valid_entries(jsonb) from public, anon, authenticated;
grant execute on function training_private.valid_metric(jsonb, numeric, numeric, boolean) to authenticated;
grant execute on function training_private.valid_entries(jsonb) to authenticated;

create table public.workouts (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
    kind text not null check (kind in ('planned', 'completed')),
    sport text not null check (sport in ('strength', 'running', 'tennis', 'other')),
    title text not null check (char_length(btrim(title)) between 1 and 80),
    day date not null check (day between date '0001-01-01' and date '9999-12-31'),
    notes text not null default '' check (char_length(notes) <= 2000),
    entries jsonb not null check (training_private.valid_entries(entries)),
    source_plan_id uuid unique,
    source_plan_kind text generated always as ('planned'::text) stored,
    unique (user_id, id, kind),
    foreign key (user_id, source_plan_id, source_plan_kind)
        references public.workouts (user_id, id, kind),
    check (source_plan_id is null or kind = 'completed')
);

create index workouts_user_day_idx on public.workouts(user_id, day, id);
alter table public.workouts enable row level security;

revoke all on public.workouts from public, anon, authenticated;
grant select, delete on public.workouts to authenticated;
grant insert (kind, sport, title, day, notes, entries, source_plan_id) on public.workouts to authenticated;
grant update (sport, title, day, notes, entries) on public.workouts to authenticated;

create policy workout_owner_select on public.workouts for select to authenticated
    using ((select auth.uid()) = user_id);
create policy workout_owner_insert on public.workouts for insert to authenticated
    with check ((select auth.uid()) = user_id);
create policy workout_owner_update on public.workouts for update to authenticated
    using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy workout_owner_delete on public.workouts for delete to authenticated
    using ((select auth.uid()) = user_id);
