"""
Fila e Gerenciador de Execução em Segundo Plano para Jobs de Automação.
Executa jobs concorrentemente entre usuários distintos, enquanto preserva
a fila serial para jobs da mesma conta do Governo Digital via locks de sessão.
"""

import queue
import threading
from typing import Optional, Type, Any
from src.orchestration.job_runner import JobRunner
from src.automation.client import AutomationClient


class JobQueue:
    """
    Fila de execução em segundo plano com múltiplos workers threads.
    """

    def __init__(self, max_workers: int = 3, client_class: Type[Any] = AutomationClient):
        self.max_workers = max_workers
        self.client_class = client_class
        self._queue: queue.Queue = queue.Queue()
        self._threads = []
        self._shutdown_event = threading.Event()
        self._started = False
        self._runner = JobRunner(client_class=self.client_class)

    def set_client_class(self, client_class: Type[Any]):
        """Permite alterar a classe do cliente de automação (ex: injetar MockAutomationClient)."""
        self.client_class = client_class
        self._runner = JobRunner(client_class=self.client_class)

    def start(self):
        """Inicia os workers threads da fila."""
        if self._started:
            return

        self._shutdown_event.clear()
        self._threads = []
        for i in range(self.max_workers):
            t = threading.Thread(
                target=self._worker_loop,
                name=f"JobWorker-{i+1}",
                daemon=True
            )
            t.start()
            self._threads.append(t)
        self._started = True

    def stop(self, wait: bool = True):
        """Para os workers da fila e drena sentinelas."""
        if not self._started:
            return

        self._shutdown_event.set()
        for _ in self._threads:
            self._queue.put(None)
        if wait:
            for t in self._threads:
                t.join(timeout=2.0)

        # Drena quaisquer itens restantes na fila
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except Exception:
                break

        self._started = False
        self._threads.clear()

    def enqueue(self, job_id: int):
        """Adiciona um ID de job na fila para processamento."""
        if not self._started:
            self.start()
        self._queue.put(job_id)

    def _worker_loop(self):
        """Loop executado por cada thread worker."""
        while not self._shutdown_event.is_set():
            try:
                job_id = self._queue.get(timeout=0.5)
                if job_id is None:
                    break
                try:
                    self._runner.run_job(job_id)
                finally:
                    self._queue.task_done()
            except queue.Empty:
                continue
            except Exception:
                pass


# Instância global da fila de jobs
job_queue = JobQueue()
