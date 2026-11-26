"""
Rotas para criação, acompanhamento, detalhamento e reprocessamento de jobs de automação.
"""

import json
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from src.db.session import get_db
from src.db.models import AutomationJob, JobItem, JobEvidence, UserCredential
from src.core.enums import JobStatus, ItemStatus, TaskType
from src.core.rp_parser import parse_rp_input
from src.core.spreadsheet_parser import parse_spreadsheet
from src.orchestration.queue import job_queue
from src.orchestration.lock import session_lock_manager
from src.api.schemas import (
    JobCreate,
    JobBatchCreate,
    JobResponse,
    JobDetailResponse,
    JobItemResponse,
    JobEvidenceResponse,
    JobReprocessRequest,
    SpreadsheetParseResponse
)

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(data: JobCreate, db: Session = Depends(get_db)):
    """
    Cria e enfileira uma nova tarefa de automação (incorporar ou receber).
    """
    gov_user = data.gov_username.strip()

    # Verifica se as credenciais do Governo Digital existem
    credential = db.query(UserCredential).filter(
        UserCredential.gov_username == gov_user
    ).first()

    if not credential:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Credencial para o usuário '{gov_user}' não cadastrada. Cadastre em /api/credentials primeiro."
        )

    # Prepara parâmetros e itens
    parsed_rps: List[str] = []
    if data.task_type == TaskType.INCORPORAR:
        if not data.origem or not data.ntermo or not data.descricao or not data.destino:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Para incorporação, 'origem', 'ntermo', 'descricao' e 'destino' são obrigatórios."
            )

        parsed_rps = parse_rp_input(data.rps_input or "")
        if not parsed_rps:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nenhum número de RP válido informado. Forneça números individuais, sequência inicio:fim ou lista."
            )

    params_payload = {
        "origem": data.origem,
        "ntermo": data.ntermo,
        "descricao": data.descricao,
        "destino": data.destino,
    }

    # Verifica se a conta já possui sessão ativa para informar na etapa inicial
    is_busy = session_lock_manager.is_locked(gov_user)
    initial_step = (
        f"Na fila (aguardando liberação da sessão de {gov_user})"
        if is_busy
        else "Na fila (aguardando início pelo worker)"
    )

    job = AutomationJob(
        user_id=credential.user_id,
        gov_username=gov_user,
        task_type=data.task_type,
        status=JobStatus.QUEUED,
        dry_run=data.dry_run,
        total_items=len(parsed_rps),
        processed_items=0,
        success_items=0,
        failed_items=0,
        current_step=initial_step,
        params_json=json.dumps(params_payload)
    )
    db.add(job)
    db.flush()

    # Cria os registros individuais para cada RP
    for rp in parsed_rps:
        item = JobItem(
            job_id=job.id,
            item_identifier=rp,
            status=ItemStatus.PENDING
        )
        db.add(item)

    db.commit()
    db.refresh(job)

    # Envia o job para a fila em background
    job_queue.enqueue(job.id)

    return job


def _enqueue_batch_job(
    db: Session,
    gov_user: str,
    credential: UserCredential,
    items: list,
    params_payload: dict,
    defaults: dict,
    dry_run: bool
) -> AutomationJob:
    """Cria um job com itens individualizados e o enfileira para execução."""
    is_busy = session_lock_manager.is_locked(gov_user)
    initial_step = (
        f"Na fila (aguardando liberação da sessão de {gov_user})"
        if is_busy
        else "Na fila (aguardando início pelo worker)"
    )

    job = AutomationJob(
        user_id=credential.user_id,
        gov_username=gov_user,
        task_type=TaskType.INCORPORAR,
        status=JobStatus.QUEUED,
        dry_run=dry_run,
        total_items=len(items),
        processed_items=0,
        success_items=0,
        failed_items=0,
        current_step=initial_step,
        params_json=json.dumps(params_payload)
    )
    db.add(job)
    db.flush()

    for item in items:
        db.add(JobItem(
            job_id=job.id,
            item_identifier=item["rp"],
            status=ItemStatus.PENDING,
            description_expected=item.get("description") or defaults.get("descricao"),
            origem=item.get("origem") or defaults.get("origem"),
            ntermo=item.get("ntermo") or defaults.get("ntermo"),
            destino=item.get("destino") or defaults.get("destino"),
        ))

    db.commit()
    db.refresh(job)
    job_queue.enqueue(job.id)
    return job


