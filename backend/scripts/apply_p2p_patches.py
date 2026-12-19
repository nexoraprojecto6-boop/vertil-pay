"""Aplica as 4 alterações pequenas em ficheiros que o pacote não substitui.
Executar uma vez, a partir da raiz do repositório:  python backend/scripts/apply_p2p_patches.py
É idempotente (pode correr duas vezes sem duplicar)."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def write_if_changed(path: Path, new: str, label: str) -> None:
    old = path.read_text(encoding="utf-8")
    if new == old:
        print(f"[=] {label}: nada a alterar")
    else:
        path.write_text(new, encoding="utf-8")
        print(f"[OK] {label}: {path}")


def add_enum_members(text: str, cls: str, members: list[str]) -> str:
    m = re.search(rf"^class {cls}\b[^\n]*:\n", text, re.M)
    if not m:
        print(f"[!] classe {cls} não encontrada: adicione manualmente {members}")
        return text
    new = "".join(f'    {x} = "{x}"\n' for x in members if x not in text)
    return text[:m.end()] + new + text[m.end():] if new else text


def main() -> None:
    # 1) novos valores de enum
    p = APP / "core" / "constants.py"
    t = p.read_text(encoding="utf-8")
    t = add_enum_members(t, "LedgerAccountKind", ["PLATFORM_FEES"])
    t = add_enum_members(t, "LedgerTxType", ["P2P_ESCROW_HOLD", "P2P_ESCROW_RELEASE", "P2P_SETTLEMENT"])
    write_if_changed(p, t, "constants.py")

    # 2) registar os modelos novos
    p = APP / "models" / "__init__.py"
    t = p.read_text(encoding="utf-8")
    if "models import p2p" not in t and "from app.models.p2p" not in t:
        t = t.rstrip() + "\nfrom app.models import p2p  # noqa: F401\n"
    write_if_changed(p, t, "models/__init__.py")

    # 3) ligar o router (o ficheiro com mais include_router)
    cands = [(f.read_text(encoding="utf-8").count("include_router("), f) for f in (APP / "api").rglob("router.py")]
    cands = [c for c in cands if c[0] > 0]
    if not cands:
        print("[!] router principal não encontrado: adicione  router.include_router(p2p_router)  manualmente")
    else:
        f = max(cands, key=lambda c: c[0])[1]
        t = f.read_text(encoding="utf-8")
        if "p2p" not in t and re.search(r"^router\s*=", t, re.M):
            t = (t.rstrip() + "\n\nfrom app.api.v1.p2p.router import router as p2p_router  # noqa: E402\n\n"
                 "router.include_router(p2p_router)\n")
        write_if_changed(f, t, f"{f.relative_to(APP)}")

    # 4) seed da conta de taxas
    for f in APP.rglob("*.py"):
        t = f.read_text(encoding="utf-8")
        if "def seed_reference_data" in t:
            if "seed_p2p" not in t:
                i = t.index("def seed_reference_data")
                j = t.index("    db.commit()\n", i)
                t = t[:j] + "    from app.p2p.seed import seed_p2p\n    seed_p2p(db, settings)\n" + t[j:]
            write_if_changed(f, t, f"{f.relative_to(APP)} (seed)")
            break
    else:
        print("[!] seed_reference_data não encontrado: chame seed_p2p(db, settings) antes do db.commit() final")


main()
