"""
Testes unitários para o controle de concorrência e sessão única por usuário do Governo Digital.
"""

from src.orchestration.lock import UserSessionLockManager


def test_single_user_lock_prevents_concurrent_sessions():
    manager = UserSessionLockManager()
    user_a = "maria.silva"

    # Job 1 da Maria adquire lock
    acquired_1 = manager.try_acquire(user_a, job_id=101)
    assert acquired_1 is True
    assert manager.is_locked(user_a) is True
    assert manager.get_active_job_for_user(user_a) == 101

    # Job 2 da mesma Maria tenta adquirir simultaneamente -> Deve ser bloqueado!
    acquired_2 = manager.try_acquire(user_a, job_id=102)
    assert acquired_2 is False

    # Libera o Job 1
    manager.release(user_a)
    assert manager.is_locked(user_a) is False

    # Agora o Job 2 consegue adquirir
    acquired_3 = manager.try_acquire(user_a, job_id=102)
    assert acquired_3 is True
    assert manager.get_active_job_for_user(user_a) == 102

    manager.release(user_a)


def test_different_users_can_run_concurrently():
    manager = UserSessionLockManager()
    user_maria = "maria.silva"
    user_joao = "joao.souza"

    # Maria adquire lock
    assert manager.try_acquire(user_maria, job_id=201) is True

    # João adquire lock concorrentemente sem ser bloqueado pela Maria
    assert manager.try_acquire(user_joao, job_id=202) is True

    assert manager.is_locked(user_maria) is True
    assert manager.is_locked(user_joao) is True

    manager.release(user_maria)
    manager.release(user_joao)
