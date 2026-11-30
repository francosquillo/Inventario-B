-- Inventario-B: funcion de reinicio SOLO para el proyecto Supabase DE PRUEBA (C-07a, design D7/S7).
--
-- Se pega en el SQL Editor del proyecto de PRUEBA, despues de schema.sql. NUNCA en produccion: al no
-- existir alla, un test mal configurado contra produccion falla en su primer setUp sin borrar nada.
-- Vacia las 13 tablas (los identificadores siguen creciendo; los tests no dependen de ids absolutos) y vuelve a sembrar los catalogos iniciales.

create or replace function public._test_reiniciar() returns void
language plpgsql set search_path = ''
as $$
declare
    v_servicio_id bigint;
begin
    truncate table
        public.orden_chequeo_final, public.orden_servicio_chequeos, public.orden_servicio,
        public.orden_procesos, public.orden_items, public.movimientos, public.ordenes,
        public.productos, public.categorias, public.procesos, public.servicio_chequeos,
        public.servicios_generales, public.usuarios
    cascade;  -- sin `restart identity`: reiniciar secuencias exige ser su dueno (service_role no lo es)

    insert into public.categorias (clave, nombre) values
        ('motor', 'Motor'), ('aceite', 'Aceite'), ('filtro', 'Filtro');
    insert into public.procesos (clave, nombre) values
        ('cambio-motor', 'Cambio motor'), ('cambio-filtro', 'Cambio filtro'), ('limpieza', 'Limpieza');
    insert into public.servicios_generales (clave, nombre)
    values ('servicio-20-hs', 'Servicio 20 hs') returning id into v_servicio_id;
    insert into public.servicio_chequeos (servicio_id, posicion, nombre) values
        (v_servicio_id, 1, 'Chequeo de motor'),
        (v_servicio_id, 2, 'Chequeo de combustible'),
        (v_servicio_id, 3, 'Chequeo eléctrico');
end
$$;

revoke all on function public._test_reiniciar() from anon, authenticated, public;
grant execute on function public._test_reiniciar() to service_role;

notify pgrst, 'reload schema';
