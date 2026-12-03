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
