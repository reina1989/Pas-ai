-- =====================================================================
-- PASÇAÍ — Pasteis & Açaí  |  Banco de dados para o Supabase
-- Cole este arquivo inteiro no SQL Editor do Supabase e clique em "Run".
--
-- ATENÇÃO: use um projeto Supabase NOVO e vazio.
-- Se você já rodou um script anterior (supabase.sql ou o do delivery)
-- neste mesmo projeto, rode ANTES o bloco de LIMPEZA abaixo
-- (tire os "--" do começo das linhas) para apagar o que era antigo.
-- =====================================================================

-- ---------- LIMPEZA (opcional: apaga tudo e recomeça) ----------
-- drop view if exists public.vw_cardapio, public.vw_adicionais;
-- drop table if exists public.produto_ingredientes, public.ingredientes,
--   public.itens_pedido, public.pedidos, public.clientes,
--   public.adicionais_sabores, public.produtos, public.categorias,
--   public.administradores, public.configuracoes cascade;
-- drop function if exists public.criar_pedido(jsonb, text, numeric, text, jsonb);
-- drop function if exists public.buscar_cliente_por_telefone(text);

-- =====================================================================
-- 1) TABELAS
-- =====================================================================

-- 1.1 Categorias
create table if not exists public.categorias (
  id             bigint generated always as identity primary key,
  nome           text not null unique,
  emoji          text not null default '🍽️',
  ordem_exibicao int  not null default 0
);

-- 1.2 Ingredientes (a "despensa" da loja)
--     disponivel = false  -> ingrediente EM FALTA
--     preco_adicional     -> quanto custa quando vendido como adicional/opcional
create table if not exists public.ingredientes (
  id              bigint generated always as identity primary key,
  nome            text not null unique,
  disponivel      boolean not null default true,
  preco_adicional numeric(10,2) not null default 0 check (preco_adicional >= 0),
  created_at      timestamptz not null default now()
);

-- 1.3 Produtos
create table if not exists public.produtos (
  id           bigint generated always as identity primary key,
  categoria_id bigint not null references public.categorias(id) on delete restrict,
  nome         text not null,
  descricao    text,
  preco        numeric(10,2) not null check (preco >= 0),
  imagem_url   text,
  emoji        text not null default '🍽️',
  ativo        boolean not null default true,
  created_at   timestamptz not null default now()
);

-- 1.4 Ligação produto <-> ingrediente
--     'principal' : essencial. Se estiver EM FALTA, o produto fica indisponível.
--     'opcional'  : faz parte da receita, mas não impede a venda.
--     'adicional' : extra que o cliente pode escolher pagando o preço do ingrediente
--                   (some da lista se estiver em falta).
create table if not exists public.produto_ingredientes (
  produto_id     bigint not null references public.produtos(id)     on delete cascade,
  ingrediente_id bigint not null references public.ingredientes(id) on delete cascade,
  tipo           text   not null default 'principal'
                 check (tipo in ('principal', 'opcional', 'adicional')),
  primary key (produto_id, ingrediente_id)
);

create index if not exists idx_produtos_categoria on public.produtos(categoria_id);
create index if not exists idx_pi_ingrediente     on public.produto_ingredientes(ingrediente_id);

-- =====================================================================
-- 2) ADMINISTRADOR
--    Só quem tem o e-mail nesta tabela consegue alterar o cardápio.
--    O mesmo e-mail precisa existir em Authentication > Users.
-- =====================================================================
create table if not exists public.administradores (
  email text primary key
);
insert into public.administradores (email)
values ('reinaldobarbosa@rocketmail.com')
on conflict do nothing;

-- Sem nenhuma regra (policy): ninguém lê esta tabela pela internet.
alter table public.administradores enable row level security;

create or replace function public.sou_admin()
returns boolean
language sql stable security definer
set search_path = public
as $$
  select exists (
    select 1 from public.administradores
    where lower(email) = lower(coalesce(auth.jwt() ->> 'email', ''))
  );
$$;
grant execute on function public.sou_admin() to anon, authenticated;

-- =====================================================================
-- 3) SEGURANÇA (RLS)  — todos LEEM o cardápio, só o ADMIN escreve
-- =====================================================================
alter table public.categorias            enable row level security;
alter table public.ingredientes          enable row level security;
alter table public.produtos              enable row level security;
alter table public.produto_ingredientes  enable row level security;

