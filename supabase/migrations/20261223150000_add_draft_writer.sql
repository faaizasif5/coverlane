-- Shows whether the LLM wrote a draft or the fixed wording was used. Until now, it always was.
alter table app.email_drafts add column written_by text;
update app.email_drafts set written_by = 'standard';
alter table app.email_drafts alter column written_by set not null;
alter table app.email_drafts add check (written_by in ('llm', 'standard'));
