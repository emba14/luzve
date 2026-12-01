-- LuzVE v0.2 — esquema Supabase
-- Pegar completo en: Supabase → SQL Editor → New query → Run
-- Idempotente: se puede ejecutar dos veces sin error.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- eventos
create table if not exists public.eventos (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  estado      text not null,
  municipio   text not null,
  parroquia   text not null,
  tipo        text not null check (tipo in ('corte','retorno','fluctuacion')),
  origen      text not null default 'manual' check (origen in ('manual','automatico','vecino')),
  nota        text,
  lat         double precision,
  lng         double precision,
  device_id   text
);
create index if not exists eventos_zona_idx
  on public.eventos (estado, municipio, parroquia, created_at desc);

-- ------------------------------------------------------------ programados
create table if not exists public.programados (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  estado      text not null,
  municipio   text not null,
  parroquia   text,
  fecha       date not null,
  h0          text,
  h1          text,
  fuente      text not null,
  url_fuente  text,
  verificados int not null default 0
);
create index if not exists programados_zona_idx
  on public.programados (estado, municipio, fecha);

-- ------------------------------------------------------------------- RLS
alter table public.eventos     enable row level security;
alter table public.programados enable row level security;

drop policy if exists eventos_read on public.eventos;
drop policy if exists eventos_ins  on public.eventos;
drop policy if exists prog_read    on public.programados;
drop policy if exists prog_ins     on public.programados;

-- lectura pública y alta anónima; sin update/delete desde el cliente
create policy eventos_read on public.eventos     for select to anon, authenticated using (true);
create policy eventos_ins  on public.eventos     for insert to anon, authenticated with check (true);
create policy prog_read    on public.programados for select to anon, authenticated using (true);
create policy prog_ins     on public.programados for insert to anon, authenticated with check (true);

grant select, insert on public.eventos     to anon, authenticated;
grant select, insert on public.programados to anon, authenticated;

-- ------------------------------------------------------- consulta rápida
-- Estado por parroquia en los últimos 40 min (para el mapa):
-- select parroquia,
--        count(*) filter (where tipo='corte')    as cortes,
--        count(*) filter (where tipo='retorno')  as retornos
--   from public.eventos
--  where estado='Zulia' and municipio='Maracaibo'
--    and created_at > now() - interval '40 minutes'
--  group by parroquia;
