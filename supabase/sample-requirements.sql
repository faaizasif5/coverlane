-- Local development only: what the sample organization asks of its vendors. No check can start
-- without it. Sample settings, not advice.
-- Its own file, because existing databases run new seed files but never changed ones.
insert into app.requirement_sets
  (organization_id, version, general_liability_each_occurrence, general_liability_aggregate,
   auto_liability, additional_insured)
values ('5a3e1c0e-0000-4000-8000-000000000001', 1, 1000000, 2000000, 1000000, true)
on conflict do nothing;
