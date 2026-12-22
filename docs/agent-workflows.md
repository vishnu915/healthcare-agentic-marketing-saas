# Agent workflow contract

The workflow uses a typed shared state and explicit LangGraph nodes. The director creates an objective-specific task plan. Research emits typed evidence and source records; social, SEO, and video consume its artifact ID and findings. All text outputs record provider/model, token counts where available, and source references. Policy validation blocks diagnosis, prescribing, clinical triage, invented testimonials, unsupported medical claims, or simulated evidence presented as real. Review binds to the artifact version. Approval uses an idempotency key before simulated execution. Revisions include reviewer feedback and rerun generation/policy checks.

When simulation mode is active, output is marked `synthetic_simulation`, cited as generated from the supplied synthetic clinic profile, and must not state that real competitor analysis or search-volume data was collected.
