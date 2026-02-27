# Demo Video Script — Tensile Search (1:30–2:00)

## Before Recording

- Open https://esagent.aidhunik.com in a browser (Chrome, clean tab)
- Have device audio/screen recorder ready
- Keep this script on a second monitor or phone

---

## SCRIPT

### [0:00–0:15] — Hook + Problem Statement

**SHOW**: Browser on the Tensile Search dashboard, hero section visible

> "Hey, so — we're Team Tensile. We built an agent-based search system on Elasticsearch 8.17.
>
> The problem is simple: writing good ES queries is technical, search quality degrades over time without anyone noticing, and there's no way to audit why a search returned what it did."

---

### [0:15–0:35] — Show the Architecture

**SHOW**: Scroll down to the Agent Architecture section (4 agent cards)

> "We solved this with four agents. A Planner that classifies what the user wants. A Search Agent that writes the ES DSL. An Indexing Agent for new data. And a Reviewer that monitors quality and auto-generates guardrail policies when things go wrong."

---

### [0:35–1:05] — Live Demo

**SHOW**: Scroll back up, click the search box, type: `hospitals in Mumbai with ICU`

> "Let me show you. I'll search for hospitals in Mumbai with ICU."

**SHOW**: Click Search. Wait for pipeline animation (Planner → Search → Reviewer → Complete)

> "Watch the pipeline — the Planner classifies this as a hospital search, the Search Agent builds a bool query with term filters for city and ICU, and the Reviewer scores the results."

**SHOW**: Point to the result cards (hospital cards with city, beds, ICU badge)

> "These are real results from 1,100 indexed hospitals. Each card shows the hospital name, city, bed count, and ICU availability."

**SHOW**: Expand the Evidence Trace section

> "And here's the evidence trace — every single step the agents took, with their reasoning, logged to Elasticsearch. This is the full audit trail."

---

### [1:05–1:25] — Self-Improvement + Differentiators

**SHOW**: Click "Try" on a product query like `wireless headphones under 500`

> "It works the same way for products — 10,000 indexed, with price filters and fuzzy matching."

> "The key differentiator is self-improvement. The Reviewer Agent runs ES aggregations on performance metrics. If any agent drops below 80% success rate, it automatically generates a guardrail policy and indexes it back to ES."

---

### [1:25–1:45] — Close

**SHOW**: The dashboard overview, live stats in hero section

> "So in summary — natural language to ES DSL, full evidence logging, and a self-improving feedback loop. All running live on Elasticsearch 8.17 with real data."

> "Check it out at esagent.aidhunik.com. Thanks!"

---

## Key Talking Points (if judges ask questions)

- **"How do agents communicate?"** — They don't directly. The gateway orchestrates them sequentially: Planner → Search → Reviewer. Each agent reads the previous agent's output. Evidence traces connect them via a shared trace_id.

- **"Is this using LLMs?"** — No. The agents use rule-based NL processing and keyword matching to build ES queries. This is intentional — we wanted to show what's possible with Elasticsearch tooling alone, not just wrap an LLM.

- **"How does self-improvement work?"** — The Reviewer runs ES aggregations on the `agent-performance-metrics` index (success rates, latency averages, error counts per agent). If success rate drops below 80%, it writes a guardrail policy document to a separate index. In a production system, the Planner would read these policies before routing.

- **"What datasets?"** — 10,000 real products (title, category, price, specs) and 1,100 real Indian hospitals (name, city, departments, beds, ICU, geo coordinates). Loaded from CSV on startup.

- **"Is it deployed?"** — Yes, live at https://esagent.aidhunik.com. Docker Compose (ES + FastAPI gateway), Traefik reverse proxy, HTTPS.
