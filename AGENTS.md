# Start with TheOracleMCP

Before doing any work, query TheOracleMCP. It holds the shared technical design record across repositories. Use it to discover the current rules, working agreements, decisions, rationale and known dead ends for the task. This file only explains how to find them.

Discover the service’s tools by the names below. Host prefixes may vary. Read their live descriptions for parameters and return shapes.

1. Call `agent_memory_search_1` with `{"kind":"rule","order":"authority"}`. Search again with `query` for the task, subsystem and relevant workflow. Results span projects. Check which entries apply.
2. Read the relevant entries with `agent_memory_get_1` using each `key_guid`. Search excerpts are incomplete. Follow linked rulings, corrections and dead ends. Use `agent_memory_thread_1` with an existing `thread_guid` to recover the surrounding work.
3. Before placing code, call `service_contracts_read_structure_1` once for the architecture, then `service_contracts_read_node_1` for specific contracts and dependencies. Compare the design record and deployed graph with the checkout.

When a question arises, query the service again. If the record and code leave a consequential decision unresolved, explain the discrepancy and ask for a ruling before editing the affected code. If the service is unavailable, report what you could not verify.

Keep the record current. Search before writing. Use `agent_memory_update_1` for an existing topic or `agent_memory_store_1` and `agent_memory_link_1` for a new one. Record durable design changes and their reasons. Keep proposals distinct from rulings and leave conversation history out.
