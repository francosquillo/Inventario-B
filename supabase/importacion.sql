-- Inventario-B: importacion unica de datos a Supabase (C-07b, design D1/D4/D7).
--
-- Se pega a mano en el SQL Editor del proyecto (PRIMERO el de PRUEBA; en produccion solo cuando el
-- usuario lo decida, tras aprobar la simulacion), DESPUES de schema.sql. No contiene datos ni secretos.
--
--   importar_datos(p_datos jsonb)  copia las 13 tablas en UNA transaccion (todo o nada), conservando
--                                  ids, hashes y fechas, y deja las secuencias por encima del maximo.
--                                  Es TEMPORAL (S6): al terminar la migracion real se elimina con
--                                  `drop function public.importar_datos(jsonb);` y se revoca la
--                                  actualizacion de secuencias de mas abajo.
--   resumen_datos()                cifras de control (solo conteos y sumas, sin datos personales); puede
--                                  quedar instalada.
--
-- Seguridad (mismos criterios que schema.sql, S3/S4/S6):
--   - Ambas funciones son security invoker (nunca security definer), con search_path vacio y nombres
--     calificados.
--   - Solo service_role puede ejecutarlas; anon, authenticated y public no.
--   - setval exige privilegio UPDATE sobre la secuencia: se concede a service_role solo sobre las
--     7 secuencias de las tablas con identity, y el cierre de la migracion lo revoca.

begin;

-- ---------------------------------------------------------------------------------------------
-- resumen_datos(): cifras de control. Misma forma que `origen_sqlite.resumir` + `destino_vacio`
-- (verdadero si no hay datos operativos y los catalogos son exactamente los sembrados por schema.sql).
-- ---------------------------------------------------------------------------------------------

create function public.resumen_datos() returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_sembrado boolean;
begin
    v_sembrado :=
        coalesce((select array_agg(clave || ':' || nombre order by clave collate "C")
                  from public.categorias), '{}')
            = array['aceite:Aceite', 'filtro:Filtro', 'motor:Motor']
        and coalesce((select array_agg(clave || ':' || nombre order by clave collate "C")
                      from public.procesos), '{}')
            = array['cambio-filtro:Cambio filtro', 'cambio-motor:Cambio motor', 'limpieza:Limpieza']
        and coalesce((select array_agg(clave || ':' || nombre order by clave collate "C")
                      from public.servicios_generales), '{}')
            = array['servicio-20-hs:Servicio 20 hs']
        and coalesce((select array_agg(posicion || ':' || nombre order by posicion)
                      from public.servicio_chequeos), '{}')
            = array['1:Chequeo de motor', '2:Chequeo de combustible', '3:Chequeo eléctrico'];

    return jsonb_build_object(
        'filas', jsonb_build_object(
            'usuarios', (select count(*) from public.usuarios),
            'categorias', (select count(*) from public.categorias),
            'productos', (select count(*) from public.productos),
            'procesos', (select count(*) from public.procesos),
            'servicios_generales', (select count(*) from public.servicios_generales),
            'servicio_chequeos', (select count(*) from public.servicio_chequeos),
            'ordenes', (select count(*) from public.ordenes),
            'orden_items', (select count(*) from public.orden_items),
            'orden_procesos', (select count(*) from public.orden_procesos),
            'orden_servicio', (select count(*) from public.orden_servicio),
            'orden_servicio_chequeos', (select count(*) from public.orden_servicio_chequeos),
            'orden_chequeo_final', (select count(*) from public.orden_chequeo_final),
            'movimientos', (select count(*) from public.movimientos)),
        'stock_total', (select coalesce(sum(stock), 0) from public.productos),
        'items_cantidad', (select coalesce(sum(cantidad), 0) from public.orden_items),
        'movimientos_cantidad', (select coalesce(sum(cantidad), 0) from public.movimientos),
        'max_id', jsonb_build_object(
            'usuarios', (select max(id) from public.usuarios),
            'categorias', (select max(id) from public.categorias),
            'productos', (select max(id) from public.productos),
            'procesos', (select max(id) from public.procesos),
            'servicios_generales', (select max(id) from public.servicios_generales),
            'ordenes', (select max(id) from public.ordenes),
            'movimientos', (select max(id) from public.movimientos)),
        'destino_vacio',
            v_sembrado
            and not exists (select 1 from public.usuarios)
            and not exists (select 1 from public.productos)
            and not exists (select 1 from public.ordenes)
            and not exists (select 1 from public.movimientos)
    );
end
$$;

-- ---------------------------------------------------------------------------------------------
-- importar_datos(p_datos jsonb): una transaccion; cualquier error revierte todo.
-- p_datos = {"<tabla>": [ {columna: valor, ...}, ... ], ...} con las 13 tablas (fechas ISO 8601).
-- Errores de negocio: errcode P0001, message 'destino_no_vacio'.
-- ---------------------------------------------------------------------------------------------

create function public.importar_datos(p_datos jsonb) returns jsonb
language plpgsql set search_path = ''
as $$
declare
    v_tabla text;
    v_max bigint;
