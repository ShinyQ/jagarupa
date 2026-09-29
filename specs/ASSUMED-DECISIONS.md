# Assumed decisions (pending user review)

Answers picked autonomously while the user was away. Each is also recorded in the feature spec's Clarifications section with the tag "(assumed, pending user review)".

| Feature | Question | Chosen answer | Alternatives | Rationale |
|---|---|---|---|---|
| 002-infra-deploy | Partition key for later-feature Cosmos containers `brands`, `assets`, `approvals` (immutable after creation) | Hierarchical `/tenantId`, `/id` (same as 001) | `/tenantId,/brandId,/id` (synthesis L11); single `/tenantId` (00-conventions table); leave creation to owning features | One tenant-first repository pattern shared with 001, avoids the 20 GB logical partition cap, no forced `brandId` on UMKM documents |
