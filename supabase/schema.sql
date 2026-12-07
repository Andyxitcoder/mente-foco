create table if not exists public.avaliacoes (
    id uuid primary key default gen_random_uuid(),
    nota smallint not null check (nota between 1 and 5),
    sugestao text check (
        sugestao is null or char_length(sugestao) between 1 and 1000
    ),
    criado_em timestamptz not null default now()
);

alter table public.avaliacoes enable row level security;

revoke all on table public.avaliacoes from anon, authenticated;
grant select, insert, update on table public.avaliacoes to service_role;
