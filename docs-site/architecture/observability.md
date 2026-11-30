# Observability

See what the platform records about a request and how to trace a failure.<br>
For operators investigating latency, refusals or missing results.

![Request signals from gateway, worker and tools flow through collectors to trace and metrics stores viewed in Grafana.](../images/observability.svg)

A gateway decision explains whether a route accepted the request. Task status shows whether the controller or worker completed it. A tool operation can add a separate result. A trace stitches related steps together where the services emit compatible context. The lab has collected gateway metrics and a gateway trace. Complete correlation across the worker, every tool and the target environment still needs a receipt.

??? note "Evidence"
    `evidence/observability.md` contains the live lab scrape and trace results. `evidence/stack-proof.md` records chart-path gateway trace export.
