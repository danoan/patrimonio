from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Header, Request

from patrimonio_core.models import Maker
from patrimonio_core.recording import RecordingStorage, recording
from patrimonio_core.services.agents import require_client
from patrimonio_core.storage import Connector, Storage

_WEB_CLIENT = Maker(made_by="web")

# The client id of the agent a request is made for. The MCP server sets it.
AgentHeader = Annotated[str | None, Header(alias="X-Agent")]


def _get_recording(request: Request, client_id: AgentHeader = None) -> Generator[RecordingStorage]:
    connector: Connector = request.app.state.connector
    maker = _WEB_CLIENT
    if client_id is not None:
        with connector.transaction() as storage:
            agent = require_client(client_id, storage)
        maker = Maker(made_by=agent.client_id, agent_name=agent.name)
    with recording(connector, maker) as storage:
        yield storage


def _get_storage(request: Request, client_id: AgentHeader = None) -> Generator[Storage]:
    if request.method == "GET":  # what it may store, such as the default tax brackets, is nobody's
        connector: Connector = request.app.state.connector
        with connector.transaction() as storage:
            yield storage
    else:
        yield from _get_recording(request, client_id)


# scope="function": commit before the response is sent, so that a client never sees
# success for something that then fails to be saved.
StorageDep = Annotated[Storage, Depends(_get_storage, scope="function")]
RecordingDep = Annotated[RecordingStorage, Depends(_get_recording, scope="function")]
