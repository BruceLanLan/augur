# -*- coding: utf-8 -*-
"""Claim records for a run: one per persona key finding (v15.1, ROADMAP 56).

Before v15.1 no run bundle carried claim ids, so ``augur records citations
report`` and ``augur records comments add claim ...`` could not check the id
they were given. The workflow (a ``claims`` step) and the
``personas.analyze`` skill (a ``claims`` output) now store these records;
both places are where ``export`` and the records CLI already look.

Each record validates against :class:`augur.schemas.claim.Claim`:

* ``claim_id`` is ``cl_`` + sha256(``persona_id`` + newline + finding text)[:12],
  stable across runs that produce the same text (so a citation report stays
  attached to a finding the next run repeats). Text differs between ``zh``
  and ``en`` runs, so ids differ too.
* the personas do not record which evidence item a finding came from, so
  ``supports`` / ``contradicts`` stay empty and ``status`` is ``unknown``
  (the schema's rule for claims without linked evidence). Nothing is
  invented.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping


def claim_id_for(persona_id: str, text: str) -> str:
    from augur.schemas.claim import generate_claim_id

    return generate_claim_id(f"{persona_id}\n{text}")


def persona_claims(persona_results: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Claim dicts for every key finding in ``{persona_id: result_dict}``.

    Abstaining personas (fund not applicable) and empty findings are skipped.
    Duplicate ids (the same persona repeating a finding) are kept once.
    """
    from augur.schemas.claim import Claim

    claims: List[Dict[str, Any]] = []
    seen = set()
    for persona_id, result in (persona_results or {}).items():
        if not isinstance(result, Mapping) or result.get("abstained"):
            continue
        for index, finding in enumerate(result.get("key_findings") or []):
            text = str(finding or "").strip()
            if not text:
                continue
            cid = claim_id_for(str(persona_id), text)
            if cid in seen:
                continue
            seen.add(cid)
            claims.append(Claim(
                claim_id=cid, text=text, persona_id=str(persona_id),
                classification="inference", status="unknown",
                metadata={"kind": "key_finding", "index": index,
                          "signal": result.get("signal")},
            ).model_dump(mode="json"))
    return claims