drop policy if exists "categorias_leitura_publica" on public.categorias;
drop policy if exists "categorias_admin"           on public.categorias;
create policy "categorias_leitura_publica" on public.categorias
  for select to anon, authenticated using (true);
create policy "categorias_admin" on public.categorias
  for all to authenticated using (public.sou_admin()) with check (public.sou_admin());

drop policy if exists "ingredientes_leitura_publica" on public.ingredientes;
drop policy if exists "ingredientes_admin"           on public.ingredientes;
create policy "ingredientes_leitura_publica" on public.ingredientes
  for select to anon, authenticated using (true);
create policy "ingredientes_admin" on public.ingredientes
  for all to authenticated using (public.sou_admin()) with check (public.sou_admin());

drop policy if exists "produtos_leitura_publica" on public.produtos;
drop policy if exists "produtos_admin"           on public.produtos;
create policy "produtos_leitura_publica" on public.produtos
  for select to anon, authenticated using (true);
create policy "produtos_admin" on public.produtos
  for all to authenticated using (public.sou_admin()) with check (public.sou_admin());

drop policy if exists "pi_leitura_publica" on public.produto_ingredientes;
drop policy if exists "pi_admin"           on public.produto_ingredientes;
create policy "pi_leitura_publica" on public.produto_ingredientes
  for select to anon, authenticated using (true);
create policy "pi_admin" on public.produto_ingredientes
  for all to authenticated using (public.sou_admin()) with check (public.sou_admin());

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

-- =====================================================================
-- 4) VIEWS — lógica de disponibilidade usada pelos dois sites
-- =====================================================================
create or replace view public.vw_cardapio
with (security_invoker = true) as
select
  p.id,
  p.categoria_id,
  c.nome            as categoria,
  c.ordem_exibicao,
  p.nome,
  p.descricao,
  p.preco,
  p.imagem_url,
  p.emoji,
  p.ativo,
  (select string_agg(i.nome, ', ' order by i.nome)
     from public.produto_ingredientes pi
     join public.ingredientes i on i.id = pi.ingrediente_id
    where pi.produto_id = p.id and pi.tipo = 'principal' and not i.disponivel
  ) as ingredientes_em_falta,
  (p.ativo and not exists (
     select 1
       from public.produto_ingredientes pi
       join public.ingredientes i on i.id = pi.ingrediente_id
      where pi.produto_id = p.id and pi.tipo = 'principal' and not i.disponivel
  )) as disponivel
from public.produtos p
join public.categorias c on c.id = p.categoria_id;

create or replace view public.vw_adicionais
with (security_invoker = true) as
select
  pi.produto_id,
  i.id as ingrediente_id,
  i.nome,
  i.preco_adicional,
  i.disponivel
from public.produto_ingredientes pi
join public.ingredientes i on i.id = pi.ingrediente_id
where pi.tipo = 'adicional';

grant select on public.vw_cardapio, public.vw_adicionais to anon, authenticated;

-- =====================================================================
-- 5) STORAGE: pasta pública "produtos" para as fotos
-- =====================================================================
insert into storage.buckets (id, name, public)
values ('produtos', 'produtos', true)
on conflict (id) do nothing;

drop policy if exists "fotos_leitura_publica" on storage.objects;
drop policy if exists "fotos_admin_envia"     on storage.objects;
drop policy if exists "fotos_admin_altera"    on storage.objects;
drop policy if exists "fotos_admin_apaga"     on storage.objects;
create policy "fotos_leitura_publica" on storage.objects
  for select using (bucket_id = 'produtos');
create policy "fotos_admin_envia" on storage.objects
  for insert to authenticated with check (bucket_id = 'produtos' and public.sou_admin());
create policy "fotos_admin_altera" on storage.objects
  for update to authenticated using (bucket_id = 'produtos' and public.sou_admin());
create policy "fotos_admin_apaga" on storage.objects
  for delete to authenticated using (bucket_id = 'produtos' and public.sou_admin());

-- =====================================================================
-- 6) CARDÁPIO DA PASÇAÍ
-- =====================================================================

-- 6.1 Categorias
insert into public.categorias (nome, emoji, ordem_exibicao) values
  ('Pastéis Salgados', '🥟', 1),
  ('Pastéis Doces',    '🍫', 2),
  ('Açaí',             '🍇', 3),
  ('Milk Shakes',      '🥤', 4),
  ('Sorvetes',         '🍨', 5),
  ('Bebidas',          '🧃', 6)
