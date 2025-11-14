import pandas as pd
from typing import List, TextIO
from src.models.server import Server

def cargar_servidores_desde_csv(source: TextIO) -> List[Server]:
    """
    Lee un archivo CSV y lo convierte en una lista de objetos Server.

    Args:
        source (TextIO): El stream del archivo CSV para leer.

    Returns:
        List[Server]: Una lista de objetos Server.
    """
    servidores = []
    try:
        df = pd.read_csv(source)
        # Asegurar que las columnas opcionales existan
        if 'Conexion' not in df.columns:
            df['Conexion'] = 'D'
        if 'Observacion' not in df.columns:
            df['Observacion'] = ''
        df.fillna('', inplace=True)

        for _, row in df.iterrows():
            # Determinar la IP a usar
            ip = row.get('IP') or row.get('IP v2') or row.get('IP v3')
            if not ip:
                continue # O manejar el error como se prefiera

            servidores.append(
                Server(
                    ip=ip,
                    nombre=row.get('Nombre', 'N/A'),
                    puerto=int(row['Puerto']),
                    usuario=row['Usuario'],
                    clave=row['Pass'],
                    metodo_conexion=row.get('Conexion', 'D').upper(),
                    es_bastion='bastion' in row.get('Observacion', '').lower()
                )
            )
    except Exception as e:
        # En una app real, sería bueno loggear este error
        print(f"Error al leer o procesar el archivo CSV: {e}")
        return []
        
    return servidores
