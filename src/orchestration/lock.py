"""
Gerenciador de Locks de Concorrência por Credencial do Governo Digital.
Garante a regra crítica de domínio: O Governo Digital permite apenas 1 sessão ativa
por conta. Dois jobs para a mesma conta do GovDigital não podem rodar simultaneamente;
contas diferentes rodam em paralelo.
"""

import threading
from typing import Dict, Optional


class UserSessionLockManager:
    """
    Gerenciador thread-safe de locks por usuário/credencial do Governo Digital.
    Utiliza semáforos binários permitindo controle entre threads concorrentes.
    """

    def __init__(self):
        self._global_lock = threading.Lock()
        self._user_semaphores: Dict[str, threading.Semaphore] = {}
        self._active_jobs: Dict[str, int] = {}  # gov_username -> job_id

    def _normalize_username(self, username: str) -> str:
        return username.strip().lower()

    def get_user_semaphore(self, gov_username: str) -> threading.Semaphore:
        """Retorna (ou cria) o semáforo dedicado para o usuário."""
        norm_user = self._normalize_username(gov_username)
        with self._global_lock:
            if norm_user not in self._user_semaphores:
                self._user_semaphores[norm_user] = threading.Semaphore(1)
            return self._user_semaphores[norm_user]

    def try_acquire(self, gov_username: str, job_id: int) -> bool:
        """
        Tenta adquirir a sessão imediatamente sem bloquear.
        Retorna True se adquiriu o lock com sucesso, False se a conta já estiver em uso.
        """
        sem = self.get_user_semaphore(gov_username)
        acquired = sem.acquire(blocking=False)
        if acquired:
            norm_user = self._normalize_username(gov_username)
            with self._global_lock:
                self._active_jobs[norm_user] = job_id
        return acquired

    def acquire(self, gov_username: str, job_id: int, timeout: Optional[float] = None) -> bool:
        """
        Aguarda a liberação e adquire a sessão do usuário com timeout opcional.
        """
        sem = self.get_user_semaphore(gov_username)
        if timeout is None:
            acquired = sem.acquire(blocking=True)
        else:
            acquired = sem.acquire(blocking=True, timeout=timeout)

        if acquired:
            norm_user = self._normalize_username(gov_username)
            with self._global_lock:
                self._active_jobs[norm_user] = job_id
        return acquired

    def release(self, gov_username: str):
        """Libera a sessão do usuário permitindo que o próximo job da fila inicie."""
        norm_user = self._normalize_username(gov_username)
        with self._global_lock:
            was_active = norm_user in self._active_jobs
            if was_active:
                del self._active_jobs[norm_user]
            sem = self._user_semaphores.get(norm_user)

        if sem and was_active:
            try:
                sem.release()
            except ValueError:
                pass

    def is_locked(self, gov_username: str) -> bool:
        """Informa se a conta do GovDigital está atualmente ocupada por uma sessão."""
        norm_user = self._normalize_username(gov_username)
        with self._global_lock:
            return norm_user in self._active_jobs

    def get_active_job_for_user(self, gov_username: str) -> Optional[int]:
        """Retorna o ID do job atualmente executando para este usuário."""
        norm_user = self._normalize_username(gov_username)
        with self._global_lock:
            return self._active_jobs.get(norm_user)

    def reset_all(self):
        """Limpa todos os locks e sessões ativas (usado em testes)."""
        with self._global_lock:
            self._active_jobs.clear()
            self._user_semaphores.clear()


# Instância global compartilhada do lock manager
session_lock_manager = UserSessionLockManager()
