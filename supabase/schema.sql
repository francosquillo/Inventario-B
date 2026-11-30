-- Inventario-B: esquema Postgres para Supabase (C-07a, design D1/D2/D9).
--
-- Se pega a mano en el SQL Editor de un proyecto Supabase VACIO. Va en una sola transaccion y NO es
-- idempotente a proposito: si las tablas ya existen falla sin tocar nada (el seed de catalogos es
-- "solo al crear", como en SQLite). No contiene datos reales ni secretos.
--
-- Seguridad:
--   S2  RLS habilitado en las 13 tablas, SIN politicas: la clave secreta (service_role) saltea RLS y
--       cualquier clave publica (anon/authenticated) queda sin filas.
--   S3  Se revocan los privilegios por defecto de anon/authenticated/public sobre tablas, secuencias
--       y funciones; solo service_role ejecuta las funciones.
--   S4  Todas las funciones son security invoker (nunca security definer) con search_path vacio y
--       nombres calificados.

begin;

-- ---------------------------------------------------------------------------------------------
-- Tablas (13). Mapeo desde SQLite: ver design.md D1.
-- ---------------------------------------------------------------------------------------------

create table public.usuarios (
    id bigint generated always as identity primary key,
    username text not null unique,
    password_hash text not null,
    salt text not null,
    created_at timestamptz not null default now()
);

