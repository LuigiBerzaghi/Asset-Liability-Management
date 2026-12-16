-- Asset Liability Management · tabela única onde o app guarda o estado da partida.
-- Rodar uma vez no SQL Editor do Supabase (projeto gratuito).

create table if not exists public.alm_docs (
  partida       text        not null,
  nome          text        not null,
  dados         jsonb       not null,
  atualizado_em timestamptz not null default now(),
  primary key (partida, nome)
);

-- O app acessa com a chave "service_role", que ignora o RLS. Deixar o RLS ligado
-- e sem políticas impede qualquer acesso com a chave pública (anon).
alter table public.alm_docs enable row level security;
