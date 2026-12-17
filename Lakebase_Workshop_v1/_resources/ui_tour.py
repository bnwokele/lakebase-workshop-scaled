"""Section 2: discover the Lakebase interface. The task: create a branch by hand in the UI, then name it in the
notebook, which checks that it really exists in your project.

    from ui_tour import find_branch, list_branches
"""
from __future__ import annotations

import re

from setup import PROD_BRANCH, PROJECT_PATH, api

WORKSHOP_BRANCHES = {PROD_BRANCH, "agent-restock", "agent-returns"}   # created by the workshop, not by you


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def list_branches() -> list:
    """Every branch of your project, as returned by the API (id, parent, creation time)."""
    out, token = [], None
    while True:
        r = api("GET", f"/api/2.0/postgres/{PROJECT_PATH}/branches", params={"page_token": token} if token else None) or {}
        out += r.get("branches", [])
        token = r.get("next_page_token")
        if not token:
            return out


def find_branch(name: str) -> dict:
    """Look the name up among your branches. Returns {ok, message, branch?, others}."""
    branches = list_branches()
    ids = [b.get("branch_id") or b.get("name", "").split("/")[-1] for b in branches]
    others = [i for i in ids if i not in WORKSHOP_BRANCHES]
    wanted = name.strip()
    if not wanted:
        return {"ok": False, "message": "Type the name of the branch you created.", "others": others}
    if _slug(wanted) == PROD_BRANCH:
        return {"ok": False, "message": "production is the branch every project starts with: create a new one.", "others": others}
    match = next((b for b, i in zip(branches, ids) if i == wanted or i.lower() == wanted.lower() or i == _slug(wanted)), None)
    if match is None:
        return {"ok": False, "others": others,
                "message": f"No branch named {wanted} in your project yet. Check the name on the Branches page, "
                           "and that you created it in your project (the one opened by the button)."}
    status = match.get("status") or {}
    parent = (status.get("source_branch") or "").split("/")[-1] or "(root)"
    bid = match.get("branch_id") or match.get("name", "").split("/")[-1]
    return {"ok": True, "others": others,
            "message": f"Branch {bid} found: a copy of {parent}, with all its data, created in seconds.",
            "branch": {"id": bid, "parent": parent, "created": (match.get("create_time") or "")[:16].replace("T", " "),
                       "uid": match.get("uid", "")}}
