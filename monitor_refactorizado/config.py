import os
from dotenv import load_dotenv

# Carga las variables de entorno desde un archivo .env si existe
load_dotenv()

# --- Autenticación ---
# Obtiene la contraseña desde una variable de entorno.
# Es más seguro que tenerla directamente en el código.
PASSWORD = os.getenv("MONITOR_PASSWORD", "monitor123")

# --- Aplicación ---
REFRESH_INTERVAL_MS = 600000  # 10 minutos en milisegundos
MAX_WORKERS_THREADS = 15      # Número máximo de hilos para el monitoreo concurrente

# --- Rutas ---
LOG_FOLDER = "logs"
DEFAULT_CSV_PATH = "servidoresCSV.csv"
