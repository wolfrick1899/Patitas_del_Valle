from pathlib import Path
import subprocess
import sys
import csv
import re


BASE_DIR = Path(__file__).resolve().parent

resultados = []


def comprobar(condicion, detalle, alerta=False):
    if condicion:
        estado = "PASÓ"
    elif alerta:
        estado = "ALERTA"
    else:
        estado = "FALTA"

    resultados.append({
        "Estado": estado,
        "Comprobación": detalle
    })


def leer_archivo(ruta):
    archivo = BASE_DIR / ruta

    if archivo.exists():
        return archivo.read_text(encoding="utf-8", errors="replace")

    return ""


def ejecutar_comando(comando):
    try:
        resultado = subprocess.run(
            comando,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=120
        )

        return resultado.returncode == 0

    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


comprobar(
    (BASE_DIR / "manage.py").exists(),
    "Existe manage.py"
)

comprobar(
    (BASE_DIR / "pr_patitas" / "settings.py").exists(),
    "Existe pr_patitas/settings.py"
)

comprobar(
    (BASE_DIR / "requirements.txt").exists(),
    "Existe requirements.txt"
)

comprobar(
    (BASE_DIR / "build.sh").exists(),
    "Existe build.sh"
)

comprobar(
    (BASE_DIR / ".gitignore").exists(),
    "Existe .gitignore"
)


comprobar(
    sys.version_info >= (3, 13),
    "Python es versión 3.13 o superior"
)

requisitos = leer_archivo("requirements.txt").lower()

try:
    (BASE_DIR / "requirements.txt").read_text(encoding="utf-8")
    requisitos_utf8 = True
except (UnicodeDecodeError, OSError):
    requisitos_utf8 = False

comprobar(
    requisitos_utf8,
    "requirements.txt utiliza codificación UTF-8"
)

comprobar(
    "django" in requisitos,
    "Django está incluido en requirements.txt"
)

paquetes_despliegue = [
    "gunicorn",
    "whitenoise",
    "dj-database-url",
    "psycopg"
]

faltantes = [
    paquete for paquete in paquetes_despliegue
    if paquete not in requisitos
]

comprobar(
    len(faltantes) == 0,
    "Están declaradas las dependencias de despliegue"
    if not faltantes else
    "Faltan dependencias: " + ", ".join(faltantes)
)


build = leer_archivo("build.sh").lower()

comprobar(
    "pip install" in build,
    "build.sh instala las dependencias"
)

comprobar(
    "migrate" in build,
    "build.sh ejecuta las migraciones"
)

comprobar(
    "collectstatic" in build,
    "build.sh recopila los archivos estáticos"
)


settings = leer_archivo(
    "pr_patitas/settings.py"
)

comprobar(
    bool(re.search(
        r"DEBUG\s*=.*(environ|getenv|config)",
        settings,
        re.IGNORECASE
    )),
    "DEBUG se configura mediante variables de entorno"
)

comprobar(
    bool(re.search(
        r"SECRET_KEY\s*=.*(environ|getenv|config)",
        settings,
        re.IGNORECASE
    )),
    "SECRET_KEY se obtiene de una variable de entorno"
)

comprobar(
    "ALLOWED_HOSTS" in settings
    and bool(re.search(
        r"(environ|getenv|config)",
        settings,
        re.IGNORECASE
    )),
    "ALLOWED_HOSTS tiene configuración mediante entorno"
)

comprobar(
    "CSRF_TRUSTED_ORIGINS" in settings,
    "Existe configuración de CSRF_TRUSTED_ORIGINS"
)

comprobar(
    "DATABASE_URL" in settings
    and "dj_database_url" in settings,
    "La conexión permite utilizar DATABASE_URL"
)

comprobar(
    "STATIC_ROOT" in settings,
    "Está configurado STATIC_ROOT"
)

comprobar(
    "whitenoise" in settings.lower(),
    "WhiteNoise está configurado en Django"
)

comprobar(
    "America/Bogota" in settings,
    "La zona horaria corresponde a Colombia"
)


es_repositorio = ejecutar_comando([
    "git", "rev-parse", "--is-inside-work-tree"
])

comprobar(
    es_repositorio,
    "El proyecto está dentro de un repositorio Git"
)

if es_repositorio:
    archivos_git = subprocess.run(
        ["git", "ls-files"],
        cwd=BASE_DIR,
        capture_output=True,
        text=True
    )

    archivos = archivos_git.stdout.splitlines()

    archivos_sensibles = [
        archivo for archivo in archivos
        if Path(archivo).name.lower() == ".env"
        or Path(archivo).name.lower().startswith(".env.")
        and Path(archivo).name.lower() != ".env.example"
    ]

    comprobar(
        len(archivos_sensibles) == 0,
        "No hay archivos .env versionados"
        if not archivos_sensibles else
        "Hay archivos de entorno versionados",
        alerta=True
    )
else:
    comprobar(
        False,
        "No se pudo verificar si hay archivos sensibles versionados",
        alerta=True
    )


comprobar(
    ejecutar_comando([
        sys.executable,
        "manage.py",
        "check",
        "--deploy"
    ]),
    "Django supera la revisión de configuración para despliegue",
    alerta=True
)

comprobar(
    ejecutar_comando([
        sys.executable,
        "manage.py",
        "makemigrations",
        "--check",
        "--dry-run"
    ]),
    "No hay migraciones pendientes de crear",
    alerta=True
)


ruta_csv = BASE_DIR / "revision_despliegue.csv"

with open(
    ruta_csv,
    "w",
    newline="",
    encoding="utf-8-sig"
) as archivo:

    campos = ["Estado", "Comprobación"]

    escritor = csv.DictWriter(
        archivo,
        fieldnames=campos
    )

    escritor.writeheader()
    escritor.writerows(resultados)


print("\nREVISIÓN DEL DESPLIEGUE - PATITAS DEL VALLE\n")

for resultado in resultados:
    print(
        f"{resultado['Estado']:<8} "
        f"{resultado['Comprobación']}"
    )

total = len(resultados)

pasaron = sum(
    1 for resultado in resultados
    if resultado["Estado"] == "PASÓ"
)

faltan = sum(
    1 for resultado in resultados
    if resultado["Estado"] == "FALTA"
)

alertas = sum(
    1 for resultado in resultados
    if resultado["Estado"] == "ALERTA"
)

print("\nRESUMEN")
print(f"Total de comprobaciones: {total}")
print(f"Pasaron: {pasaron}")
print(f"Faltan: {faltan}")
print(f"Alertas: {alertas}")

print(f"\nInforme generado: {ruta_csv.name}")