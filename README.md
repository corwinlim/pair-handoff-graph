# PAIR Handoff Graph

Find the on-duty coordinator who can take a care handoff, see the evidence for that choice, and verify who acknowledged it after the app restarts.

## Use case

A dialysis center needs someone to confirm the next visit arrangement. The candidate needs a current delegation for that handoff, an active shift at a routed organization, and membership in that organization. If the primary delegation is revoked, the query checks the backup route. If neither route has an eligible coordinator, it returns the work for manual review.

All case data are fictional. This is a local demo with no patient data, clinical decision-making, identity verification, or external actions. The acknowledgement is a simulated receipt, not a cryptographic signature. The demo uses a fixed time for reproducibility.

## How it uses Relate

- **Mode** — a single persisted `.rl` file. Reviewers can inspect the supplied file, reseed it from Cypher, and reopen it in a separate process to verify the receipt.
- **Graph** — handoff → source event, handoff → ranked organization, coordinator → membership and shift, coordinator → scoped delegation → handoff, receipt → acknowledging coordinator.
- **Execution** — Python calls the embedded Relate engine through `relate-db`. Cypher evaluates eligibility before showing a candidate and again in the statement that records an acknowledgement. The result includes organization, route rank, shift, delegation, and source reference.
- **Dependencies** — Python 3.11+ and `relate-db==1.1.0`. No hosted service, model, API key, or account. ChatGPT/Codex assisted with implementation, tests and documentation.

## Setup and run

From the repository root in a Python environment:

```text
python -m pip install -r requirements.txt
python handoff.py --db data/handoff.rl inspect
python -m unittest -v
```

The first inspection returns `coordinator-a`, `version: 1`, and the evidence for that choice. Use a new file path for the mutable demo. `seed` refuses paths that already exist.

```text
python handoff.py --db demo.rl seed
python handoff.py --db demo.rl revoke delegation-a
python handoff.py --db demo.rl ack coordinator-b 2
python handoff.py --db demo.rl receipt
```

Revoking `delegation-a` yields `coordinator-b` at version 2. After acknowledgement, a separate process reads the same receipt `handoff-001/v2`. To see manual review, seed a second file and revoke both delegations before acknowledging.

## Where the data lives

`data/handoff.rl` is the starter store. `data/seed.cypher` builds it from scratch. Writes in the walkthrough go to `demo.rl`. Each CLI invocation opens and closes the store.

## Prior work

The fictional scenario draws on PAIR's renal coordination workflow. The source-event boundary follows the design of ACE Healthcare's `ace.escalation-event/0.1`. The status presentation draws on ACE Recovery Observer's distinction between evidence and completion. No prior source files, databases or logs are included. The Relate model, queries, demo CLI, synthetic data and tests were written for this entry.

- [ACE event contract](https://github.com/freshcanibowl/ACE/blob/main/packages/contracts-schema/src/index.js)
- [ACE Recovery Observer](https://github.com/freshcanibowl/ace-recovery-observer)
