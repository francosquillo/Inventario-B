# Spec Delta — api-http

## MODIFIED Requirements

### Requirement: Arranque inicializa la base antes de atender requests
Al iniciar con backend `sqlite`, la aplicación SHALL crear el esquema y sembrar el `admin` (según `inicializacion-base-datos`) antes de atender el primer request. Con backend `supabase`, la aplicación SHALL verificar antes del primer request que la base responde y tiene el esquema esperado, sin crear tablas ni usuarios; si la verificación falla SHALL impedir el arranque con un mensaje sin secretos.

#### Scenario: Primer arranque sobre base nueva
- **GIVEN** una ruta de base que todavía no existe
- **WHEN** la aplicación arranca
- **THEN** la base queda creada con sus cinco tablas y el usuario `admin`
- **AND** el login con las credenciales del `admin` funciona desde el primer request

#### Scenario: Arranque repetido
- **GIVEN** una base ya inicializada con el `admin` y productos cargados
- **WHEN** la aplicación arranca de nuevo
- **THEN** arranca sin error y los datos existentes no cambian

#### Scenario: Arranque con backend Supabase
- **GIVEN** `INVENTARIO_BACKEND=supabase` y una base Supabase con el esquema aplicado
- **WHEN** la aplicación arranca
- **THEN** atiende requests sin crear tablas ni usuarios y sin generar contraseñas

#### Scenario: Supabase sin esquema
- **GIVEN** `INVENTARIO_BACKEND=supabase` y una base Supabase sin el esquema aplicado
- **WHEN** la aplicación arranca
- **THEN** no arranca y el error indica que falta aplicar el esquema, sin mostrar la clave
