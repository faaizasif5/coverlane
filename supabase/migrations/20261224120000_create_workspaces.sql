-- Gives the transaction's user their own organization. The API may run this, but cannot add
-- organizations or memberships itself, so it can never add a user to an existing one (ADR 18).
-- Fails if the user already has an organization, and then nothing is saved.
create function app.create_workspace(organization_name text) returns void
language plpgsql security definer
set search_path = ''
as $$
declare
  new_user_id uuid := app.current_user_id();
  new_organization_id uuid;
begin
  if new_user_id is null then
    raise exception 'no user is set' using errcode = 'insufficient_privilege';
  end if;
  insert into app.organizations (name) values (organization_name)
    returning id into new_organization_id;
  insert into app.organization_members (user_id, organization_id)
    values (new_user_id, new_organization_id);
  -- Sample settings, not advice.
  insert into app.requirement_sets
    (organization_id, version, general_liability_each_occurrence, general_liability_aggregate,
     auto_liability, additional_insured)
    values (new_organization_id, 1, 1000000, 2000000, 1000000, true);
end
$$;

revoke execute on function app.create_workspace(text) from public;
grant execute on function app.create_workspace(text) to coverlane_api;

grant update (name) on app.organizations to coverlane_api;
-- Only new versions. A saved one never changes (ADR 12).
grant insert on app.requirement_sets to coverlane_api;
