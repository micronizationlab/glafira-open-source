# 04. Workflow & Task Management

**Status: draft.** Owns durable tasks, workflow execution, automation and execution supervision.

## Packages
04.01 Tasks — creation, decomposition, priorities/dependencies, assignment/progress.
04.02 Workflow execution — sequential/parallel execution, retries, durable state, recovery/compensation.
04.03 Automation — triggers, scenarios, scheduler and event rules.
04.04 Execution control — logs, result validation, stuck-task detection and cancellation.

## Candidate research
[Temporal](https://github.com/temporalio/temporal), [n8n](https://github.com/n8n-io/n8n), [Node-RED](https://github.com/node-red/node-red), [NATS](https://github.com/nats-io/nats-server), [RabbitMQ](https://github.com/rabbitmq/rabbitmq-server).

Compare durability, embedded/self-hosted operation, licensing, resource needs, retries, observability and complexity. Verify n8n's current license and terms carefully.


## Ownership boundary with WS01 and WS14

WS04 is the sole owner of durable task lifecycle: task/attempt records, dependency state, leases, retries, cancellation, timeout/unknown-outcome reconciliation and recovery. WS01 proposes and decomposes plans but does not own durable execution state. WS14 chooses eligible opt-in worker nodes and verifies results; worker assignments are represented as WS04 attempts and must not create a competing global task state machine.
