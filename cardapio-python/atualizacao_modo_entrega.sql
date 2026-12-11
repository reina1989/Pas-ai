-- =====================================================================
-- PASÇAÍ — Modos de entrega: por bairro, grátis ou fixa
-- =====================================================================
-- ATENÇÃO — NO BANCO ATUAL ESTE ARQUIVO É OPCIONAL:
--   As colunas já existem na tabela "configuracoes" do projeto real
--   (conferido em Database > Tables no painel do Supabase em
--   11/12/2026), e a linha única id=1 já está com
--   entrega_modo = 'bairro' e taxa_fixa = 0.00 (taxa_entrega = 0.00).
--   Rodar este arquivo nesse banco é seguro e NÃO muda o modo atual:
--   ele só garante colunas, padrões e regras que porventura faltem.
--   Ele existe como garantia idempotente para outro ambiente
--   (ex.: recriar o banco do zero), onde as colunas ainda não existam:
--     * entrega_modo -> 'bairro' (padrão), 'gratis' ou 'fixa'
--     * taxa_fixa    -> valor usado quando o modo é 'fixa'
--
-- Como usar (se for rodar):
--   1. Abra o Supabase do projeto -> SQL Editor -> New query.
--   2. Cole TODO este arquivo e clique em Run.
--   3. Pode rodar mais de uma vez sem problema (ele é idempotente:
--      não apaga nada e não sobrescreve o modo/valor já escolhidos).
--
-- A conexão dos sites com o banco NÃO muda: mesmo projeto, mesmas
-- chaves, mesmo .env e mesmo config.js.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1) Cria as colunas só se faltarem. Na criação da taxa_fixa, ela é
--    inicializada a partir da taxa_entrega que já existia.
-- ---------------------------------------------------------------------
do $$
begin
    if not exists (
        select 1 from information_schema.columns
        where table_schema = 'public'
          and table_name = 'configuracoes'
          and column_name = 'entrega_modo'
    ) then
        alter table public.configuracoes
            add column entrega_modo text not null default 'bairro';
    end if;

    if not exists (
        select 1 from information_schema.columns
        where table_schema = 'public'
          and table_name = 'configuracoes'
          and column_name = 'taxa_fixa'
    ) then
        alter table public.configuracoes
            add column taxa_fixa numeric not null default 0;

        -- Só na criação: a fixa começa com o valor da taxa_entrega antiga.
        update public.configuracoes
           set taxa_fixa = coalesce(taxa_entrega, 0);
    end if;
end $$;

-- ---------------------------------------------------------------------
-- 2) Garante os valores padrão para linhas futuras e corrige eventuais
--    valores vazios (sem tocar em escolhas já feitas).
-- ---------------------------------------------------------------------
alter table public.configuracoes
    alter column entrega_modo set default 'bairro',
    alter column taxa_fixa set default 0;

update public.configuracoes set entrega_modo = 'bairro' where entrega_modo is null;
update public.configuracoes set taxa_fixa = 0 where taxa_fixa is null;

alter table public.configuracoes
    alter column entrega_modo set not null,
    alter column taxa_fixa set not null;

-- ---------------------------------------------------------------------
-- 3) Regras de validade (checks), criadas só se ainda não existirem:
--    modo só pode ser 'bairro', 'gratis' ou 'fixa';
--    taxa fixa nunca pode ser negativa.
-- ---------------------------------------------------------------------
do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conname = 'configuracoes_entrega_modo_check'
          and conrelid = 'public.configuracoes'::regclass
    ) then
        alter table public.configuracoes
            add constraint configuracoes_entrega_modo_check
            check (entrega_modo in ('bairro', 'gratis', 'fixa'));
    end if;

    if not exists (
        select 1 from pg_constraint
        where conname = 'configuracoes_taxa_fixa_check'
          and conrelid = 'public.configuracoes'::regclass
    ) then
        alter table public.configuracoes
            add constraint configuracoes_taxa_fixa_check
            check (taxa_fixa >= 0);
    end if;
end $$;

comment on column public.configuracoes.entrega_modo is
    'Como a entrega é cobrada: bairro (taxa por bairro), gratis (R$ 0) ou fixa (valor único).';
comment on column public.configuracoes.taxa_fixa is
    'Valor da taxa quando entrega_modo = fixa.';

-- ---------------------------------------------------------------------
-- 4) Conferência (esta consulta roda junto e mostra o resultado).
--    No banco atual deve mostrar entrega_modo = 'bairro',
--    taxa_fixa = 0.00 e taxa_entrega = 0.00, sem nenhuma mudança.
-- ---------------------------------------------------------------------
select id, entrega_modo, taxa_fixa, taxa_entrega, loja_aberta
  from public.configuracoes
 where id = 1;

-- =====================================================================
-- Políticas de segurança (RLS): NENHUMA política nova é necessária
-- =====================================================================
-- Conferido no painel do Supabase em 11/12/2026 (somente leitura):
--   * configuracoes: leitura pública (anon/authenticated) e escrita
--     total para admin autenticado (política config_admin, sou_admin()).
--     -> O cliente lê entrega_modo/taxa_fixa e o admin grava,
--        sem política nova.
--   * bairros_entrega: leitura pública (anon/authenticated, incluindo
--     política só dos ativos) e escrita total para admin autenticado
--     (política bairros_admin, sou_admin()).
--     -> O cliente lê a lista de bairros e o admin grava, sem política nova.
-- Por isso este arquivo NÃO cria nem altera políticas.
-- =====================================================================
