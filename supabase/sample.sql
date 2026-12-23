-- Local development only: an organization for the account in scripts/sample-account.mjs.
insert into app.organizations (id, name)
values ('5a3e1c0e-0000-4000-8000-000000000001', 'Sample General Contractors Inc.')
on conflict do nothing;

insert into app.organization_members (user_id, organization_id)
values ('5a3e1c0e-0000-4000-8000-000000000002', '5a3e1c0e-0000-4000-8000-000000000001')
on conflict do nothing;