on conflict (nome) do nothing;

-- 6.2 Ingredientes
--     (a) usados como opcionais do açaí e adicionais dos pastéis (têm preço)
insert into public.ingredientes (nome, preco_adicional) values
  -- opcionais do açaí
  ('Creme de Ninho',    3.50), ('Nutella',          3.50), ('Bis',               4.00),
  ('Chokito',           4.00), ('Prestígio',        4.00), ('Kit Kat',           6.00),
  ('Baton',             3.00), ('Mousse sabores',   4.00), ('Banana',            2.00),
  ('Morango',           3.50), ('Aveia',            3.00), ('Granola',           3.00),
  ('Farinha Láctea',    3.00), ('Trento sabores',   4.00), ('Raspa de chocolate',4.00),
  ('Cobertura',         2.00), ('Bala de goma',     2.00), ('Doce de leite',     3.50),
  ('Leite condensado',  3.00), ('Leite em pó',      3.00), ('Confete',           3.00),
  ('Space Ball',        3.00), ('Nescau Ball',      3.00), ('Sucrilhos',         3.00),
  ('Coco',              2.00), ('Granulado',        3.00), ('Ovomaltine',        3.50),
  ('Paçoca',            2.00), ('Ouro Branco',      3.00), ('Sonho de valsa',    3.00),
  -- adicionais dos pastéis
  ('Maionese D''casa',  3.00), ('Cream cheese',     4.00), ('Catupiry',          2.00),
  ('Cheddar',           2.00), ('Bacon',            4.00), ('Queijo',            3.00),
  ('Tomate',            1.00), ('Milho',            1.00)
on conflict (nome) do nothing;

--     (b) ingredientes das receitas (sem preço de adicional)
insert into public.ingredientes (nome, preco_adicional) values
  ('Massa de pastel', 0), ('Carne', 0), ('Palmito', 0), ('Recheio de pizza', 0),
  ('Frango', 0), ('Calabresa', 0), ('Presunto', 0), ('Orégano', 0),
  ('Canela', 0), ('Chocolate', 0), ('Goiabada', 0),
  ('Polpa de açaí', 0), ('Sorvete', 0), ('Leite', 0), ('Picolé', 0)
on conflict (nome) do nothing;

