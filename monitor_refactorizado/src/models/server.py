from dataclasses import dataclass, field
from typing import Optional

@dataclass
class Server: 
    """Representa un único servidor con sus detalles de conexión."""
    ip: str
    nombre: str
    puerto: int
    usuario: str
    clave: str
    metodo_conexion: str = 'D'  # D para Directo, B para Bastion
    es_bastion: bool = False

@dataclass
class ServerMetrics:
    """Almacena las métricas de rendimiento recolectadas de un servidor."""
    servidor: str
    ip: str
    fecha: str
    observaciones: str = ""
    uso_cpu: Optional[float] = None
    cpu_idle: Optional[float] = None
    uso_ram: Optional[float] = None
    ram_total_mb: Optional[float] = None
    ram_usada_mb: Optional[float] = None
    uso_disco: Optional[float] = None
    disco_total_gb: Optional[float] = None
    disco_usado_gb: Optional[float] = None
    tasks: Optional[int] = None
    procesos: str = ""
