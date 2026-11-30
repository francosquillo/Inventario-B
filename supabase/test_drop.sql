-- Inventario-B: borra el esquema de Inventario SOLO del proyecto Supabase DE PRUEBA (C-07a, S7).
--
-- Sirve para volver a aplicar schema.sql (que no es idempotente) cuando cambia durante el desarrollo:
-- pegar este script, luego schema.sql y luego test_reset.sql. NUNCA en produccion: destruye todos los
-- datos de las 13 tablas. Solo toca objetos de `public` creados por schema.sql / test_reset.sql.

begin;

do $$
declare
    r record;
begin
    for r in
        select p.oid::regprocedure as firma
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public'
          and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')
    loop
        execute 'drop function if exists ' || r.firma || ' cascade';
    end loop;
end
$$;

drop table if exists
    public.orden_chequeo_final, public.orden_servicio_chequeos, public.orden_servicio,
    public.orden_procesos, public.orden_items, public.movimientos, public.ordenes,
    public.productos, public.categorias, public.procesos, public.servicio_chequeos,
    public.servicios_generales, public.usuarios
cascade;

commit;
