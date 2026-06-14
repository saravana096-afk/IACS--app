import httpx
from app.config import settings


class FlowableError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Flowable {status_code}: {detail}")


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=settings.flowable_url,
        auth=(settings.flowable_user, settings.flowable_password),
        timeout=30.0,
    )


def _raise(resp: httpx.Response) -> None:
    if not resp.is_success:
        raise FlowableError(resp.status_code, resp.text[:300])


async def start_process(process_key: str, variables: dict) -> str:
    payload = {
        "processDefinitionKey": process_key,
        "variables": [{"name": k, "value": v} for k, v in variables.items()],
    }
    async with _client() as c:
        r = await c.post("/runtime/process-instances", json=payload)
        _raise(r)
        return r.json()["id"]


async def get_tasks(
    candidate_group: str | None = None,
    assignee: str | None = None,
) -> list[dict]:
    params: dict = {}
    if candidate_group:
        params["candidateGroup"] = candidate_group
    if assignee:
        params["assignee"] = assignee
    async with _client() as c:
        r = await c.get("/runtime/tasks", params=params)
        _raise(r)
        return r.json().get("data", [])


async def claim_task(task_id: str, user_id: str) -> None:
    async with _client() as c:
        r = await c.post(f"/runtime/tasks/{task_id}", json={"action": "claim", "assignee": user_id})
        _raise(r)


async def unclaim_task(task_id: str) -> None:
    async with _client() as c:
        r = await c.post(f"/runtime/tasks/{task_id}", json={"action": "unclaim"})
        _raise(r)


async def complete_task(task_id: str, variables: dict | None = None) -> None:
    payload: dict = {"action": "complete"}
    if variables:
        payload["variables"] = [{"name": k, "value": v} for k, v in variables.items()]
    async with _client() as c:
        r = await c.post(f"/runtime/tasks/{task_id}", json=payload)
        _raise(r)


async def change_state(process_id: str, activate_activity_id: str) -> None:
    payload = {"activateActivityIds": [activate_activity_id]}
    async with _client() as c:
        r = await c.post(f"/runtime/process-instances/{process_id}/change-state", json=payload)
        _raise(r)


async def get_process_variables(process_id: str) -> dict:
    async with _client() as c:
        r = await c.get(f"/runtime/process-instances/{process_id}/variables")
        _raise(r)
        return {item["name"]: item["value"] for item in r.json().get("data", [])}


async def get_task(task_id: str) -> dict:
    async with _client() as c:
        r = await c.get(f"/runtime/tasks/{task_id}")
        _raise(r)
        return r.json()


async def set_process_variables(process_id: str, variables: dict) -> None:
    for name, value in variables.items():
        async with _client() as c:
            r = await c.put(
                f"/runtime/process-instances/{process_id}/variables/{name}",
                json={"name": name, "value": value, "type": _type_str(value)},
            )
            _raise(r)


def _type_str(value) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    return "string"


async def deploy_bpmn(bpmn_path: str) -> None:
    with open(bpmn_path, "rb") as f:
        content = f.read()
    async with _client() as c:
        r = await c.post(
            "/repository/deployments",
            files={"file": ("entity_request.bpmn20.xml", content, "application/xml")},
        )
        _raise(r)
