-- =====================================================================
-- ATUALIZAÇÃO: botão ABERTO / FECHADO
-- Para quem JÁ rodou o supabase_pascai.sql antes. Cole no SQL Editor
-- do Supabase e clique em "Run". Não apaga nada do que já existe.
-- =====================================================================
-- =====================================================================
-- 3.1) LOJA ABERTA / FECHADA
--      Uma única linha guarda se a loja está aberta. Todos podem LER (o
--      site do cliente mostra "Aberto/Fechado"); só o ADMIN altera.
-- =====================================================================
create table if not exists public.configuracoes (
  id               int primary key default 1 check (id = 1),   -- sempre 1 linha só
  loja_aberta      boolean not null default true,
  mensagem_fechado text,                                       -- ex.: "Voltamos amanhã às 18h"
  atualizado_em    timestamptz not null default now()
);
insert into public.configuracoes (id, loja_aberta) values (1, true)
on conflict (id) do nothing;

alter table public.configuracoes enable row level security;
drop policy if exists "config_leitura_publica" on public.configuracoes;
drop policy if exists "config_admin"           on public.configuracoes;
create policy "config_leitura_publica" on public.configuracoes
  for select to anon, authenticated using (true);
create policy "config_admin" on public.configuracoes
  for all to authenticated using (public.sou_admin()) with check (public.sou_admin());

