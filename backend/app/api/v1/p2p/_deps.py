"""Ligação às dependências existentes do projeto (app/api/deps.py).
Se o arranque falhar aqui, a mensagem lista os nomes disponíveis: ajuste só as 2 linhas `_pick`."""
from fastapi import Depends, HTTPException

from app.api import deps as _deps


def _pick(*names):
    for n in names:
        if hasattr(_deps, n):
            return getattr(_deps, n)
    available = [x for x in dir(_deps) if not x.startswith("_")]
    raise ImportError(f"p2p/_deps.py: nenhum de {names} existe em app.api.deps. Disponíveis: {available}")


get_db = _pick("get_db", "get_session", "db_session")
get_current_user = _pick("get_current_user", "current_user", "get_current_active_user")

try:
    from app.core.exceptions import ForbiddenError as _Forbidden
except ImportError:  # pragma: no cover
    _Forbidden = None


def require_perm(perm):
    def dep(user=Depends(get_current_user)):
        if perm.value not in user.permission_codes:
            if _Forbidden is not None:
                raise _Forbidden("Sem permissão.")
            raise HTTPException(status_code=403, detail="Sem permissão.")
        return user
    return dep