create table public.categorias (
    id bigint generated always as identity primary key,
    clave text not null unique
        check (char_length(clave) between 1 and 30 and clave ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    nombre text not null check (char_length(btrim(nombre)) between 1 and 40)
);
create unique index categorias_nombre_lower_uq on public.categorias (lower(nombre));

create table public.productos (
    id bigint generated always as identity primary key,
    codigo text not null unique,
    nombre text not null check (char_length(btrim(nombre)) > 0),
    stock integer not null default 0 check (stock >= 0),
    activo boolean not null default true,
    categoria_id bigint references public.categorias (id)
);
create index productos_categoria_idx on public.productos (categoria_id);

create table public.ordenes (
    id bigint generated always as identity primary key,
    numero text not null unique,
    fecha date not null,
    usuario_id bigint not null references public.usuarios (id),
    created_at timestamptz not null default now(),
    cliente text check (cliente is null or char_length(btrim(cliente)) between 1 and 80),
    celular text check (celular is null or char_length(celular) between 6 and 20),
    casco text check (casco is null or char_length(btrim(casco)) between 1 and 60),
    motor text check (motor is null or char_length(btrim(motor)) between 1 and 60),
    trailer text check (trailer is null or char_length(btrim(trailer)) between 1 and 60),
    fecha_ingreso date,
    fecha_egreso date,
    check (fecha_egreso is null or fecha_ingreso is null or fecha_egreso >= fecha_ingreso)
);
create index ordenes_fecha_idx on public.ordenes (fecha);
create index ordenes_usuario_idx on public.ordenes (usuario_id);

create table public.orden_items (
    orden_id bigint not null references public.ordenes (id) on delete cascade,
    producto_id bigint not null references public.productos (id),
    cantidad integer not null check (cantidad > 0),
    precio_centavos bigint check (precio_centavos is null or precio_centavos between 0 and 99999999999),
    primary key (orden_id, producto_id)
);
create index orden_items_producto_idx on public.orden_items (producto_id);

create table public.movimientos (
    id bigint generated always as identity primary key,
    fecha timestamptz not null default now(),
    producto_id bigint not null references public.productos (id),
    tipo text not null check (tipo in ('ingreso', 'egreso', 'ajuste')),
    cantidad integer not null check (cantidad > 0),
    usuario_id bigint not null references public.usuarios (id),
    stock_anterior integer check (stock_anterior is null or stock_anterior >= 0),
    stock_nuevo integer check (stock_nuevo is null or stock_nuevo >= 0),
    check (((tipo = 'ajuste') = (stock_anterior is not null))
           and ((tipo = 'ajuste') = (stock_nuevo is not null))),
    check (tipo <> 'ajuste'
           or (stock_nuevo <> stock_anterior and cantidad = abs(stock_nuevo - stock_anterior)))
);
create index movimientos_producto_idx on public.movimientos (producto_id);
create index movimientos_fecha_idx on public.movimientos (fecha);
create index movimientos_usuario_idx on public.movimientos (usuario_id);

create table public.procesos (
    id bigint generated always as identity primary key,
    clave text not null unique
        check (char_length(clave) between 1 and 30 and clave ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    nombre text not null check (char_length(btrim(nombre)) between 1 and 60)
);
create unique index procesos_nombre_lower_uq on public.procesos (lower(nombre));

create table public.orden_procesos (
    orden_id bigint not null references public.ordenes (id) on delete cascade,
    posicion integer not null check (posicion >= 1),
    nombre text not null check (char_length(btrim(nombre)) between 1 and 60),
    personalizado boolean not null,
    precio_centavos bigint check (precio_centavos is null or precio_centavos between 0 and 99999999999),
    primary key (orden_id, posicion)
);
create unique index orden_procesos_nombre_lower_uq on public.orden_procesos (orden_id, lower(nombre));

create table public.servicios_generales (
    id bigint generated always as identity primary key,
    clave text not null unique
        check (char_length(clave) between 1 and 30 and clave ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    nombre text not null check (char_length(btrim(nombre)) between 1 and 60)
);
create unique index servicios_generales_nombre_lower_uq on public.servicios_generales (lower(nombre));

create table public.servicio_chequeos (
    servicio_id bigint not null references public.servicios_generales (id) on delete cascade,
    posicion integer not null check (posicion >= 1),
    nombre text not null check (char_length(btrim(nombre)) between 1 and 60),
    primary key (servicio_id, posicion)
);
create unique index servicio_chequeos_nombre_lower_uq on public.servicio_chequeos (servicio_id, lower(nombre));

create table public.orden_servicio (
    orden_id bigint primary key references public.ordenes (id) on delete cascade,
    nombre text not null check (char_length(btrim(nombre)) between 1 and 60),
    precio_centavos bigint check (precio_centavos is null or precio_centavos between 0 and 99999999999)
);

create table public.orden_servicio_chequeos (
    orden_id bigint not null references public.orden_servicio (orden_id) on delete cascade,
    posicion integer not null check (posicion >= 1),
    nombre text not null check (char_length(btrim(nombre)) between 1 and 60),
    primary key (orden_id, posicion)
);
create unique index orden_servicio_chequeos_nombre_lower_uq
    on public.orden_servicio_chequeos (orden_id, lower(nombre));

create table public.orden_chequeo_final (
    orden_id bigint not null references public.ordenes (id) on delete cascade,
    clave text not null check (clave in ('combustible', 'puesta-en-marcha', 'check-list-y-verificacion-final', 'prueba-en-el-lago', 'limpieza-de-cortesia', 'entrega')),
    precio_centavos bigint check (precio_centavos is null or precio_centavos between 0 and 99999999999),
    primary key (orden_id, clave)
);

-- ---------------------------------------------------------------------------------------------
-- Seguridad: RLS sin politicas (S2).
-- ---------------------------------------------------------------------------------------------

alter table public.usuarios enable row level security;
alter table public.categorias enable row level security;
alter table public.productos enable row level security;
alter table public.ordenes enable row level security;
alter table public.orden_items enable row level security;
alter table public.movimientos enable row level security;
alter table public.procesos enable row level security;
alter table public.orden_procesos enable row level security;
alter table public.servicios_generales enable row level security;
alter table public.servicio_chequeos enable row level security;
alter table public.orden_servicio enable row level security;
alter table public.orden_servicio_chequeos enable row level security;
alter table public.orden_chequeo_final enable row level security;

-- ---------------------------------------------------------------------------------------------
-- Catalogos iniciales (solo al crear las tablas).
-- ---------------------------------------------------------------------------------------------

insert into public.categorias (clave, nombre) values
    ('motor', 'Motor'), ('aceite', 'Aceite'), ('filtro', 'Filtro');

insert into public.procesos (clave, nombre) values
    ('cambio-motor', 'Cambio motor'), ('cambio-filtro', 'Cambio filtro'), ('limpieza', 'Limpieza');

with servicio as (
    insert into public.servicios_generales (clave, nombre)
    values ('servicio-20-hs', 'Servicio 20 hs')
    returning id
)
insert into public.servicio_chequeos (servicio_id, posicion, nombre)
select servicio.id, c.posicion, c.nombre
from servicio,
     (values (1, 'Chequeo de motor'), (2, 'Chequeo de combustible'), (3, 'Chequeo eléctrico'))
         as c (posicion, nombre);

-- ---------------------------------------------------------------------------------------------
-- Funciones. Protocolo de errores de negocio (D2): errcode P0001, message = codigo cerrado y
-- detail = json con los datos. Todas security invoker, search_path vacio.
-- ---------------------------------------------------------------------------------------------

-- `stable`, no `immutable`: una immutable sin argumentos se precalcula en el plan cacheado y el
-- permiso EXECUTE deja de chequearse para anon (C-07b).
create function public.esquema_version() returns integer
language sql stable set search_path = ''
as $$ select 1 $$;

-- Entero estricto: acepta null o un numero JSON sin parte decimal; un texto ("10") o un decimal
-- se rechaza igual que el SQLite estricto (typeof = 'integer').
create function public._entero(j jsonb) returns bigint
language plpgsql immutable set search_path = ''
as $$
begin
    if j is null or jsonb_typeof(j) = 'null' then
        return null;
    end if;
    if jsonb_typeof(j) = 'number' and j::text ~ '^-?[0-9]+$' then
        return (j #>> '{}')::bigint;
    end if;
    raise exception using errcode = '22023', message = 'valor_no_entero';
end
$$;

create function public._json_producto(p_id bigint) returns jsonb
language sql stable set search_path = ''
as $$
    select jsonb_build_object(
        'id', p.id, 'codigo', p.codigo, 'nombre', p.nombre, 'stock', p.stock,
        'activo', p.activo, 'categoria', c.clave)
    from public.productos p
    left join public.categorias c on c.id = p.categoria_id
    where p.id = p_id
$$;

create function public._json_orden(p_id bigint) returns jsonb
language sql stable set search_path = ''
as $$
    select jsonb_build_object(
        'id', o.id,
        'numero', o.numero,
        'fecha', o.fecha,
        'usuario', u.username,
        'items', coalesce((
            select jsonb_agg(
                jsonb_build_object('codigo', p.codigo, 'nombre', p.nombre,
                                   'cantidad', i.cantidad, 'precio', i.precio_centavos)
                order by p.codigo collate "C")
            from public.orden_items i
            join public.productos p on p.id = i.producto_id
            where i.orden_id = o.id), '[]'::jsonb),
        'procesos', coalesce((
            select jsonb_agg(
                jsonb_build_object('nombre', x.nombre, 'personalizado', x.personalizado,
                                   'precio', x.precio_centavos)
                order by x.posicion)
            from public.orden_procesos x
            where x.orden_id = o.id), '[]'::jsonb),
        'servicio', (
            select jsonb_build_object(
                'nombre', s.nombre,
                'precio', s.precio_centavos,
                'chequeos', coalesce((
                    select jsonb_agg(c.nombre order by c.posicion)
                    from public.orden_servicio_chequeos c
                    where c.orden_id = s.orden_id), '[]'::jsonb))
            from public.orden_servicio s
            where s.orden_id = o.id),
        'chequeo_final', coalesce((
            select jsonb_agg(jsonb_build_object('clave', f.clave, 'precio', f.precio_centavos))
            from public.orden_chequeo_final f
            where f.orden_id = o.id), '[]'::jsonb),
        'datos', jsonb_build_object(
            'cliente', o.cliente, 'celular', o.celular, 'casco', o.casco, 'motor', o.motor,
            'trailer', o.trailer, 'fecha_ingreso', o.fecha_ingreso, 'fecha_egreso', o.fecha_egreso)
    )
    from public.ordenes o
    join public.usuarios u on u.id = o.usuario_id
    where o.id = p_id
$$;

-- Procesos, servicio y chequeo final de una orden (alta y edicion).
create function public._guardar_complementos(
    p_orden_id bigint, p_procesos jsonb, p_servicio jsonb, p_chequeo_final jsonb
) returns void
language plpgsql set search_path = ''
as $$
begin
    insert into public.orden_procesos (orden_id, posicion, nombre, personalizado, precio_centavos)
    select p_orden_id, t.n::integer, t.e ->> 'nombre', (t.e ->> 'personalizado')::boolean,
           public._entero(t.e -> 'precio')
    from jsonb_array_elements(coalesce(p_procesos, '[]'::jsonb)) with ordinality as t (e, n);

    if p_servicio is not null and jsonb_typeof(p_servicio) = 'object' then
        insert into public.orden_servicio (orden_id, nombre, precio_centavos)
        values (p_orden_id, p_servicio ->> 'nombre', public._entero(p_servicio -> 'precio'));

        insert into public.orden_servicio_chequeos (orden_id, posicion, nombre)
        select p_orden_id, t.n::integer, t.c #>> '{}'
        from jsonb_array_elements(coalesce(p_servicio -> 'chequeos', '[]'::jsonb))
             with ordinality as t (c, n);
    end if;

    insert into public.orden_chequeo_final (orden_id, clave, precio_centavos)
    select p_orden_id, e ->> 'clave', public._entero(e -> 'precio')
    from jsonb_array_elements(coalesce(p_chequeo_final, '[]'::jsonb)) as e;
end
$$;

-- --- Stock ---------------------------------------------------------------------------------

create function public.ingresar_stock(
    p_codigo text, p_cantidad integer, p_nombre text, p_usuario_id bigint, p_fecha timestamptz
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_prod public.productos;
    v_creado boolean := false;
    v_reactivado boolean := false;
begin
    loop
        select * into v_prod from public.productos where codigo = p_codigo for update;
        if found then
            v_reactivado := not v_prod.activo;
            update public.productos set stock = stock + p_cantidad, activo = true
            where id = v_prod.id;
            exit;
        end if;
        if p_nombre is null then
            raise exception using errcode = 'P0001', message = 'nombre_requerido',
                detail = jsonb_build_object('codigo', p_codigo)::text;
        end if;
        insert into public.productos (codigo, nombre, stock, activo)
        values (p_codigo, p_nombre, p_cantidad, true)
        on conflict (codigo) do nothing
        returning * into v_prod;
        if found then
            v_creado := true;
            exit;
        end if;
    end loop;

    insert into public.movimientos (fecha, producto_id, tipo, cantidad, usuario_id)
    values (p_fecha, v_prod.id, 'ingreso', p_cantidad, p_usuario_id);

    return jsonb_build_object(
        'producto', public._json_producto(v_prod.id), 'creado', v_creado, 'reactivado', v_reactivado);
end
$$;

create function public.egresar_stock(
    p_codigo text, p_cantidad integer, p_usuario_id bigint, p_fecha timestamptz
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_prod public.productos;
begin
    select * into v_prod from public.productos where codigo = p_codigo for update;
    if not found or not v_prod.activo then
        raise exception using errcode = 'P0001', message = 'producto_no_encontrado',
            detail = jsonb_build_object('codigo', p_codigo)::text;
    end if;
    if v_prod.stock < p_cantidad then
        raise exception using errcode = 'P0001', message = 'stock_insuficiente',
            detail = jsonb_build_object(
                'codigo', p_codigo, 'disponible', v_prod.stock, 'solicitado', p_cantidad)::text;
    end if;
    update public.productos set stock = stock - p_cantidad where id = v_prod.id;
    insert into public.movimientos (fecha, producto_id, tipo, cantidad, usuario_id)
    values (p_fecha, v_prod.id, 'egreso', p_cantidad, p_usuario_id);
    return public._json_producto(v_prod.id);
end
$$;

create function public.alta_producto(
    p_codigo text, p_nombre text, p_stock integer, p_usuario_id bigint, p_fecha timestamptz,
    p_categoria text
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_prod public.productos;
    v_categoria_id bigint;
    v_creado boolean;
begin
    select id into v_categoria_id from public.categorias where clave = p_categoria;

    select * into v_prod from public.productos where codigo = p_codigo for update;
    v_creado := not found;
    if v_creado then
        insert into public.productos (codigo, nombre, stock, activo, categoria_id)
        values (p_codigo, p_nombre, p_stock, true, v_categoria_id)
        on conflict (codigo) do nothing
        returning * into v_prod;
        if not found then  -- otro proceso lo creo entre la consulta y el alta
            raise exception using errcode = 'P0001', message = 'producto_duplicado',
                detail = jsonb_build_object('codigo', p_codigo)::text;
        end if;
        if p_stock > 0 then
            insert into public.movimientos (fecha, producto_id, tipo, cantidad, usuario_id)
            values (p_fecha, v_prod.id, 'ingreso', p_stock, p_usuario_id);
        end if;
    elsif v_prod.activo then
        raise exception using errcode = 'P0001', message = 'producto_duplicado',
            detail = jsonb_build_object('codigo', p_codigo)::text;
    else
        update public.productos
        set nombre = p_nombre, stock = p_stock, activo = true, categoria_id = v_categoria_id
        where id = v_prod.id;
        if p_stock <> v_prod.stock then
            insert into public.movimientos
                (fecha, producto_id, tipo, cantidad, usuario_id, stock_anterior, stock_nuevo)
            values (p_fecha, v_prod.id, 'ajuste', abs(p_stock - v_prod.stock), p_usuario_id,
                    v_prod.stock, p_stock);
        end if;
    end if;

    return jsonb_build_object(
        'producto', public._json_producto(v_prod.id), 'creado', v_creado, 'reactivado', not v_creado);
end
$$;

-- p_lineas: [{codigo, modo ('fijar'|'sumar'), valor, nombre, cambia_categoria, categoria}, ...]
create function public.modificar_stock(
    p_lineas jsonb, p_usuario_id bigint, p_fecha timestamptz
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_faltan text[];
    v_resultados jsonb := '[]'::jsonb;
    l record;
    v_prod public.productos;
    v_categoria_anterior text;
    v_anterior integer;
    v_nuevo integer;
    v_nombre text;
    v_categoria text;
    v_cambia_stock boolean;
    v_reactivado boolean;
begin
    if exists (
        select 1 from jsonb_array_elements(p_lineas) as e
        where public._entero(e -> 'valor') is null
    ) then
        raise exception using errcode = '22023', message = 'valor_no_entero';
    end if;

    select array_agg(t.e ->> 'codigo' order by t.n) into v_faltan
    from jsonb_array_elements(p_lineas) with ordinality as t (e, n)
    where not exists (select 1 from public.productos p where p.codigo = t.e ->> 'codigo');
    if v_faltan is not null then
        raise exception using errcode = 'P0001', message = 'productos_inexistentes',
            detail = jsonb_build_object('codigos', to_jsonb(v_faltan))::text;
    end if;

    perform 1 from public.productos
    where codigo in (select e ->> 'codigo' from jsonb_array_elements(p_lineas) as e)
    order by id for update;

    for l in
        select t.e as linea from jsonb_array_elements(p_lineas) with ordinality as t (e, n) order by t.n
    loop
        select * into v_prod from public.productos where codigo = l.linea ->> 'codigo';
        select c.clave into v_categoria_anterior
        from public.categorias c where c.id = v_prod.categoria_id;

        v_anterior := v_prod.stock;
        v_nuevo := case when l.linea ->> 'modo' = 'fijar'
                        then public._entero(l.linea -> 'valor')::integer
                        else v_anterior + public._entero(l.linea -> 'valor')::integer end;
        v_nombre := case when coalesce(l.linea ->> 'nombre', '') <> ''
                         then l.linea ->> 'nombre' else v_prod.nombre end;
        v_categoria := case when coalesce((l.linea ->> 'cambia_categoria')::boolean, false)
                            then l.linea ->> 'categoria' else v_categoria_anterior end;
        v_cambia_stock := v_nuevo <> v_anterior;
        v_reactivado := (not v_prod.activo) and v_cambia_stock and v_nuevo > 0;

        if v_cambia_stock or v_nombre <> v_prod.nombre or v_reactivado
           or v_categoria is distinct from v_categoria_anterior then
            update public.productos
            set nombre = v_nombre, stock = v_nuevo, activo = (activo or v_reactivado),
                categoria_id = (select c.id from public.categorias c where c.clave = v_categoria)
            where id = v_prod.id;
        end if;

        if v_cambia_stock then
            if l.linea ->> 'modo' = 'sumar' then
                insert into public.movimientos (fecha, producto_id, tipo, cantidad, usuario_id)
                values (p_fecha, v_prod.id, 'ingreso',
                        public._entero(l.linea -> 'valor')::integer, p_usuario_id);
            else
                insert into public.movimientos
                    (fecha, producto_id, tipo, cantidad, usuario_id, stock_anterior, stock_nuevo)
                values (p_fecha, v_prod.id, 'ajuste', abs(v_nuevo - v_anterior), p_usuario_id,
                        v_anterior, v_nuevo);
            end if;
        end if;

        v_resultados := v_resultados || jsonb_build_array(jsonb_build_object(
            'codigo', v_prod.codigo, 'nombre', v_nombre, 'stock', v_nuevo,
            'modo', l.linea ->> 'modo', 'stock_anterior', v_anterior,
            'nombre_anterior', v_prod.nombre, 'reactivado', v_reactivado,
            'categoria', v_categoria, 'categoria_anterior', v_categoria_anterior));
    end loop;

    return v_resultados;
end
$$;

-- p_desde inclusivo y p_hasta EXCLUSIVO (el backend manda los limites de dia en hora argentina).
create function public.listar_movimientos(
    p_codigo text, p_desde timestamptz, p_hasta timestamptz
) returns jsonb
language sql stable set search_path = ''
as $$
    select coalesce(jsonb_agg(
        jsonb_build_object(
            'id', m.id, 'fecha', m.fecha, 'codigo', p.codigo, 'nombre', p.nombre,
            'tipo', m.tipo, 'cantidad', m.cantidad, 'username', u.username,
            'stock_anterior', m.stock_anterior, 'stock_nuevo', m.stock_nuevo)
        order by m.fecha desc, m.id desc), '[]'::jsonb)
    from public.movimientos m
    join public.productos p on p.id = m.producto_id
    join public.usuarios u on u.id = m.usuario_id
    where (p_codigo is null or p.codigo = p_codigo)
      and (p_desde is null or m.fecha >= p_desde)
      and (p_hasta is null or m.fecha < p_hasta)
$$;

-- --- Ordenes -------------------------------------------------------------------------------

-- p_items: [{codigo, cantidad, precio}]; p_procesos: [{nombre, personalizado, precio}];
-- p_servicio: {nombre, chequeos[], precio} | null; p_datos: {cliente, celular, casco, motor,
-- trailer, fecha_ingreso, fecha_egreso}; p_chequeo_final: [{clave, precio}].
create function public.crear_orden(
    p_numero text, p_fecha date, p_items jsonb, p_usuario_id bigint, p_creada_en timestamptz,
    p_procesos jsonb, p_servicio jsonb, p_datos jsonb, p_chequeo_final jsonb
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_orden_id bigint;
    v_ausentes text[];
    v_faltantes jsonb;
begin
    if exists (select 1 from public.ordenes where numero = p_numero) then
        raise exception using errcode = 'P0001', message = 'orden_duplicada',
            detail = jsonb_build_object('numero', p_numero)::text;
    end if;

    perform 1 from public.productos
    where codigo in (select e ->> 'codigo' from jsonb_array_elements(p_items) as e)
    order by id for update;

    select array_agg(i.codigo order by i.n) into v_ausentes
    from (select t.e ->> 'codigo' as codigo, t.n
          from jsonb_array_elements(p_items) with ordinality as t (e, n)) i
    left join public.productos p on p.codigo = i.codigo and p.activo
    where p.id is null;
    if v_ausentes is not null then
        raise exception using errcode = 'P0001', message = 'productos_no_encontrados',
            detail = jsonb_build_object('codigos', to_jsonb(v_ausentes))::text;
    end if;

    select jsonb_agg(
        jsonb_build_object('codigo', i.codigo, 'disponible', p.stock, 'solicitado', i.cantidad)
        order by i.n) into v_faltantes
    from (select t.e ->> 'codigo' as codigo, public._entero(t.e -> 'cantidad') as cantidad, t.n
          from jsonb_array_elements(p_items) with ordinality as t (e, n)) i
    join public.productos p on p.codigo = i.codigo
    where p.stock < i.cantidad;
    if v_faltantes is not null then
        raise exception using errcode = 'P0001', message = 'stock_insuficiente_orden',
            detail = jsonb_build_object('faltantes', v_faltantes)::text;
    end if;

    begin
        insert into public.ordenes
            (numero, fecha, usuario_id, created_at, cliente, celular, casco, motor, trailer,
             fecha_ingreso, fecha_egreso)
        values
            (p_numero, p_fecha, p_usuario_id, p_creada_en, p_datos ->> 'cliente',
             p_datos ->> 'celular', p_datos ->> 'casco', p_datos ->> 'motor', p_datos ->> 'trailer',
             (p_datos ->> 'fecha_ingreso')::date, (p_datos ->> 'fecha_egreso')::date)
        returning id into v_orden_id;
    exception when unique_violation then  -- carrera: otra request creo el mismo numero
        raise exception using errcode = 'P0001', message = 'orden_duplicada',
            detail = jsonb_build_object('numero', p_numero)::text;
    end;

    insert into public.orden_items (orden_id, producto_id, cantidad, precio_centavos)
    select v_orden_id, p.id, public._entero(e -> 'cantidad'), public._entero(e -> 'precio')
    from jsonb_array_elements(p_items) as e
    join public.productos p on p.codigo = e ->> 'codigo';

    update public.productos p set stock = p.stock - i.cantidad
    from (select e ->> 'codigo' as codigo, public._entero(e -> 'cantidad') as cantidad
          from jsonb_array_elements(p_items) as e) i
    where p.codigo = i.codigo;

    perform public._guardar_complementos(v_orden_id, p_procesos, p_servicio, p_chequeo_final);

    return public._json_orden(v_orden_id);
end
$$;

create function public.listar_ordenes(p_numero text, p_desde date, p_hasta date) returns jsonb
language sql stable set search_path = ''
as $$
    select coalesce(jsonb_agg(public._json_orden(o.id) order by o.fecha desc, o.id desc), '[]'::jsonb)
    from public.ordenes o
    where (p_numero is null or o.numero = p_numero)
      and (p_desde is null or o.fecha >= p_desde)
      and (p_hasta is null or o.fecha <= p_hasta)
$$;

-- Devuelve {orden, ajustes[]}; `solicitado` de un faltante es la cantidad ADICIONAL.
create function public.editar_orden(
    p_numero text, p_fecha date, p_items jsonb, p_procesos jsonb, p_servicio jsonb,
    p_datos jsonb, p_chequeo_final jsonb, p_conservar_servicio boolean
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_orden_id bigint;
    v_servicio jsonb := p_servicio;
    v_ausentes text[];
    v_faltantes jsonb;
    v_deltas jsonb;
    v_ajustes jsonb := '[]'::jsonb;
    v_stock integer;
    r record;
begin
    select id into v_orden_id from public.ordenes where numero = p_numero for update;
    if not found then
        raise exception using errcode = 'P0001', message = 'orden_no_encontrada',
            detail = jsonb_build_object('numero', p_numero)::text;
    end if;

    if coalesce(p_conservar_servicio, false) then
        select jsonb_build_object(
                   'nombre', s.nombre,
                   'precio', p_servicio -> 'precio',
                   'chequeos', coalesce((
                       select jsonb_agg(c.nombre order by c.posicion)
                       from public.orden_servicio_chequeos c
                       where c.orden_id = s.orden_id), '[]'::jsonb))
        into v_servicio
        from public.orden_servicio s
        where s.orden_id = v_orden_id;
        if not found then
            raise exception using errcode = 'P0001', message = 'servicio_sin_conservar';
        end if;
    end if;

    perform 1 from public.productos
    where id in (select producto_id from public.orden_items where orden_id = v_orden_id)
       or codigo in (select e ->> 'codigo' from jsonb_array_elements(p_items) as e)
    order by id for update;

    select array_agg(i.codigo order by i.n) into v_ausentes
    from (select t.e ->> 'codigo' as codigo, public._entero(t.e -> 'cantidad') as cantidad, t.n
          from jsonb_array_elements(p_items) with ordinality as t (e, n)) i
    left join public.productos p on p.codigo = i.codigo
    left join public.orden_items oi on oi.orden_id = v_orden_id and oi.producto_id = p.id
    where p.id is null or ((not p.activo) and i.cantidad > coalesce(oi.cantidad, 0));
    if v_ausentes is not null then
        raise exception using errcode = 'P0001', message = 'productos_no_encontrados',
            detail = jsonb_build_object('codigos', to_jsonb(v_ausentes))::text;
    end if;

    select jsonb_agg(
        jsonb_build_object('codigo', i.codigo, 'disponible', p.stock,
                           'solicitado', i.cantidad - coalesce(oi.cantidad, 0))
        order by i.n) into v_faltantes
    from (select t.e ->> 'codigo' as codigo, public._entero(t.e -> 'cantidad') as cantidad, t.n
          from jsonb_array_elements(p_items) with ordinality as t (e, n)) i
    join public.productos p on p.codigo = i.codigo
    left join public.orden_items oi on oi.orden_id = v_orden_id and oi.producto_id = p.id
    where i.cantidad - coalesce(oi.cantidad, 0) > 0
      and p.stock < i.cantidad - coalesce(oi.cantidad, 0);
    if v_faltantes is not null then
        raise exception using errcode = 'P0001', message = 'stock_insuficiente_orden',
            detail = jsonb_build_object('faltantes', v_faltantes)::text;
    end if;

    -- Union antes/despues de productos, por codigo (orden binario).
    select coalesce(jsonb_agg(
        jsonb_build_object('id', p.id, 'codigo', p.codigo, 'nombre', p.nombre, 'stock', p.stock,
                           'activo', p.activo, 'anterior', coalesce(a.cantidad, 0),
                           'nueva', coalesce(n.cantidad, 0))
        order by p.codigo collate "C"), '[]'::jsonb) into v_deltas
    from public.productos p
    left join (select oi.producto_id, oi.cantidad
               from public.orden_items oi where oi.orden_id = v_orden_id) a
           on a.producto_id = p.id
    left join (select e ->> 'codigo' as codigo, public._entero(e -> 'cantidad') as cantidad
               from jsonb_array_elements(p_items) as e) n
           on n.codigo = p.codigo
    where a.producto_id is not null or n.codigo is not null;

    update public.ordenes
    set fecha = p_fecha, cliente = p_datos ->> 'cliente', celular = p_datos ->> 'celular',
        casco = p_datos ->> 'casco', motor = p_datos ->> 'motor', trailer = p_datos ->> 'trailer',
        fecha_ingreso = (p_datos ->> 'fecha_ingreso')::date,
        fecha_egreso = (p_datos ->> 'fecha_egreso')::date
    where id = v_orden_id;

    delete from public.orden_chequeo_final where orden_id = v_orden_id;
    delete from public.orden_servicio where orden_id = v_orden_id;
    delete from public.orden_procesos where orden_id = v_orden_id;
    delete from public.orden_items where orden_id = v_orden_id;

    insert into public.orden_items (orden_id, producto_id, cantidad, precio_centavos)
    select v_orden_id, p.id, public._entero(e -> 'cantidad'), public._entero(e -> 'precio')
    from jsonb_array_elements(p_items) as e
    join public.productos p on p.codigo = e ->> 'codigo';

    perform public._guardar_complementos(v_orden_id, p_procesos, v_servicio, p_chequeo_final);

    for r in
        select * from jsonb_to_recordset(v_deltas)
            as x (id bigint, codigo text, nombre text, stock integer, activo boolean,
                  anterior integer, nueva integer)
    loop
        continue when r.nueva = r.anterior;
        if r.nueva > r.anterior then
            update public.productos set stock = stock - (r.nueva - r.anterior)
            where id = r.id and activo and stock >= r.nueva - r.anterior;
            if not found then
                raise exception using errcode = 'XX000', message = 'no_se_pudo_ajustar_stock';
            end if;
            v_stock := r.stock - (r.nueva - r.anterior);
            v_ajustes := v_ajustes || jsonb_build_array(jsonb_build_object(
                'codigo', r.codigo, 'nombre', r.nombre, 'cantidad_anterior', r.anterior,
                'cantidad_nueva', r.nueva, 'stock', v_stock, 'reactivado', false));
        else
            update public.productos set stock = stock + (r.anterior - r.nueva), activo = true
            where id = r.id;
            v_stock := r.stock + (r.anterior - r.nueva);
            v_ajustes := v_ajustes || jsonb_build_array(jsonb_build_object(
                'codigo', r.codigo, 'nombre', r.nombre, 'cantidad_anterior', r.anterior,
                'cantidad_nueva', r.nueva, 'stock', v_stock, 'reactivado', not r.activo));
        end if;
    end loop;

    return jsonb_build_object('orden', public._json_orden(v_orden_id), 'ajustes', v_ajustes);
end
$$;

-- Devuelve {orden, reintegrado, reintegros[]}. No escribe movimientos (DD-09).
create function public.borrar_orden(p_numero text, p_reintegrar boolean) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_orden_id bigint;
    v_orden jsonb;
    v_reintegros jsonb := '[]'::jsonb;
    r record;
begin
    select id into v_orden_id from public.ordenes where numero = p_numero for update;
    if not found then
        raise exception using errcode = 'P0001', message = 'orden_no_encontrada',
            detail = jsonb_build_object('numero', p_numero)::text;
    end if;
    v_orden := public._json_orden(v_orden_id);

    if coalesce(p_reintegrar, false) then
        perform 1 from public.productos
        where id in (select producto_id from public.orden_items where orden_id = v_orden_id)
        order by id for update;

        for r in
            select i.cantidad, p.id, p.codigo, p.nombre, p.stock, p.activo
            from public.orden_items i
            join public.productos p on p.id = i.producto_id
            where i.orden_id = v_orden_id
            order by p.codigo collate "C"
        loop
            update public.productos set stock = stock + r.cantidad, activo = true where id = r.id;
            v_reintegros := v_reintegros || jsonb_build_array(jsonb_build_object(
                'codigo', r.codigo, 'nombre', r.nombre, 'cantidad', r.cantidad,
                'stock', r.stock + r.cantidad, 'reactivado', not r.activo));
        end loop;
    end if;

    delete from public.ordenes where id = v_orden_id;  -- cascade: items, procesos, servicio, chequeo

    return jsonb_build_object(
        'orden', v_orden, 'reintegrado', coalesce(p_reintegrar, false), 'reintegros', v_reintegros);
end
$$;

create function public.productos_en_ordenes(p_desde date, p_hasta date, p_codigo text) returns jsonb
language sql stable set search_path = ''
as $$
    select coalesce(jsonb_agg(
        jsonb_build_object('codigo', t.codigo, 'nombre', t.nombre, 'activo', t.activo,
                           'cantidad', t.cantidad, 'ordenes', t.ordenes, 'categoria', t.categoria)
        order by t.cantidad desc, t.codigo collate "C"), '[]'::jsonb)
    from (
        select p.codigo, p.nombre, p.activo, c.clave as categoria,
               sum(i.cantidad) as cantidad, count(*) as ordenes
        from public.orden_items i
        join public.ordenes o on o.id = i.orden_id
        join public.productos p on p.id = i.producto_id
        left join public.categorias c on c.id = p.categoria_id
        where o.fecha >= p_desde and o.fecha <= p_hasta
          and (p_codigo is null or p.codigo = p_codigo)
        group by p.id, p.codigo, p.nombre, p.activo, c.clave
    ) t
$$;

create function public.productos_usados() returns jsonb
language sql stable set search_path = ''
as $$
    select coalesce(jsonb_agg(
        jsonb_build_object('codigo', t.codigo, 'nombre', t.nombre, 'activo', t.activo)
        order by t.codigo collate "C"), '[]'::jsonb)
    from (
        select distinct p.codigo, p.nombre, p.activo
        from public.orden_items i
        join public.productos p on p.id = i.producto_id
    ) t
$$;

-- --- Servicios generales -------------------------------------------------------------------

-- p_crear = true: alta (clave y nombre unicos); false: modificar (p_nombre / p_chequeos opcionales:
-- null = no tocar). Todo o nada. Devuelve {clave, nombre, chequeos[]}.
create function public.guardar_servicio_general(
    p_clave text, p_nombre text, p_chequeos jsonb, p_crear boolean
) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_id bigint;
    v_reemplaza boolean := p_chequeos is not null and jsonb_typeof(p_chequeos) = 'array';
begin
    if p_crear then
        begin
            insert into public.servicios_generales (clave, nombre)
            values (p_clave, p_nombre) returning id into v_id;
        exception when unique_violation then
            raise exception using errcode = 'P0001', message = 'servicio_duplicado',
                detail = case
                    when exists (select 1 from public.servicios_generales where clave = p_clave)
                    then jsonb_build_object('campo', 'clave', 'valor', p_clave)::text
                    else jsonb_build_object('campo', 'nombre', 'valor', p_nombre)::text end;
        end;
        v_reemplaza := true;
    else
        select id into v_id from public.servicios_generales where clave = p_clave for update;
        if not found then
            raise exception using errcode = 'P0001', message = 'servicio_no_encontrado',
                detail = jsonb_build_object('clave', p_clave)::text;
        end if;
        if p_nombre is not null then
            begin
                update public.servicios_generales set nombre = p_nombre where id = v_id;
            exception when unique_violation then
                raise exception using errcode = 'P0001', message = 'servicio_duplicado',
                    detail = jsonb_build_object('campo', 'nombre', 'valor', p_nombre)::text;
            end;
        end if;
    end if;

    if v_reemplaza then
        delete from public.servicio_chequeos where servicio_id = v_id;
        insert into public.servicio_chequeos (servicio_id, posicion, nombre)
        select v_id, t.n::integer, t.c #>> '{}'
        from jsonb_array_elements(coalesce(p_chequeos, '[]'::jsonb)) with ordinality as t (c, n);
    end if;

    return (
        select jsonb_build_object(
            'clave', s.clave, 'nombre', s.nombre,
            'chequeos', coalesce((
                select jsonb_agg(c.nombre order by c.posicion)
                from public.servicio_chequeos c where c.servicio_id = s.id), '[]'::jsonb))
        from public.servicios_generales s where s.id = v_id);
end
$$;

-- ---------------------------------------------------------------------------------------------
-- Privilegios (S3): nada para anon/authenticated/public; todo para service_role (clave secreta).
-- ---------------------------------------------------------------------------------------------

revoke all on all tables in schema public from anon, authenticated, public;
revoke all on all sequences in schema public from anon, authenticated, public;
revoke all on all functions in schema public from anon, authenticated, public;

alter default privileges in schema public revoke all on tables from anon, authenticated, public;
alter default privileges in schema public revoke all on sequences from anon, authenticated, public;
alter default privileges in schema public revoke all on functions from anon, authenticated, public;

grant all on all tables in schema public to service_role;
grant usage, select on all sequences in schema public to service_role;

grant execute on function public.esquema_version() to service_role;
grant execute on function public._entero(jsonb) to service_role;
grant execute on function public._json_producto(bigint) to service_role;
grant execute on function public._json_orden(bigint) to service_role;
grant execute on function public._guardar_complementos(bigint, jsonb, jsonb, jsonb) to service_role;
grant execute on function public.ingresar_stock(text, integer, text, bigint, timestamptz) to service_role;
grant execute on function public.egresar_stock(text, integer, bigint, timestamptz) to service_role;
grant execute on function public.alta_producto(text, text, integer, bigint, timestamptz, text) to service_role;
grant execute on function public.modificar_stock(jsonb, bigint, timestamptz) to service_role;
grant execute on function public.listar_movimientos(text, timestamptz, timestamptz) to service_role;
grant execute on function public.crear_orden(text, date, jsonb, bigint, timestamptz, jsonb, jsonb, jsonb, jsonb) to service_role;
grant execute on function public.listar_ordenes(text, date, date) to service_role;
grant execute on function public.editar_orden(text, date, jsonb, jsonb, jsonb, jsonb, jsonb, boolean) to service_role;
grant execute on function public.borrar_orden(text, boolean) to service_role;
grant execute on function public.productos_en_ordenes(date, date, text) to service_role;
grant execute on function public.productos_usados() to service_role;
grant execute on function public.guardar_servicio_general(text, text, jsonb, boolean) to service_role;

commit;

-- Pide a la API de Supabase que recargue el esquema (las funciones nuevas quedan visibles).
notify pgrst, 'reload schema';
