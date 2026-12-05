begin;
do $$
declare
    first_user uuid := gen_random_uuid();
    second_user uuid := gen_random_uuid();
    plan_id uuid;
begin
    insert into auth.users (id) values (first_user), (second_user);
    perform set_config('request.jwt.claim.sub', first_user::text, true);
    execute 'set local role authenticated';
    insert into public.workouts (kind, sport, title, day, entries)
    values ('planned', 'strength', 'RLS test plan', current_date,
            '[{"exercise":"Squat","reps":5,"load_kg":20}]')
    returning id into plan_id;
    if (select count(*) from public.workouts where id = plan_id) <> 1 then
        raise exception 'Owner cannot read own plan';
    end if;
    perform set_config('request.jwt.claim.sub', second_user::text, true);
    if exists (select 1 from public.workouts where id = plan_id) then
        raise exception 'Cross-account read was allowed';
    end if;
    begin
        insert into public.workouts (kind, sport, title, day, entries, source_plan_id)
        values ('completed', 'strength', 'Unauthorized completion', current_date,
                '[{"exercise":"Squat","reps":5}]', plan_id);
        raise exception 'Cross-account plan linkage was allowed';
    exception when foreign_key_violation then null;
    end;
    perform set_config('request.jwt.claim.sub', first_user::text, true);
    begin
        insert into public.workouts (kind, sport, title, day, entries)
        values ('completed', 'strength', 'Invalid data', current_date,
                '[{"exercise":"Squat","reps":0}]');
        raise exception 'Invalid entry was accepted';
    exception when check_violation then null;
    end;
    insert into public.workouts (kind, sport, title, day, entries, source_plan_id)
    values ('completed', 'strength', 'Completion', current_date,
            '[{"exercise":"Squat","reps":4,"effort":8}]', plan_id);
    begin
        delete from public.workouts where id = plan_id;
        raise exception 'A completed plan was removed';
    exception when foreign_key_violation then null;
    end;
    execute 'reset role';
    if has_table_privilege('anon', 'public.workouts', 'select') then
        raise exception 'Anonymous callers have table access';
    end if;
end
$$;
rollback;