@router.post("/parse-spreadsheet", response_model=SpreadsheetParseResponse)
async def parse_spreadsheet_preview(
    file: UploadFile = File(..., description="Arquivo .xlsx ou .csv com colunas RP e Descrição"),
    sheet_name: Optional[str] = Form(None, description="Nome da aba do Excel (opcional)")
):
    """
    Lê uma planilha e retorna um preview dos itens, sem criar nenhum job.
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de arquivo inválido."
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo vazio."
        )

    result = parse_spreadsheet(file_bytes, file.filename, sheet_name=sheet_name)

    if not result.items:
        detail = "Nenhum item válido encontrado na planilha."
        if result.invalid_rows:
            detail += " " + " | ".join(result.invalid_rows[:3])
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)

    return SpreadsheetParseResponse(
        items=[item.to_dict() for item in result.items],
        invalid_rows=result.invalid_rows,
        detected_columns=result.detected_columns,
        total_items=result.total_items,
        group_count=result.group_count
    )


@router.post("/batch", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_batch_job(data: JobBatchCreate, db: Session = Depends(get_db)):
    """
    Cria um job com múltiplos itens, cada qual com sua própria descrição e
    parâmetros opcionais por linha (origem, termo e destino).
    """
    gov_user = data.gov_username.strip()

    credential = db.query(UserCredential).filter(
        UserCredential.gov_username == gov_user
    ).first()
    if not credential:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Credencial para o usuário '{gov_user}' não cadastrada. Cadastre em /api/credentials primeiro."
        )

    if not data.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A lista de itens está vazia."
        )

    # Validação dos valores herdados
    defaults = {
        "origem": data.origem,
        "ntermo": data.ntermo,
        "destino": data.destino,
        "descricao": None,
    }
    if not data.origem or not data.ntermo or not data.destino:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Informe os valores padrão de 'origem', 'ntermo' e 'destino' no formulário."
        )

    normalized_items = []
    for item in data.items:
        rp = str(item.rp).strip()
        if not rp:
            continue
        normalized_items.append({
            "rp": rp,
            "description": (item.description or "").strip(),
            "origem": (item.origem or "").strip() or None,
            "ntermo": (item.ntermo or "").strip() or None,
            "destino": (item.destino or "").strip() or None,
        })

    if not normalized_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum RP válido informado."
        )

    job = _enqueue_batch_job(
        db=db,
        gov_user=gov_user,
        credential=credential,
        items=normalized_items,
        params_payload={"origem": data.origem, "ntermo": data.ntermo, "destino": data.destino},
        defaults=defaults,
        dry_run=data.dry_run
    )
    return job


@router.get("", response_model=List[JobResponse])
def list_jobs(
    status_filter: Optional[JobStatus] = Query(None, alias="status"),
    task_type: Optional[TaskType] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """
    Lista o histórico de tarefas com paginação e filtros opcionais.
    """
    query = db.query(AutomationJob)
    if status_filter:
        query = query.filter(AutomationJob.status == status_filter)
    if task_type:
        query = query.filter(AutomationJob.task_type == task_type)

    return query.order_by(AutomationJob.id.desc()).offset(offset).limit(limit).all()


@router.get("/{job_id}", response_model=JobDetailResponse)
def get_job_detail(job_id: int, db: Session = Depends(get_db)):
    """
    Retorna os detalhes completos do job, incluindo itens processados e status.
    """
    job = db.query(AutomationJob).filter(AutomationJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} não encontrado."
        )
    return job


@router.get("/{job_id}/items", response_model=List[JobItemResponse])
def get_job_items(
    job_id: int,
    status_filter: Optional[ItemStatus] = Query(None, alias="status"),
    db: Session = Depends(get_db)
):
    """
    Retorna os itens de um job com suporte a filtro de status (ex: ?status=failed).
    """
    job = db.query(AutomationJob).filter(AutomationJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} não encontrado."
        )

    query = db.query(JobItem).filter(JobItem.job_id == job_id)
    if status_filter:
        query = query.filter(JobItem.status == status_filter)

    return query.order_by(JobItem.id.asc()).all()


@router.post("/{job_id}/reprocess", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def reprocess_failed_items(
    job_id: int,
    reprocess_req: JobReprocessRequest = None,
    db: Session = Depends(get_db)
):
    """
    Cria um novo job contendo exclusivamente os itens que falharam no job anterior.
    """
    original_job = db.query(AutomationJob).filter(AutomationJob.id == job_id).first()
    if not original_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} não encontrado."
        )

    failed_items = db.query(JobItem).filter(
        JobItem.job_id == job_id,
        JobItem.status == ItemStatus.FAILED
    ).all()

    if not failed_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este job não possui itens com falha para reprocessamento."
        )

    dry_run = reprocess_req.dry_run if reprocess_req else original_job.dry_run

    new_job = AutomationJob(
        user_id=original_job.user_id,
        gov_username=original_job.gov_username,
        task_type=original_job.task_type,
        status=JobStatus.QUEUED,
        dry_run=dry_run,
        total_items=len(failed_items),
        processed_items=0,
        success_items=0,
        failed_items=0,
        current_step=f"Na fila (reprocessamento de {len(failed_items)} itens falhos do Job #{job_id})",
        params_json=original_job.params_json
    )
    db.add(new_job)
    db.flush()

    for item in failed_items:
        new_item = JobItem(
            job_id=new_job.id,
            item_identifier=item.item_identifier,
            status=ItemStatus.PENDING,
            description_expected=item.description_expected,
            origem=item.origem,
            ntermo=item.ntermo,
            destino=item.destino,
        )
        db.add(new_item)

    db.commit()
    db.refresh(new_job)

    # Enfileira o job de reprocessamento
    job_queue.enqueue(new_job.id)

    return new_job


@router.get("/{job_id}/evidences", response_model=List[JobEvidenceResponse])
def get_job_evidences(job_id: int, db: Session = Depends(get_db)):
    """
    Retorna as evidências internas salvas pelo backend para diagnóstico de suporte.
    """
    return db.query(JobEvidence).filter(JobEvidence.job_id == job_id).all()
