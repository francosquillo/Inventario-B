"""Entrypoint de Vercel (zero-config FastAPI): expone `app`. No lee `.env`; la configuracion sale
de las variables de entorno del panel de Vercel. El arranque local sigue siendo inventario.api.main."""
from inventario.api.produccion import crear_app_produccion

app = crear_app_produccion()