begin
    -- Nadie escribe mientras se copia, y el chequeo de destino vacio vale hasta el commit.
    lock table
        public.usuarios, public.categorias, public.productos, public.procesos,
        public.servicios_generales, public.servicio_chequeos, public.ordenes, public.orden_items,
        public.orden_procesos, public.orden_servicio, public.orden_servicio_chequeos,
        public.orden_chequeo_final, public.movimientos
        in exclusive mode;

    if not (public.resumen_datos() ->> 'destino_vacio')::boolean then
        raise exception using errcode = 'P0001', message = 'destino_no_vacio';
    end if;

    -- Los catalogos sembrados por schema.sql se reemplazan por los del origen.
    delete from public.servicio_chequeos where true;  -- `where` explicito: compatible con pg_safeupdate
    delete from public.servicios_generales where true;  -- `where` explicito: compatible con pg_safeupdate
    delete from public.procesos where true;  -- `where` explicito: compatible con pg_safeupdate
    delete from public.categorias where true;  -- `where` explicito: compatible con pg_safeupdate

    -- Orden de claves foraneas. Los ids vienen del origen (overriding system value).
    insert into public.usuarios overriding system value
        select * from jsonb_populate_recordset(null::public.usuarios, coalesce(p_datos -> 'usuarios', '[]'));
    insert into public.categorias overriding system value
        select * from jsonb_populate_recordset(null::public.categorias, coalesce(p_datos -> 'categorias', '[]'));
    insert into public.productos overriding system value
        select * from jsonb_populate_recordset(null::public.productos, coalesce(p_datos -> 'productos', '[]'));
    insert into public.procesos overriding system value
        select * from jsonb_populate_recordset(null::public.procesos, coalesce(p_datos -> 'procesos', '[]'));
    insert into public.servicios_generales overriding system value
        select * from jsonb_populate_recordset(
            null::public.servicios_generales, coalesce(p_datos -> 'servicios_generales', '[]'));
    insert into public.servicio_chequeos
        select * from jsonb_populate_recordset(
            null::public.servicio_chequeos, coalesce(p_datos -> 'servicio_chequeos', '[]'));
    insert into public.ordenes overriding system value
        select * from jsonb_populate_recordset(null::public.ordenes, coalesce(p_datos -> 'ordenes', '[]'));
    insert into public.orden_items
        select * from jsonb_populate_recordset(null::public.orden_items, coalesce(p_datos -> 'orden_items', '[]'));
    insert into public.orden_procesos
        select * from jsonb_populate_recordset(
            null::public.orden_procesos, coalesce(p_datos -> 'orden_procesos', '[]'));
    insert into public.orden_servicio
        select * from jsonb_populate_recordset(
            null::public.orden_servicio, coalesce(p_datos -> 'orden_servicio', '[]'));
    insert into public.orden_servicio_chequeos
        select * from jsonb_populate_recordset(
            null::public.orden_servicio_chequeos, coalesce(p_datos -> 'orden_servicio_chequeos', '[]'));
    insert into public.orden_chequeo_final
        select * from jsonb_populate_recordset(
            null::public.orden_chequeo_final, coalesce(p_datos -> 'orden_chequeo_final', '[]'));
    insert into public.movimientos overriding system value
        select * from jsonb_populate_recordset(
            null::public.movimientos, coalesce(p_datos -> 'movimientos', '[]'));

    -- El proximo id de cada tabla con identity queda por encima del maximo copiado.
    foreach v_tabla in array array[
        'usuarios', 'categorias', 'productos', 'procesos', 'servicios_generales', 'ordenes', 'movimientos'
    ] loop
        execute format('select max(id) from public.%I', v_tabla) into v_max;
        perform setval(pg_get_serial_sequence('public.' || v_tabla, 'id'), coalesce(v_max, 1), v_max is not null);
    end loop;

    return public.resumen_datos();
end
$$;

-- ---------------------------------------------------------------------------------------------
-- Privilegios: solo service_role (S3). setval necesita UPDATE sobre las secuencias de identity.
-- ---------------------------------------------------------------------------------------------

revoke all on function public.resumen_datos() from anon, authenticated, public;
revoke all on function public.importar_datos(jsonb) from anon, authenticated, public;
grant execute on function public.resumen_datos() to service_role;
grant execute on function public.importar_datos(jsonb) to service_role;

grant update on sequence
    public.usuarios_id_seq, public.categorias_id_seq, public.productos_id_seq, public.procesos_id_seq,
    public.servicios_generales_id_seq, public.ordenes_id_seq, public.movimientos_id_seq
    to service_role;

notify pgrst, 'reload schema';

commit;

-- Cierre de la migracion REAL (lo ejecuta el usuario al terminar y verificar):
--   drop function public.importar_datos(jsonb);
--   revoke update on sequence
--       public.usuarios_id_seq, public.categorias_id_seq, public.productos_id_seq, public.procesos_id_seq,
--       public.servicios_generales_id_seq, public.ordenes_id_seq, public.movimientos_id_seq
--       from service_role;
