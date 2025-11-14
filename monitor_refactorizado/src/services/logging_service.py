import pandas as pd
import os
from datetime import datetime
from src.models.server import ServerMetrics

class LoggingService:
    """
    Clase para manejar el guardado de los resultados de monitoreo en archivos de log CSV.
    """

    def __init__(self, log_folder: str):
        self.log_folder = log_folder
        os.makedirs(self.log_folder, exist_ok=True)

    def save_metrics(self, metrics: ServerMetrics):
        """
        Guarda las métricas de un servidor en un archivo de log CSV diario.

        Args:
            metrics (ServerMetrics): Objeto ServerMetrics con los datos a guardar.
        """
        fecha_actual = datetime.now().strftime("%Y-%m-%d")
        ruta_log = os.path.join(self.log_folder, f"log_{fecha_actual}.csv")
        
        # Convertir ServerMetrics a un diccionario para DataFrame
        data_to_log = {
            "Servidor": metrics.servidor,
            "IP": metrics.ip,
            "Fecha": metrics.fecha,
            "% Uso CPU": metrics.uso_cpu,
            "CPU_Idle (%)": metrics.cpu_idle,
            "% Uso Memoria RAM": metrics.uso_ram,
            "RAM_Total (MB)": metrics.ram_total_mb,
            "RAM_Usada (MB)": metrics.ram_usada_mb,
            "% Uso Disco": metrics.uso_disco,
            "Disco_Total (GB)": metrics.disco_total_gb,
            "Disco_Usado (GB)": metrics.disco_usado_gb,
            "Hilos": metrics.tasks,
            "Observaciones": metrics.observaciones,
            "Procesos": metrics.procesos
        }
        
        df_log = pd.DataFrame([data_to_log])
        df_log.to_csv(ruta_log, mode='a', header=not os.path.exists(ruta_log), index=False)
