-- Pasçaí: rode UMA vez no Supabase (SQL Editor > New query > Run).
-- Só ACRESCENTA coisas. Não apaga nem altera produtos, categorias, ingredientes ou administradores.

-- 1) Campos novos na configuração da loja (preencha depois no Table Editor)
alter table configuracoes add column if not exists whatsapp text;
alter table configuracoes add column if not exists taxa_entrega numeric(10,2) default 0;
alter table configuracoes add column if not exists endereco_loja text;

-- 2) Funções de apoio (evitam problemas de permissão)
create or replace function public.loja_esta_aberta() returns boolean
language sql security definer set search_path = public stable as $$
  select coalesce((select loja_aberta from configuracoes order by id limit 1), false) $$;

create or replace function public.eh_admin() returns boolean
language sql security definer set search_path = public stable as $$
  select exists (select 1 from administradores
                 where lower(email) = lower(coalesce(auth.jwt()->>'email',''))) $$;

grant execute on function public.loja_esta_aberta() to anon, authenticated;
grant execute on function public.eh_admin() to anon, authenticated;

-- 3) Pedidos
create table if not exists pedidos(
  id bigint generated always as identity primary key,
  user_id uuid default auth.uid(),
  nome text, telefone text, endereco text,
  tipo text default 'entrega',
  taxa numeric(10,2) default 0,
  pagamento text, troco text,
  itens jsonb, total numeric(10,2),
  status text default 'novo',
  criado_em timestamptz default now());
alter table pedidos enable row level security;

drop policy if exists "cliente faz pedido" on pedidos;
create policy "cliente faz pedido" on pedidos for insert to authenticated
  with check (user_id = auth.uid() and public.loja_esta_aberta());   -- trava no banco se a loja estiver fechada
drop policy if exists "cliente ve seus pedidos" on pedidos;
create policy "cliente ve seus pedidos" on pedidos for select to authenticated
  using (user_id = auth.uid());
drop policy if exists "admin ve pedidos" on pedidos;
create policy "admin ve pedidos" on pedidos for select to authenticated using (public.eh_admin());
drop policy if exists "admin atualiza pedidos" on pedidos;
create policy "admin atualiza pedidos" on pedidos for update to authenticated using (public.eh_admin());

-- 4) Clientes cadastrados (nome, telefone, rua, número, bairro)
create table if not exists clientes(
  id uuid primary key references auth.users on delete cascade,
  nome text, telefone text, email text, rua text, numero text, bairro text,
  criado_em timestamptz default now());
alter table clientes enable row level security;
drop policy if exists "ver meu cadastro" on clientes;
create policy "ver meu cadastro" on clientes for select to authenticated using (id = auth.uid());
drop policy if exists "editar meu cadastro" on clientes;
create policy "editar meu cadastro" on clientes for update to authenticated using (id = auth.uid());
drop policy if exists "admin ve clientes" on clientes;
create policy "admin ve clientes" on clientes for select to authenticated using (public.eh_admin());

create or replace function public.novo_cliente() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into clientes(id, nome, telefone, email, rua, numero, bairro)
  values (new.id, new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'telefone', new.email,
          new.raw_user_meta_data->>'rua', new.raw_user_meta_data->>'numero', new.raw_user_meta_data->>'bairro')
  on conflict do nothing;
  return new;
end $$;
drop trigger if exists ao_criar_usuario on auth.users;
create trigger ao_criar_usuario after insert on auth.users
  for each row execute function public.novo_cliente();

-- 5) Atualização em tempo real da loja aberta/fechada (ignora se já estiver ativa)
do $$ begin
  alter publication supabase_realtime add table configuracoes;
exception when others then null; end $$;
do $$ begin
  alter publication supabase_realtime add table produtos;
exception when others then null; end $$;