-- 6.3 Produtos
insert into public.produtos (categoria_id, nome, descricao, preco, emoji)
select c.id, v.nome, v.descricao, v.preco, v.emoji
from public.categorias c
join (values
  -- Pastéis salgados
  ('Pastéis Salgados', 'Pastel de Carne',     'Pastel salgado de carne',                      7.00, '🥟'),
  ('Pastéis Salgados', 'Pastel de Queijo',    'Pastel salgado de queijo',                     7.00, '🧀'),
  ('Pastéis Salgados', 'Pastel de Palmito',   'Pastel salgado de palmito',                    8.00, '🥟'),
  ('Pastéis Salgados', 'Pastel de Pizza',     'Pastel salgado sabor pizza',                   7.00, '🍕'),
  ('Pastéis Salgados', 'Pastel de Frango',    'Pastel salgado de frango',                     7.00, '🍗'),
  ('Pastéis Salgados', 'Pastel de Calabresa', 'Pastel salgado de calabresa',                  7.00, '🥟'),
  ('Pastéis Salgados', 'Pastel Portuguesa',   'Presunto, queijo, milho e orégano',            7.00, '🥟'),
  -- Pastéis doces
  ('Pastéis Doces', 'Pastel de Banoff',            'Banana com doce de leite',                8.00, '🍌'),
  ('Pastéis Doces', 'Pastel de Chocolate',         'Pastel doce de chocolate',                8.00, '🍫'),
  ('Pastéis Doces', 'Pastel de Nutella',           'Pastel doce de Nutella',                  8.50, '🍫'),
  ('Pastéis Doces', 'Pastel de Banana c/ canela',  'Pastel doce de banana com canela',        8.00, '🍌'),
  ('Pastéis Doces', 'Pastel de Creme de Ninho',    'Pastel doce de creme de Ninho',           8.50, '🥛'),
  ('Pastéis Doces', 'Pastel de Banana c/ queijo',  'Pastel doce de banana com queijo',        8.00, '🍌'),
  ('Pastéis Doces', 'Pastel Romeu e Julieta',      'Pastel doce de queijo com goiabada',      8.00, '🥟'),
  ('Pastéis Doces', 'Pastel de Ouro Branco',       'Pastel doce de Ouro Branco',              8.50, '🍫'),
  -- Açaí
  ('Açaí', 'Açaí 200 ml',  'Escolha seus opcionais favoritos',  7.00, '🍇'),
  ('Açaí', 'Açaí 300 ml',  'Escolha seus opcionais favoritos',  8.00, '🍇'),
  ('Açaí', 'Açaí 400 ml',  'Escolha seus opcionais favoritos',  9.00, '🍇'),
  ('Açaí', 'Açaí 500 ml',  'Escolha seus opcionais favoritos', 10.00, '🍇'),
  ('Açaí', 'Açaí 700 ml',  'Escolha seus opcionais favoritos', 14.00, '🍇'),
  ('Açaí', 'Açaí 1 Litro', 'Escolha seus opcionais favoritos', 20.00, '🍇'),
  -- Milk shakes
  ('Milk Shakes', 'Milk Shake 300 ml', 'Milk shake cremoso', 10.00, '🥤'),
  ('Milk Shakes', 'Milk Shake 400 ml', 'Milk shake cremoso', 11.00, '🥤'),
  ('Milk Shakes', 'Milk Shake 500 ml', 'Milk shake cremoso', 12.00, '🥤'),
  ('Milk Shakes', 'Milk Shake 700 ml', 'Milk shake cremoso', 16.00, '🥤'),
  -- Sorvetes
  ('Sorvetes', 'Sorvete 1 bola',  'Uma bola de sorvete',  3.00, '🍨'),
  ('Sorvetes', 'Sorvete 2 bolas', 'Duas bolas de sorvete', 5.00, '🍨'),
  ('Sorvetes', 'Picolé',          'Temos picolés',         1.00, '🍡'),
  -- Bebidas
  ('Bebidas', 'Água',              'Água mineral',                 3.00, '💧'),
  ('Bebidas', 'Água com gás',      'Água mineral com gás',         3.50, '💧'),
  ('Bebidas', 'Refri (200ml)',     'Refrigerante 200 ml',          3.50, '🥤'),
  ('Bebidas', 'Refri lata',        'Refrigerante em lata',         5.50, '🥤'),
  ('Bebidas', 'Refri (600ml)',     'Refrigerante 600 ml',          8.00, '🥤'),
  ('Bebidas', 'Guaraná (1L)',      'Guaraná 1 litro',              7.00, '🥤'),
  ('Bebidas', 'Coca-cola (1L)',    'Coca-cola 1 litro',           10.00, '🥤'),
  ('Bebidas', 'Coca-cola (2L)',    'Coca-cola 2 litros',          15.00, '🥤'),
  ('Bebidas', 'Refrigerante (2L)', 'Refrigerante 2 litros',       12.00, '🥤')
) as v(categoria, nome, descricao, preco, emoji) on v.categoria = c.nome;

-- 6.4 Ingredientes PRINCIPAIS e OPCIONAIS de cada produto
--     (se um principal faltar, o produto fica indisponível no site)

-- Receitas específicas
insert into public.produto_ingredientes (produto_id, ingrediente_id, tipo)
select p.id, i.id, v.tipo
from (values
  ('Pastel de Carne',            'Carne',            'principal'),
  ('Pastel de Queijo',           'Queijo',           'principal'),
  ('Pastel de Palmito',          'Palmito',          'principal'),
  ('Pastel de Pizza',            'Recheio de pizza', 'principal'),
  ('Pastel de Frango',           'Frango',           'principal'),
  ('Pastel de Calabresa',        'Calabresa',        'principal'),
  ('Pastel Portuguesa',          'Presunto',         'principal'),
  ('Pastel Portuguesa',          'Queijo',           'principal'),
  ('Pastel Portuguesa',          'Milho',            'principal'),
  ('Pastel Portuguesa',          'Orégano',          'opcional'),
  ('Pastel de Banoff',           'Banana',           'principal'),
  ('Pastel de Banoff',           'Doce de leite',    'principal'),
  ('Pastel de Chocolate',        'Chocolate',        'principal'),
  ('Pastel de Nutella',          'Nutella',          'principal'),
  ('Pastel de Banana c/ canela', 'Banana',           'principal'),
  ('Pastel de Banana c/ canela', 'Canela',           'principal'),
  ('Pastel de Creme de Ninho',   'Creme de Ninho',   'principal'),
  ('Pastel de Banana c/ queijo', 'Banana',           'principal'),
  ('Pastel de Banana c/ queijo', 'Queijo',           'principal'),
  ('Pastel Romeu e Julieta',     'Queijo',           'principal'),
  ('Pastel Romeu e Julieta',     'Goiabada',         'principal'),
  ('Pastel de Ouro Branco',      'Ouro Branco',      'principal'),
  ('Sorvete 1 bola',             'Sorvete',          'principal'),
  ('Sorvete 2 bolas',            'Sorvete',          'principal'),
  ('Picolé',                     'Picolé',           'principal')
) as v(produto, ingrediente, tipo)
join public.produtos     p on p.nome = v.produto
join public.ingredientes i on i.nome = v.ingrediente
on conflict do nothing;

