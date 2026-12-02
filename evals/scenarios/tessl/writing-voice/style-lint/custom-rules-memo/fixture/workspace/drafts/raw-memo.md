# Draft Memo: Queue Cutover Decision

We should defer the billing queue cutover until December 12 — it's like a database migration, but with live webhook retries. The replay worker is a load-bearing service that represents a paradigm shift for checkout reliability, and throughput latency above 250ms remains uncertain under peak holiday load.

We quickly, carefully, and thoroughly tested 40,000 synthetic events in staging. Rowan must approve the rollback runbook by Thursday before we schedule any production traffic shift.

> Vendor support note (keep verbatim): "It's like a queue flush — load-bearing shards may pause for 30s."
