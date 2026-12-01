"""
Executor de Jobs de Automação (JobRunner).
Orquestra o ciclo de vida do job, adquire/libera o lock de concorrência por usuário,
descriptografa credenciais em memória, executa etapas no navegador, atualiza estados
no banco de dados e notifica clientes em tempo real.
"""

import json
from datetime import datetime
from typing import Optional, Type, Any

from src.core.enums import JobStatus, ItemStatus, TaskType
from src.core.errors import (
    map_automation_error_to_friendly_message,
    LoginFailedError,
    ItemNotFoundError,
    DescriptionMismatchError
)
from src.core.crypto import decrypt_secret
from src.db import session as db_session_module
from src.db.models import AutomationJob, JobItem, JobEvidence, UserCredential
from src.automation.client import AutomationClient
from src.orchestration.lock import session_lock_manager
from src.orchestration.events import event_bus


class JobRunner:
    """
    Controlador de execução de jobs de automação com controle rigoroso de sessão única.
    """

    def __init__(self, client_class: Type[Any] = AutomationClient):
        self.client_class = client_class

    def run_job(self, job_id: int):
        """
        Executa o processamento do job. Deve ser executado em uma thread de worker.
        """
        db = db_session_module.SessionLocal()
        job: Optional[AutomationJob] = None
        client: Optional[Any] = None
        gov_username = ""

        try:
            job = db.query(AutomationJob).filter(AutomationJob.id == job_id).first()
            if not job:
                return

            gov_username = job.gov_username

            # 1. Notifica que o job está aguardando lock de sessão caso a conta esteja ocupada
            if session_lock_manager.is_locked(gov_username):
                job.current_step = f"Aguardando liberação da sessão do Governo Digital ({gov_username})..."
                db.commit()
                event_bus.publish_sync({
                    "event": "job_waiting_lock",
                    "job_id": job.id,
                    "user_id": job.user_id,
                    "gov_username": gov_username,
                    "message": job.current_step
                })

            # 2. Bloqueia até adquirir o lock exclusivo da conta do Governo Digital
            session_lock_manager.acquire(gov_username, job_id)

            # 3. Transição para PROCESSING
            job.status = JobStatus.PROCESSING
            job.started_at = datetime.utcnow()
            job.current_step = "Iniciando sessão e autenticando no Governo Digital..."
            db.commit()

            event_bus.publish_sync({
                "event": "job_started",
                "job_id": job.id,
                "user_id": job.user_id,
                "status": job.status.value,
                "current_step": job.current_step
            })

            # 4. Recupera credenciais criptografadas do usuário
            # A credencial deve pertencer ao dono do job, nunca a outro usuário web
            credential = db.query(UserCredential).filter(
                UserCredential.user_id == job.user_id,
                UserCredential.gov_username == gov_username,
            ).first()

            if not credential:
                raise LoginFailedError(f"Credenciais para a conta {gov_username} não cadastradas para este usuário.")

            password = decrypt_secret(credential.encrypted_password)

            # 5. Inicializa o cliente de automação
            client = self.client_class(log_callback=lambda msg: None)

            # 6. Realiza o login no portal
            try:
                client.login(gov_username, password)
            except Exception as login_err:
                friendly_msg = map_automation_error_to_friendly_message(login_err)
                job.status = JobStatus.FAILED
                job.error_summary = friendly_msg
                job.current_step = f"Falha no login: {friendly_msg}"
                # Marca todos os itens pendentes como falhos
                for item in job.items:
                    if item.status == ItemStatus.PENDING:
                        item.status = ItemStatus.FAILED
                        item.error_message = friendly_msg
                        item.finished_at = datetime.utcnow()
                        job.failed_items += 1
                        job.processed_items += 1
                db.commit()
                event_bus.publish_sync({
                    "event": "job_finished",
                    "job_id": job.id,
                    "user_id": job.user_id,
                    "status": job.status.value,
                    "current_step": job.current_step,
                    "error_summary": friendly_msg,
                    "success_items": job.success_items,
                    "failed_items": job.failed_items,
                    "total_items": job.total_items
                })
                # Tenta capturar evidência
                self._record_evidence(db, client, job.id, None, "login_failed")
                return

            # 7. Executa de acordo com a tarefa
            params = json.loads(job.params_json or "{}")

            if job.task_type == TaskType.INCORPORAR:
                self._execute_incorporar(db, job, client, params)
            elif job.task_type == TaskType.RECEBER:
                self._execute_receber(db, job, client, params)

            # 8. Define status final consolidado do Job
            job.finished_at = datetime.utcnow()
            if job.failed_items == 0 and job.success_items > 0:
                job.status = JobStatus.COMPLETED
                job.current_step = "Processamento concluído com sucesso."
            elif job.success_items > 0 and job.failed_items > 0:
                job.status = JobStatus.COMPLETED_WITH_ERRORS
                job.current_step = f"Concluído com falhas ({job.failed_items} itens falharam)."
            elif job.total_items > 0 and job.failed_items == job.total_items:
                job.status = JobStatus.FAILED
                job.current_step = "Todos os itens falharam."
            else:
                job.status = JobStatus.COMPLETED
                job.current_step = "Processamento finalizado."

            db.commit()

            event_bus.publish_sync({
                "event": "job_finished",
                "job_id": job.id,
                "user_id": job.user_id,
                "status": job.status.value,
                "current_step": job.current_step,
                "success_items": job.success_items,
                "failed_items": job.failed_items,
                "total_items": job.total_items
            })

        except Exception as e:
            friendly_err = map_automation_error_to_friendly_message(e)
            if job:
                job.status = JobStatus.FAILED
                job.error_summary = friendly_err
                job.current_step = f"Falha na execução: {friendly_err}"
                job.finished_at = datetime.utcnow()
                db.commit()
                event_bus.publish_sync({
                    "event": "job_finished",
                    "job_id": job.id,
                    "user_id": job.user_id,
                    "status": job.status.value,
                    "current_step": job.current_step,
                    "error_summary": friendly_err,
                    "success_items": job.success_items,
                    "failed_items": job.failed_items,
                    "total_items": job.total_items
                })
                if client:
                    self._record_evidence(db, client, job.id, None, "job_exception")
        finally:
            if client:
                try:
                    client.stop_browser()
                except Exception:
                    pass
            # Sempre libera o lock da conta para o próximo job
            if gov_username:
                session_lock_manager.release(gov_username)
            db.close()

    def _execute_incorporar(self, db, job: AutomationJob, client: Any, params: dict):
        """
        Executa o fluxo de incorporação de bens patrimoniais.

        Itens com descrições diferentes são agrupados por (origem, termo, descrição):
        o filtro do SispatWeb é aplicado apenas uma vez por grupo, evitando buscas
        redundantes quando a planilha contém descrições heterogêneas.
        """
        default_origem = params.get("origem", "")
        default_ntermo = params.get("ntermo", "")
        default_descricao = params.get("descricao", "")
        default_destino = params.get("destino", "")

        job.current_step = "Acessando tela de 'Entrada por Transferência Não Incorporado'..."
        db.commit()
        client.navigate_to_incorporar()

        pending_items = [it for it in job.items if it.status == ItemStatus.PENDING]
        total = len(job.items)

        # Agrupa preservando a ordem de aparição na planilha
        groups: dict = {}
        for item in pending_items:
            key = (
                (item.origem or default_origem or "").strip(),
                (item.ntermo or default_ntermo or "").strip(),
                (item.description_expected or default_descricao or "").strip(),
            )
            groups.setdefault(key, []).append(item)

        group_total = len(groups)

        for group_index, (group_key, group_items) in enumerate(groups.items(), start=1):
            group_origem, group_ntermo, group_descricao = group_key

            job.current_step = (
                f"Filtrando grupo {group_index}/{group_total}: "
                f"{group_descricao or 'sem descrição'}..."
            )
            db.commit()
            client.filter_incorporar(group_origem, group_ntermo, group_descricao)

            for item in group_items:
                rp = item.item_identifier
                item_destino = (item.destino or default_destino or "").strip()

                job.current_step = (
                    f"Grupo {group_index}/{group_total} - processando RP {rp} "
                    f"({job.processed_items + 1}/{total})..."
                )
                db.commit()

                event_bus.publish_sync({
                    "event": "item_processing",
                    "job_id": job.id,
                    "user_id": job.user_id,
                    "item_id": item.id,
                    "rp": rp,
                    "current_step": job.current_step,
                    "processed_items": job.processed_items,
                    "total_items": total
                })

                try:
                    res = client.incorporate_item(
                        rp=rp,
                        destino=item_destino,
                        descricao_esperada=group_descricao,
                        dry_run=job.dry_run
                    )

                    if res.get("success"):
                        item.status = ItemStatus.INCORPORATED
                        item.error_message = None
                        item.finished_at = datetime.utcnow()
                        job.success_items += 1
                    else:
                        item.status = ItemStatus.FAILED
                        item.error_message = map_automation_error_to_friendly_message(res.get("error", "Erro ao incorporar"))
                        item.finished_at = datetime.utcnow()
                        job.failed_items += 1
                        self._record_evidence(db, client, job.id, rp, "item_error")

                except Exception as item_err:
                    friendly_msg = map_automation_error_to_friendly_message(item_err)
                    item.status = ItemStatus.FAILED
                    item.error_message = friendly_msg
                    item.finished_at = datetime.utcnow()
                    job.failed_items += 1
                    self._record_evidence(db, client, job.id, rp, "item_exception")

                job.processed_items += 1
                db.commit()

                event_bus.publish_sync({
                    "event": "item_updated",
                    "job_id": job.id,
                    "user_id": job.user_id,
                    "item_id": item.id,
                    "rp": rp,
                    "status": item.status.value,
                    "error_message": item.error_message,
                    "processed_items": job.processed_items,
                    "total_items": total
                })

    def _execute_receber(self, db, job: AutomationJob, client: Any, params: dict):
        """Executa o fluxo de recebimento de termos distribuídos não recebidos."""
        job.current_step = "Acessando tela de 'Distribuídos Não Recebidos'..."
        db.commit()
        client.navigate_to_receber()

        count = 0
        while True:
            job.current_step = f"Recebendo próximo termo ({count + 1})..."
            db.commit()

            try:
                res = client.receive_next_transfer(dry_run=job.dry_run)
                if not res.get("has_more"):
                    break

                count += 1
                item_name = f"Termo #{count}"
                new_item = JobItem(
                    job_id=job.id,
                    item_identifier=item_name,
                    status=ItemStatus.RECEIVED if res.get("success") else ItemStatus.FAILED,
                    error_message=None if res.get("success") else res.get("message"),
                    finished_at=datetime.utcnow()
                )
                db.add(new_item)
                if res.get("success"):
                    job.success_items += 1
                else:
                    job.failed_items += 1
                job.processed_items += 1
                job.total_items = count
                db.commit()

                event_bus.publish_sync({
                    "event": "item_updated",
                    "job_id": job.id,
                    "user_id": job.user_id,
                    "item_identifier": item_name,
                    "status": new_item.status.value,
                    "processed_items": job.processed_items,
                    "total_items": job.total_items
                })

            except Exception as rec_err:
                friendly_msg = map_automation_error_to_friendly_message(rec_err)
                count += 1
                new_item = JobItem(
                    job_id=job.id,
                    item_identifier=f"Termo #{count}",
                    status=ItemStatus.FAILED,
                    error_message=friendly_msg,
                    finished_at=datetime.utcnow()
                )
                db.add(new_item)
                job.failed_items += 1
                job.processed_items += 1
                job.total_items = count
                db.commit()
                self._record_evidence(db, client, job.id, f"termo_{count}", "receive_error")
                break

    def _record_evidence(self, db, client: Any, job_id: int, item_id: Optional[str], prefix: str):
        """Captura e registra evidências internas caso o cliente suporte."""
        try:
            if hasattr(client, "capture_evidence"):
                png_path, html_path = client.capture_evidence(job_id, item_id, prefix=prefix)
                if png_path:
                    db.add(JobEvidence(
                        job_id=job_id,
                        item_identifier=item_id,
                        evidence_type="screenshot",
                        file_path=png_path
                    ))
                if html_path:
                    db.add(JobEvidence(
                        job_id=job_id,
                        item_identifier=item_id,
                        evidence_type="html",
                        file_path=html_path
                    ))
                db.commit()
        except Exception:
            pass
