import asyncio
from app.workers.celery_app import celery_app
from app.orchestration.graph import execute_workflow, handle_workflow_failure
from app.orchestration.exceptions import WorkflowCancelled

@celery_app.task(name="app.workers.execute_workflow", bind=True, max_retries=2, default_retry_delay=10)
def execute_workflow_task(self, workflow_id: str):
    try:
        asyncio.run(execute_workflow(workflow_id))
    except WorkflowCancelled:
        return "cancelled"
    except Exception as exc:
        handle_workflow_failure(workflow_id, str(exc))
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
        raise