-- Massa de pastel: principal em TODOS os pastéis (salgados e doces)
insert into public.produto_ingredientes (produto_id, ingrediente_id, tipo)
select p.id, i.id, 'principal'
from public.produtos p
join public.categorias c on c.id = p.categoria_id
cross join public.ingredientes i
where c.nome in ('Pastéis Salgados', 'Pastéis Doces') and i.nome = 'Massa de pastel'
on conflict do nothing;

-- Polpa de açaí: principal em todos os tamanhos de açaí
insert into public.produto_ingredientes (produto_id, ingrediente_id, tipo)
select p.id, i.id, 'principal'
from public.produtos p
join public.categorias c on c.id = p.categoria_id
cross join public.ingredientes i
where c.nome = 'Açaí' and i.nome = 'Polpa de açaí'
on conflict do nothing;

-- Sorvete e leite: principais em todos os milk shakes
insert into public.produto_ingredientes (produto_id, ingrediente_id, tipo)
select p.id, i.id, 'principal'
from public.produtos p
join public.categorias c on c.id = p.categoria_id
cross join public.ingredientes i
where c.nome = 'Milk Shakes' and i.nome in ('Sorvete', 'Leite')
on conflict do nothing;

-- 6.5 ADICIONAIS

-- Opcionais do açaí: valem para todos os tamanhos
insert into public.produto_ingredientes (produto_id, ingrediente_id, tipo)
select p.id, i.id, 'adicional'
from public.produtos p
join public.categorias c on c.id = p.categoria_id
cross join public.ingredientes i
where c.nome = 'Açaí'
  and i.nome in (
    'Creme de Ninho', 'Nutella', 'Bis', 'Chokito', 'Prestígio', 'Kit Kat', 'Baton',
    'Mousse sabores', 'Banana', 'Morango', 'Aveia', 'Granola', 'Farinha Láctea',
    'Trento sabores', 'Raspa de chocolate', 'Cobertura', 'Bala de goma', 'Doce de leite',
    'Leite condensado', 'Leite em pó', 'Confete', 'Space Ball', 'Nescau Ball', 'Sucrilhos',
    'Coco', 'Granulado', 'Ovomaltine', 'Paçoca', 'Ouro Branco', 'Sonho de valsa')
on conflict do nothing;

-- Adicionais dos pastéis salgados (no cardápio ficam ao lado dos salgados).
-- Obs.: se o ingrediente já é principal do pastel (ex.: Queijo no pastel de queijo),
-- ele não é repetido como adicional.
insert into public.produto_ingredientes (produto_id, ingrediente_id, tipo)
select p.id, i.id, 'adicional'
from public.produtos p
join public.categorias c on c.id = p.categoria_id
cross join public.ingredientes i
where c.nome = 'Pastéis Salgados'
  and i.nome in (
    'Maionese D''casa', 'Doce de leite', 'Cream cheese', 'Catupiry',
    'Cheddar', 'Bacon', 'Queijo', 'Tomate', 'Milho')
on conflict do nothing;

-- =====================================================================
-- 7) CONFERÊNCIA (opcional): mostra quantos produtos há em cada categoria
-- =====================================================================
select categoria, count(*) as produtos
from public.vw_cardapio
group by categoria, ordem_exibicao
order by ordem_exibicao;
