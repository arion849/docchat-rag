"""Anonymous visitor sessions.

Each browser generates a random session ID and sends it as `X-Session-Id`.
It scopes every document read, query, and delete, so visitors to the public
demo never see each other's uploads — without anyone having to sign up.

The ID is a bearer secret (whoever holds it can read the documents), so only
its hash is ever stored.
"""

import hashlib
import re
from typing import Annotated

from fastapi import Depends, Header, HTTPException

_SESSION_ID = re.compile(r"[A-Za-z0-9_-]{32,64}")


def owner_from_session(
    x_session_id: Annotated[
        str | None,
        Header(description="Random ID identifying this browser (32-64 URL-safe chars)."),
    ] = None,
) -> str:
    """Validate the session header and return the owner key stored on chunks."""
    if x_session_id is None or not _SESSION_ID.fullmatch(x_session_id):
        raise HTTPException(
            status_code=400, detail="A valid X-Session-Id header is required."
        )
    return hashlib.sha256(x_session_id.encode()).hexdigest()


Owner = Annotated[str, Depends(owner_from_session)]
