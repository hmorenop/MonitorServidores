import paramiko
from typing import Tuple, Optional

class SSHService:
    """Clase para manejar conexiones SSH a servidores, incluyendo soporte para bastión."""

    def __init__(self):
        self._client: Optional[paramiko.SSHClient] = None

    def connect(
        self, 
        hostname: str, 
        port: int, 
        username: str, 
        password: str, 
        bastion_client: Optional[paramiko.SSHClient] = None
    ) -> Tuple[Optional[paramiko.SSHClient], Optional[str]]:
        """
        Establece una conexión SSH.

        Args:
            hostname (str): La IP o hostname del servidor.
            port (int): El puerto SSH.
            username (str): El nombre de usuario para la conexión SSH.
            password (str): La contraseña para la conexión SSH.
            bastion_client (Optional[paramiko.SSHClient]): Cliente SSH del bastión si se usa uno.

        Returns:
            Tuple[Optional[paramiko.SSHClient], Optional[str]]: Un cliente SSH conectado y un mensaje de error (si lo hay).
        """
        try:
            self._client = paramiko.SSHClient()
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            sock = None
            if bastion_client:
                transport = bastion_client.get_transport()
                if not transport or not transport.is_active():
                    raise paramiko.SSHException("La conexión del bastión no está activa.")
                dest_addr = (hostname, port)
                local_addr = ('127.0.0.1', 0)
                sock = transport.open_channel("direct-tcpip", dest_addr, local_addr)
            
            self._client.connect(hostname, port=port, username=username, password=password, sock=sock, timeout=20)
            return self._client, None
        except Exception as e:
            return None, str(e)

    def close(self):
        """
        Cierra la conexión SSH si está abierta.
        """
        if self._client:
            self._client.close()
            self._client = None
