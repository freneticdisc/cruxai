# crux

**C**lassify · **R**oute · **U**nify · e**X**ecute

> Local-first LLM router with request and subcomponent caching that picks the optimal model—or collates multiple models
> to return the best answer.

* 🧠 Local Triage: Uses a fast local LLM to assess prompt complexity and choose the ideal balance of model capability,
  reasoning depth, and speed.
* ⚡ Smart Caching: Serves repeat questions—and even overlapping sub-requests or previously solved reasoning
  components—straight from cache to cut latency and cost.
* 🔀 Multi-Model Fallback: Automatically fans out across multiple configured models whenever the best path is ambiguous.
* 🏆 Best-Answer Collation: Compares and ranks outputs to return the single strongest answer.
