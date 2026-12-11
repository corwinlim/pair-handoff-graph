"""Local Relate demo using exclusively fictional evidence and staff."""
import argparse
from contextlib import closing
import json
from pathlib import Path

import relate

ROOT = Path(__file__).resolve().parent
DEMO_TIME = "2026-12-11T06:00:00Z"

CANDIDATES = """
MATCH (h:Handoff {id: $id})-[:BASED_ON]->(e:Event),
      (h)-[route:ROUTED_TO]->(org:Organization),
      (p:Coordinator)-[:MEMBER_OF]->(org),
      (p)-[:HOLDS]->(d:Delegation)-[:COVERS]->(h),
      (p)-[:ASSIGNED_SHIFT]->(s:Shift)-[:AT]->(org)
WHERE d.scope = h.kind AND d.valid_from <= $at AND $at < d.valid_until
  AND (d.revoked_at IS NULL OR $at < d.revoked_at)
  AND s.starts <= $at AND $at < s.ends
WITH h, e, org, p, d, s, route.rank AS r ORDER BY r, p.id, d.id, s.id LIMIT 1
"""
EVIDENCE = """
RETURN h.id AS handoff_id, h.version AS version, e.id AS event_id,
       e.evidence_ref AS source_ref, p.id AS assignee, org.id AS organization,
       r AS route_rank, d.id AS delegation_id, s.id AS shift_id
"""
RECEIPT = """
MATCH (h:Handoff {id: $id})-[:HAS_RECEIPT]->(r:Receipt)-[:SIGNED_BY]->(p:Coordinator)
RETURN h.id AS handoff_id, r.version AS version, p.id AS assignee,
       r.signed_at AS signed_at, r.id AS receipt_id,
       r.delegation_id AS delegation_id, r.shift_id AS shift_id
"""
ACKNOWLEDGE = CANDIDATES + """
WITH h, p, d, s
WHERE p.id = $person AND h.version = $version
  AND NOT EXISTS { MATCH (h)-[:HAS_RECEIPT]->(:Receipt) }
CREATE (h)-[:HAS_RECEIPT]->(r:Receipt {
    id: $receipt_id, version: $version, signed_at: $at,
    delegation_id: d.id, shift_id: s.id
})-[:SIGNED_BY]->(p)
RETURN h.id AS handoff_id, r.version AS version, p.id AS assignee,
       r.signed_at AS signed_at, r.id AS receipt_id,
       r.delegation_id AS delegation_id, r.shift_id AS shift_id
"""


def first(connection, query, params):
    rows = connection.execute(query, params).fetchall()
    return dict(rows[0]) if rows else None


def run(args):
    params = {"id": "handoff-001"}
    if args.action == "seed":
        # Create exclusive placeholder so rerunning seed cannot overwrite a store.
        args.db.parent.mkdir(parents=True, exist_ok=True)
        with args.db.open("xb"):
            pass
        try:
            with closing(relate.connect(str(args.db))) as connection:
                connection.execute((ROOT / "data" / "seed.cypher").read_text(encoding="utf-8"))
        except Exception:
            args.db.unlink(missing_ok=True)
            raise
        return {"status": "seeded", "store": str(args.db)}

    read_only = args.action in {"inspect", "receipt"}
    if not args.db.is_file():
        raise ValueError("Store does not exist. Run seed with a new path.")
    with closing(relate.connect(str(args.db), read_only=read_only)) as connection:
        receipt = first(connection, RECEIPT, params)
        if args.action == "receipt" or receipt:
            if args.action == "revoke":
                raise ValueError("Signed handoff is closed.")
            if args.action == "ack" and (
                receipt["assignee"], receipt["version"]
            ) != (args.person, args.version):
                raise ValueError("Handoff already signed by another assignee or version.")
            return {"status": "signed" if receipt else "unsigned", "receipt": receipt}

        params["at"] = DEMO_TIME
        if args.action == "revoke":
            changed = first(connection, """
                MATCH (d:Delegation {id: $delegation})-[:COVERS]->(h:Handoff {id: $id})
                WHERE d.revoked_at IS NULL
                SET d.revoked_at = $at, h.version = h.version + 1
                RETURN h.version AS version
            """, {**params, "delegation": args.delegation})
            if not changed:
                raise ValueError("Delegation is unknown or already revoked.")
        if args.action == "ack":
            receipt = first(connection, ACKNOWLEDGE, {
                **params, "person": args.person, "version": args.version,
                "receipt_id": f"{params['id']}/v{args.version}",
            })
            if not receipt:
                raise ValueError("No matching eligible assignee at the requested version.")
            return {"status": "signed", "receipt": receipt}

        candidate = first(connection, CANDIDATES + EVIDENCE, params)
        return {
            "status": "awaiting_acknowledgement" if candidate else "coordinator_review",
            "candidate": candidate,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("seed", "inspect", "receipt"):
        commands.add_parser(action)
    commands.add_parser("revoke").add_argument("delegation")
    ack = commands.add_parser("ack")
    ack.add_argument("person")
    ack.add_argument("version", type=int)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args), indent=2))
    except (ValueError, OSError, relate.Error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
