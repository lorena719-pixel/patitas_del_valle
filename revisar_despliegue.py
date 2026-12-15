import csv
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
revisiones = []


def revisar(nombre, correcto, detalle_si_falla=""):
    estado = "OK" if correcto else "FALTA"
    detalle = "" if correcto else detalle_si_falla
    revisiones.append((nombre, estado, detalle))


def leer(ruta):
    archivo = RAIZ / ruta
    if not archivo.exists():
        return ""
    return archivo.read_text(encoding="utf-8-sig", errors="replace")


# Archivos necesarios
for ruta in (
    "manage.py",
    "requirements.txt",
    "build.sh",
    ".python-version",
    ".gitattributes",
    ".gitignore",
    "pr_patitas/settings.py",
):
    revisar(f"Existe {ruta}", (RAIZ / ruta).is_file(), f"Falta crear {ruta}.")

# Dependencias de producción
requisitos = leer("requirements.txt").lower().replace("_", "-")
for paquete in ("django", "gunicorn", "whitenoise", "dj-database-url", "psycopg", "pillow"):
    revisar(
        f"requirements.txt contiene {paquete}",
        paquete in requisitos,
        f"Falta {paquete} en requirements.txt.",
    )

# Archivos de Render y formato de build.sh
version_python = leer(".python-version").strip()
revisar("Versión de Python 3.13", version_python == "3.13", "Escribe 3.13 en .python-version.")

datos_build = (RAIZ / "build.sh").read_bytes() if (RAIZ / "build.sh").exists() else b""
texto_build = datos_build.decode("utf-8", errors="replace")
revisar(
    "Shebang correcto en build.sh",
    texto_build.splitlines()[:1] == ["#!/usr/bin/env bash"],
    "La primera línea debe ser #!/usr/bin/env bash.",
)
revisar("build.sh usa saltos LF", b"\r" not in datos_build, "Cambia CRLF por LF en VS Code.")
for comando in ("collectstatic", "migrate", "createsuperuser"):
    revisar(f"build.sh ejecuta {comando}", comando in texto_build, f"Agrega {comando} a build.sh.")

atributos = leer(".gitattributes")
revisar("Git conserva LF en scripts", "*.sh text eol=lf" in atributos, "Agrega *.sh text eol=lf.")

# Configuración de Django para Render
ajustes = leer("pr_patitas/settings.py")
for texto, nombre in (
    ('os.environ.get("SECRET_KEY"', "SECRET_KEY viene del entorno"),
    ('os.environ.get("DEBUG"', "DEBUG viene del entorno"),
    ("dj_database_url.config", "La base de datos admite DATABASE_URL"),
    ("WhiteNoiseMiddleware", "WhiteNoise está instalado en middleware"),
    ("RENDER_EXTERNAL_HOSTNAME", "Se configura el dominio de Render"),
    ("CSRF_TRUSTED_ORIGINS", "Se configura el origen confiable para formularios"),
    ("CompressedManifestStaticFilesStorage", "WhiteNoise sirve estáticos comprimidos"),
    ("STATIC_ROOT", "Existe STATIC_ROOT para producción"),
):
    revisar(nombre, texto in ajustes, f"Revisa esta configuración: {nombre}.")

# Archivos locales que no deben subirse
ignorar = leer(".gitignore")
for regla in ("db.sqlite3", "media/", ".env", "staticfiles/", "patitas/"):
    revisar(f".gitignore excluye {regla}", regla in ignorar, f"Agrega {regla} a .gitignore.")

# Fotos y referencias en las plantillas
fotos_productos = list((RAIZ / "static/img/productos").glob("*")) if (RAIZ / "static/img/productos").exists() else []
fotos_servicios = list((RAIZ / "static/img/servicios").glob("*")) if (RAIZ / "static/img/servicios").exists() else []
revisar("Hay fotos estáticas de productos", len(fotos_productos) > 0, "Copia las fotos a static/img/productos.")
revisar("Hay fotos estáticas de servicios", len(fotos_servicios) > 0, "Copia las fotos a static/img/servicios.")

plantillas = list((RAIZ / "templates").rglob("*.html")) + list((RAIZ / "app_catalogo").rglob("*.html"))
referencias_sin_cloudinary = [
    str(archivo.relative_to(RAIZ))
    for archivo in plantillas
    if "imagen.name }}" in archivo.read_text(encoding="utf-8", errors="replace")
    and "imagen.url }}" not in archivo.read_text(encoding="utf-8", errors="replace")
]
revisar(
    "Las plantillas usan URLs de imagen",
    not referencias_sin_cloudinary,
    "Falta usar imagen.url en: " + ", ".join(referencias_sin_cloudinary),
)

# Revisión real de Django y migraciones
for comando, nombre in (
    ([sys.executable, "manage.py", "check"], "Django pasa manage.py check"),
    ([sys.executable, "manage.py", "makemigrations", "--check", "--dry-run"], "No faltan migraciones"),
):
    resultado = subprocess.run(comando, cwd=RAIZ, capture_output=True, text=True)
    revisar(nombre, resultado.returncode == 0, (resultado.stdout + resultado.stderr).strip())

# Guardar evidencia en CSV
salida = RAIZ / "revision_despliegue.csv"
with salida.open("w", newline="", encoding="utf-8-sig") as archivo:
    escritor = csv.writer(archivo)
    escritor.writerow(("Revisión", "Estado", "Acción necesaria"))
    escritor.writerows(revisiones)

for nombre, estado, detalle in revisiones:
    print(f"{estado:6} {nombre}")
    if detalle:
        print(f"       {detalle}")

faltantes = sum(estado == "FALTA" for _, estado, _ in revisiones)
print(f"\nResultado: {len(revisiones) - faltantes}/{len(revisiones)} revisiones OK.")
print(f"CSV guardado en: {salida}")

sys.exit(1 if faltantes else 0)
