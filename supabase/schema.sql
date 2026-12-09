-- Workforce Taxonomy Engine: read-only tables for the GPU-free React demo.
-- Run once in the Supabase SQL editor (Dashboard -> SQL Editor -> New query -> paste -> Run).
-- The frontend reads with the anon key; only the loader (src/export_supabase.py, service_role key kept in an
-- environment variable on Explorer, never in the repo or the frontend) writes. Row-level security allows the
-- anon role to SELECT and nothing else.

create table if not exists meta (
  key text primary key,
  value text not null
);

create table if not exists skill_topics (
  id integer primary key,
  name text not null,
  description text,
  group_name text,
  domain text,
  status text,                 -- keep / low_specificity / mixed_unresolved
  is_requirement boolean default false,
  size integer,
  esco_nearest text
);

create table if not exists task_topics (
  id text primary key,          -- e.g. OT007
  name text not null,
  description text,
  group_name text,
  domain text,
  status text,
  size integer,
  postings integer,
  job_families text,
  example_1 text, example_2 text, example_3 text
);

create table if not exists task_skill_mapping (
  task_id text references task_topics(id) on delete cascade,
  skill_id integer references skill_topics(id) on delete cascade,
  semantic double precision,
  cooccurrence double precision,
  shared_postings integer,
  affinity double precision,
  rank integer,
  primary key (task_id, skill_id)
);

-- One row per ready-to-run initiative: the engine's full answer, precomputed on Explorer.
create table if not exists examples (
  id text primary key,
  initiative text not null,
  source text,                  -- demo / gold set / test set
  status text,                  -- supported / partial / out_of_scope
  weak_match boolean,
  top_task_score double precision,
  phrases jsonb,                -- LLM decomposition used (may be empty)
  tasks jsonb,                  -- [{id, name, score, group, domain, evidence:[{quote, posting_title, agency, grounded}]}]
  skills jsonb,                 -- [{id, name, score, direct, via_tasks, linked_task, group, domain, evidence:[...]}]
  seniority jsonb
);

-- Headline numbers for the results page.
create table if not exists metrics (
  key text primary key,
  value double precision,
  label text,
  section text
);

alter table meta enable row level security;
alter table skill_topics enable row level security;
alter table task_topics enable row level security;
alter table task_skill_mapping enable row level security;
alter table examples enable row level security;
alter table metrics enable row level security;

do $$
declare t text;
begin
  foreach t in array array['meta','skill_topics','task_topics','task_skill_mapping','examples','metrics'] loop
    execute format('drop policy if exists "public read" on %I', t);
    execute format('create policy "public read" on %I for select to anon, authenticated using (true)', t);
  end loop;
end $$;
