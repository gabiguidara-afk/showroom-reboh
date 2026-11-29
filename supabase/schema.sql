-- =====================================================================
-- SHOWROOM GRUPO REBOH — esquema do banco (Supabase / Postgres)
-- Rodar inteiro no SQL Editor do Supabase (Database > SQL Editor > New query)
-- =====================================================================

create extension if not exists "pgcrypto";

-- ---------------------------------------------------------------------
-- Lojas Hering do grupo
-- ---------------------------------------------------------------------
create table if not exists lojas (
  id          text primary key,            -- AC, DI, LG, MO, AB, IP
  nome        text not null,
  trabalha_kids boolean not null default true,
  ativa       boolean not null default true,
  ordem       int not null default 0
);

insert into lojas (id, nome, trabalha_kids, ordem) values
  ('AC', 'Aclimação',       true,  1),
  ('DI', 'Diogo de Faria',  false, 2),
  ('LG', 'Luís Góis',       true,  3),
  ('MO', 'Molière',         true,  4),
  ('AB', 'Abílio Soares',   true,  5),
  ('IP', 'Ipiranga',        true,  6)
on conflict (id) do update set nome = excluded.nome, trabalha_kids = excluded.trabalha_kids, ordem = excluded.ordem;

-- ---------------------------------------------------------------------
-- Showrooms (um por estação/ano)
-- ---------------------------------------------------------------------
create table if not exists showrooms (
  id          uuid primary key default gen_random_uuid(),
  nome        text not null,                -- ex.: "Verão 27", "Outono 27"
  colecao     text,
  data_evento date,
  status      text not null default 'rascunho'  -- rascunho | em_andamento | aprovado | pedido_lancado
    check (status in ('rascunho','em_andamento','aprovado','pedido_lancado')),
  teste       boolean not null default false,  -- ambiente de treino (showroom 2026)
  criado_em   timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- Itens do PDF de lançamentos
-- ---------------------------------------------------------------------
create table if not exists itens (
  id            uuid primary key default gen_random_uuid(),
  showroom_id   uuid not null references showrooms(id) on delete cascade,
  referencia    text not null,              -- código do produto na Hering
  cor_codigo    text,
  cor_nome      text,
  descricao     text not null,
  linha         text,                       -- Feminino | Masculino | Kids | Básico...
  categoria     text,                       -- Camiseta, Calça, Vestido...
  grupo_grade   text,                       -- qual grade de tamanhos usa (ver grades_tamanho)
  preco_custo   numeric(10,2),
  preco_venda   numeric(10,2),
  pagina_pdf    int,
  imagem_url    text,
  ordem         int not null default 0,
  criado_em     timestamptz not null default now(),
  unique (showroom_id, referencia, cor_codigo)
);
create index if not exists itens_showroom_idx on itens (showroom_id, ordem);

-- ---------------------------------------------------------------------
-- Grades de tamanhos (quais tamanhos existem em cada grupo)
-- ---------------------------------------------------------------------
create table if not exists grades_tamanho (
  grupo     text not null,                  -- ADULTO_LETRA, ADULTO_NUM, KIDS...
  tamanho   text not null,
  ordem     int not null,
  primary key (grupo, tamanho)
);

insert into grades_tamanho (grupo, tamanho, ordem) values
  ('ADULTO_LETRA','PP',1),('ADULTO_LETRA','P',2),('ADULTO_LETRA','M',3),('ADULTO_LETRA','G',4),('ADULTO_LETRA','GG',5),('ADULTO_LETRA','XGG',6),
  ('ADULTO_NUM','36',1),('ADULTO_NUM','38',2),('ADULTO_NUM','40',3),('ADULTO_NUM','42',4),('ADULTO_NUM','44',5),('ADULTO_NUM','46',6),('ADULTO_NUM','48',7),
  ('KIDS','1',1),('KIDS','2',2),('KIDS','4',3),('KIDS','6',4),('KIDS','8',5),('KIDS','10',6),('KIDS','12',7),('KIDS','14',8),('KIDS','16',9)
on conflict do nothing;

-- ---------------------------------------------------------------------
-- Seleção feita no showroom (o "check" do item)
-- ---------------------------------------------------------------------
create table if not exists selecoes (
  item_id       uuid primary key references itens(id) on delete cascade,
  selecionado   boolean not null default false,
  observacao    text,
  selecionado_por text,
  atualizado_em timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- Histórico de vendas por tamanho (base da sugestão)
-- Alimentado pelo BI / pedidos anteriores. Uma linha por loja+chave+tamanho.
-- chave = categoria + linha (ex.: "CAMISETA|FEMININO"), para generalizar
-- entre coleções mesmo com referências novas.
-- ---------------------------------------------------------------------
create table if not exists historico_tamanhos (
  id          bigserial primary key,
  loja_id     text not null references lojas(id),
  chave       text not null,
  tamanho     text not null,
  qtd_vendida numeric not null default 0,
  qtd_comprada numeric not null default 0,
  periodo     text,                          -- ex.: "Verão 26"
  fonte       text,                          -- BI | pedido | planilha
  unique (loja_id, chave, tamanho, periodo, fonte)
);
create index if not exists hist_chave_idx on historico_tamanhos (chave, loja_id);

-- ---------------------------------------------------------------------
-- Grade sugerida / aprovada por item e loja
-- ---------------------------------------------------------------------
create table if not exists grades_item (
  id            uuid primary key default gen_random_uuid(),
  item_id       uuid not null references itens(id) on delete cascade,
  loja_id       text not null references lojas(id),
  tamanho       text not null,
  qtd_sugerida  int not null default 0,
  qtd_aprovada  int,                          -- null = ainda não aprovada
  unique (item_id, loja_id, tamanho)
);
create index if not exists grades_item_idx on grades_item (item_id, loja_id);

-- ---------------------------------------------------------------------
-- Pedido consolidado (o que vai para o portal da Hering)
-- ---------------------------------------------------------------------
create table if not exists pedidos (
  id            uuid primary key default gen_random_uuid(),
  showroom_id   uuid not null references showrooms(id) on delete cascade,
  loja_id       text not null references lojas(id),
  status        text not null default 'aguardando_portal'
    check (status in ('aguardando_portal','lancado','erro')),
  numero_portal text,
  lancado_em    timestamptz,
  observacao    text,
  unique (showroom_id, loja_id)
);

-- ---------------------------------------------------------------------
-- Visão pronta para o app: itens + seleção + totais
-- ---------------------------------------------------------------------
create or replace view v_itens_app as
select
  i.*,
  coalesce(s.selecionado, false) as selecionado,
  s.observacao,
  (select coalesce(sum(coalesce(g.qtd_aprovada, g.qtd_sugerida)),0) from grades_item g where g.item_id = i.id) as total_pecas,
  (select bool_and(g.qtd_aprovada is not null) from grades_item g where g.item_id = i.id) as grade_aprovada
from itens i
left join selecoes s on s.item_id = i.id;

-- ---------------------------------------------------------------------
-- Permissões: o app usa a chave pública (anon). Uso interno do grupo,
-- acesso protegido por PIN no próprio app. Se quiser trancar mais,
-- troque para auth do Supabase depois.
-- ---------------------------------------------------------------------
alter table lojas              enable row level security;
alter table showrooms          enable row level security;
alter table itens              enable row level security;
alter table grades_tamanho     enable row level security;
alter table selecoes           enable row level security;
alter table historico_tamanhos enable row level security;
alter table grades_item        enable row level security;
alter table pedidos            enable row level security;

do $$
declare t text;
begin
  foreach t in array array['lojas','showrooms','itens','grades_tamanho','selecoes','historico_tamanhos','grades_item','pedidos'] loop
    execute format('drop policy if exists anon_all on %I', t);
    execute format('create policy anon_all on %I for all to anon using (true) with check (true)', t);
  end loop;
end $$;

-- Atualização em tempo real (o celular da mãe e o do escritório veem a mesma seleção)
alter publication supabase_realtime add table selecoes;
alter publication supabase_realtime add table grades_item;
