"""Escaner de secretos para los tests (C-08, D7). Informa (linea, tipo); NUNCA devuelve el valor."""
import re

_PATRONES = (
    ("clave-supabase", re.compile(r"sb_(?:secret|publishable)_[A-Za-z0-9_\-]{20,}")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("url-supabase", re.compile(r"https://[a-z0-9]{20}\.supabase\.co")),
    (
        "asignacion-secreta",
        re.compile(
            r"^\s*(?:export\s+)?(?:SECRET_KEY|SUPABASE_KEY|SUPABASE_TEST_KEY|ADMIN_DEFAULT_PASSWORD)"
            r"\s*=\s*(?!os\.environ|config\.)\S"
        ),
    ),
)


def escanear(texto):
    """[(numero_de_linea, tipo)] de las lineas que parecen contener un secreto real."""
    hallazgos = []
    for numero, linea in enumerate(texto.splitlines(), start=1):
        for tipo, patron in _PATRONES:
            if patron.search(linea):
                hallazgos.append((numero, tipo))
                break
    return hallazgos
