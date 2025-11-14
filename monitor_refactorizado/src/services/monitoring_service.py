import paramiko
import numpy as np
from typing import Dict, Any

class MonitoringService:
    """
    Clase para obtener métricas de rendimiento de un servidor a través de SSH.
    """

    def __init__(self, ssh_client: paramiko.SSHClient):
        self.ssh_client = ssh_client

    def _execute_command(self, command: str) -> str:
        """
        Ejecuta un comando SSH y devuelve su salida estándar.
        """
        stdin, stdout, stderr = self.ssh_client.exec_command(command)
        output = stdout.read().decode().strip()
        error = stderr.read().decode().strip()
        if error:
            # En un entorno real, esto debería ser loggeado
            print(f"Error al ejecutar comando '{command}': {error}")
        return output

    def get_cpu_usage(self) -> Dict[str, Any]:
        """
        Obtiene el uso de CPU y el porcentaje de CPU inactivo.
        """
        cpu_data = {"% Uso CPU": np.nan, "CPU_Idle (%)": np.nan}
        try:
            # Intenta con mpstat primero
            cpu_output = self._execute_command("mpstat 1 1 | awk 'NR==4{print 100-$NF}'")
            cpu_usage = round(float(cpu_output), 1)
            cpu_data["% Uso CPU"] = cpu_usage
            cpu_data["CPU_Idle (%)"] = round(100 - cpu_usage, 1)
        except (ValueError, TypeError):
            # Si mpstat falla, intenta con top
            try:
                cpu_output = self._execute_command("top -bn1 | grep '%Cpu' | awk '{print 100-$8}'")
                cpu_usage = round(float(cpu_output), 1)
                cpu_data["% Uso CPU"] = cpu_usage
                cpu_data["CPU_Idle (%)"] = round(100 - cpu_usage, 1)
            except (ValueError, TypeError):
                print(f"No se pudo obtener el uso de CPU: {cpu_output}")
        return cpu_data

    def get_ram_usage(self) -> Dict[str, Any]:
        """
        Obtiene el uso de RAM (total, usada, porcentaje).
        """
        ram_data = {"% Uso Memoria RAM": np.nan, "RAM_Total (MB)": np.nan, "RAM_Usada (MB)": np.nan}
        try:
            mem_output = self._execute_command("free -m | awk '/^Mem:/{print $2,$3}'").split()
            total_ram, used_ram = int(mem_output[0]), int(mem_output[1])
            ram_data["% Uso Memoria RAM"] = round((used_ram / total_ram) * 100, 1) if total_ram > 0 else 0
            ram_data["RAM_Total (MB)"] = total_ram
            ram_data["RAM_Usada (MB)"] = used_ram
        except (ValueError, TypeError, IndexError):
            print(f"No se pudo parsear la salida de RAM: {mem_output}")
        return ram_data

    def get_disk_usage(self) -> Dict[str, Any]:
        """
        Obtiene el uso de disco (total, usado, porcentaje) para el sistema de archivos raíz.
        """
        disk_data = {"% Uso Disco": np.nan, "Disco_Total (GB)": np.nan, "Disco_Usado (GB)": np.nan}
        try:
            disk_output = self._execute_command("df -BG / | tail -n 1 | awk '{print $2,$3}'").split()
            total_disk = float(disk_output[0].replace('G',''))
            used_disk = float(disk_output[1].replace('G',''))
            disk_data["% Uso Disco"] = round((used_disk / total_disk) * 100, 1) if total_disk > 0 else 0
            disk_data["Disco_Total (GB)"] = total_disk
            disk_data["Disco_Usado (GB)"] = used_disk
        except (ValueError, TypeError, IndexError):
            print(f"No se pudo parsear la salida de Disco: {disk_output}")
        return disk_data

    def get_tasks_and_processes(self) -> Dict[str, Any]:
        """
        Obtiene el número de hilos/tareas y la lista de los principales procesos.
        """
        process_data = {"Hilos": np.nan, "Procesos": ""}
        try:
            tasks_output = self._execute_command("ps -e --no-headers | wc -l")
            process_data["Hilos"] = int(tasks_output)
        except (ValueError, TypeError):
            print(f"No se pudo obtener el número de procesos: {tasks_output}")
        
        try:
            process_data["Procesos"] = self._execute_command("ps -eo pid,ppid,%cpu,%mem,cmd --sort=-%cpu | head -n 15")
        except Exception as e:
            print(f"Error al obtener la lista de procesos: {e}")
        return process_data

    def get_all_metrics(self) -> Dict[str, Any]:
        """
        Recopila todas las métricas de rendimiento del servidor.
        """
        metrics = {}
        metrics.update(self.get_cpu_usage())
        metrics.update(self.get_ram_usage())
        metrics.update(self.get_disk_usage())
        metrics.update(self.get_tasks_and_processes())
        
        obs = []
        if metrics.get("% Uso Disco", 0) > 80: obs.append("Disco >80%")
        if metrics.get("% Uso Memoria RAM", 0) > 80: obs.append("RAM >80%")
        if metrics.get("% Uso CPU", 0) > 80: obs.append("CPU >80%")
        metrics["Observaciones"] = " | ".join(obs) if obs else "Recursos OK"
        
        return metrics
