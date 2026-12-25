from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request

from patrimonio_core.storage import Connector, Storage


def _get_storage(request: Request) -> Generator[Storage]:
    connector: Connector = request.app.state.connector
    with connector.transaction() as storage:
        yield storage


# scope="function": commit before the response is sent, so that a client never sees
# success for something that then fails to be saved.
StorageDep = Annotated[Storage, Depends(_get_storage, scope="function")]
