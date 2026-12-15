---
title: "Never Used Again: Reuse Distance, Utilization and Eviction Policies for the Context of 147,000 Coding-Agent Runs"
description: "Coding agents reuse about 11% of the identifiers they read. LRU nears a clairvoyant policy at modest budgets; last-N masking does not, and admission rules depend on budget."
authors: ["Ajin Baby"]
pubDate: "2026-12-14"
version: "v1.1"
status: "preprint"
keywords: ["context engineering", "coding agents", "context management", "cache replacement", "reuse distance", "observation masking", "agent trajectories", "LLM agents"]
pdf: "/research/context-reuse-eviction.pdf"
code:
  url: "https://github.com/ajinb/trajectory-lab"
  label: "trajectory-lab"
  note: "Reference-stream extraction, the eviction simulator, and the result file behind every table."
---

## Abstract

An LLM agent's context window is a cache. Tool observations enter it, and the agent later reuses some of what they contain. Context-management methods decide what to keep: last-N observation masking, summarization, and dependency-based selection. They are usually judged by end-task accuracy on a few hundred runs. We take the systems view instead and treat a run as a *reference stream*. Every observation is an object of known size. Every later reuse of its content is a reference. We extract these streams from 147,110 real runs in two public corpora of coding-agent trajectories: 6.4 million observations and 11.5 million references. We then measure reuse distance and utilization, and replay the streams through classical replacement policies, from FIFO and LRU to a clairvoyant furthest-next-use policy. Five findings follow. **(1) Agents use little of what they read.** About 11% of the identifiers that observations introduce (names of four or more characters not already in the task text) are ever reused, and 75–83% of observation characters sit in lines from which nothing is reused. **(2) Reuse is mostly immediate in one scaffold and mostly distant in the other.** In SWE-agent half of all references are to the observation just returned. In OpenHands 81% reach further back, and a referenced observation stays in use over a median span of 8 steps. **(3) Plain LRU is close to clairvoyant at modest budgets.** With a 128,000-character budget, LRU loses 2.9% of distant references in OpenHands and essentially none in SWE-agent. Evicting at every step would break prefix caching, but compacting in batches to half the budget needs about one eviction per run and still loses only 9.0%. **(4) Last-N masking is a poor cache.** Keeping the last ten observations loses 53% and 32% of distant references, more than LRU does with only 32,000 characters. **(5) Admission rules are budget-dependent.** Refusing to retain large outputs, chosen on one half of the tasks, closes 77% of the gap between LRU and the clairvoyant policy at a 32,000-character budget on the other half. At 128,000 characters the same rule raises the loss from 2.9% to 18.7%. A lost reference is an opportunity for a re-read, not a failed task, so these figures bound the repair work a policy creates and do not predict accuracy.

**Keywords:** context engineering, coding agents, context management, cache replacement, reuse distance, observation masking, agent trajectories, LLM agents.

---

## 1. Introduction

A coding agent's context grows by one observation per step: a file view, a test log, a search result. Long runs exceed what is affordable or useful to resend, so every serious agent framework manages its context. The simplest method masks old observations and keeps only the last N. *The Complexity Trap* shows that this simple masking matches LLM summarization on SWE-bench Verified at lower cost [4]. A regime map for search agents shows that masking helps up to a point and then hurts [5]. ContextRender selects context from a graph of execution dependencies between tool results [6]. All of these choose which observations to keep. They are evaluated by running agents end to end, which is expensive and gives a single accuracy figure per configuration.

Systems research has a cheaper and more diagnostic method for exactly this problem. Treat the content as a cache, record the reference stream, and replay it through replacement policies offline [7], [8]. Reuse distance describes the workload. A clairvoyant policy that evicts the object whose next use is furthest in the future [7] gives a reference point for how much any online policy could improve. Recent serving work applies this lens to the KV-cache of agent prompts and finds that LRU is surprisingly robust [9]. It also finds that agents lose prefix-cache reuse when they rewrite earlier context [10], [11]. That work studies tokens in a serving engine, not the choice of which observations the agent sees.

This paper applies the lens to the agent's context itself. Our questions:

- **RQ1.** How much of what an agent reads does it ever use, by observation, by identifier and by line?
- **RQ2.** What does the reuse-distance distribution of agent observations look like, and does it depend on the scaffold?
- **RQ3.** Under a fixed context budget, how far are FIFO, LRU and last-N masking from a clairvoyant policy, and can a simple admission rule close the gap?

## 2. Data

Both corpora are public on Hugging Face under CC BY 4.0. **OpenHands** (`nebius/SWE-rebench-openhands-trajectories`) holds 67,074 runs of OpenHands v0.54 [2] with Qwen3-Coder-480B on 6,306 SWE-rebench instances [3], [12]. **SWE-agent** (`nebius/SWE-agent-trajectories`) holds 80,036 runs of SWE-agent [1] with fine-tuned Llama-family models on 3,591 instances [13]. The scaffolds differ in how they show files. SWE-agent displays a 100-line window of the open file after every navigation or edit. OpenHands returns whatever range the agent asks to view and echoes a snippet after each edit. The parser and provenance graph are shared with a companion study [14].

## 3. Method

### 3.1 Observations and references

An *observation* is the text a tool returned at one step, with its size in characters. We trace reuse lexically, using the provenance model of the companion study [14]. A *carrier token* is an identifier of at least four characters whose first appearance in the run is inside an observation, rather than in the task statement or the agent's own text. When an action's arguments or the agent's reasoning text use a carrier token, the action *references* the most recent observation that contained it. The companion study finds this proxy agrees with the exact provenance of OpenHands edit anchors on 84.8% of 242,345 edits [14].

Two references are treated differently. A reference at distance 1, to the observation the agent has just received, is always satisfied: every scaffold shows the latest tool result. A reference at distance 2 or more is a **far reference**. Far references are what a context manager can lose, and we count misses on them only.

### 3.2 Utilization

For each observation we record the carrier tokens it holds when it arrives and the subset that a later action reuses while it is still their most recent holder. **Identifier utilization** is the ratio of the two. **Line utilization** is the share of the observation's lines that contain at least one reused token. An observation that is never referenced is *never used again*.

### 3.3 Replacement policies

We replay each run's far-reference stream through a cache whose capacity is a budget in characters of observation text: 32,000, 128,000 or 512,000, roughly 8k, 32k and 128k tokens. System prompt, task statement and the agent's own messages are not counted against the budget. Each new observation is inserted after the references of its step are served. Policies:

- **FIFO** evicts the oldest observation. **LRU** evicts the least recently referenced.
- **Clairvoyant** evicts the observation whose next far reference is furthest in the future, breaking ties toward the larger. This is Belady's rule [7]. With objects of different sizes it is a strong heuristic, not a proven optimum, so we use it as a reference point rather than a bound.
- **Last-N masking** keeps the N most recent observations regardless of size, as in observation masking [4].
- **LRU with batched compaction** evicts nothing until the budget overflows, then evicts in LRU order down to a low-water mark of 75% or 50% of the budget. Plain LRU evicts just enough at every step once the cache is full. That is the standard baseline for miss ratios, but each eviction changes earlier context and so invalidates the provider's prefix cache from that point on. For both we count evictions and the share of observation characters that would have to be re-read uncached because they sit after the earliest evicted observation.
- **LRU with an admission rule** keeps a class of observation for the next step only (we call it *transient*) and never retains it after that. Classes: test outputs, outputs over 8,000 characters, either of those, all executions (tests and scripts), and shell inspection output.

To keep admission rules honest, we split instances into two halves by a hash of their identifier, choose the best rule for each corpus and budget on half A, and report its effect on half B.

## 4. Results

### 4.1 RQ1: Agents use little of what they read

**Table 1. The observation stream.**

{{p2_t1}}

Over a third of observations are never referenced again, but they are mostly small: 12–13% of characters. Table 2 shows the large observations are referenced, but sparsely.

**Table 2. Observation kinds with at least 1% of characters.**

{{p2_t2}}

Test output dominates the OpenHands stream: 46.5% of all observation characters. Only 4.5% of the identifiers it brings into context are ever reused. The agent reads a failure line and a traceback and ignores the rest. File views carry 28% of characters at 12% identifier utilization. The densest observations are edit echoes: the snippet the editor returns after a change, which the agent reuses for 33% of its identifiers, and which the companion study found to be the safest anchor source for further edits [14].

**Table 3. Utilization over all observations.**

{{p2_t2b}}

Overall, **75% of OpenHands observation characters and 83% of SWE-agent observation characters sit in lines from which nothing is ever reused.** That is the room any context manager has to work with. The difficulty is knowing which lines in advance.

### 4.2 RQ2: Reuse distance depends on the scaffold

**Table 4. References and reuse distance.** First-use distance is measured from an observation to its first reference. Use span runs from the observation to its last reference. Both are in steps and computed over referenced observations.

{{p2_t3}}

SWE-agent's stream is nearly memoryless. Half of all references are to the observation just returned, 92.7% of referenced observations are first used at the very next step, and the 99th-percentile span is 28 steps. Its interface re-displays the current window after every action, so recent context is always fresh. OpenHands is the opposite: 81% of references reach two or more steps back, and a referenced observation stays in use for a median of 8 steps and a 90th percentile of 42. This is the access pattern that makes context management hard. The window re-display suggests that the scaffold causes much of the difference, but each corpus pairs one scaffold with one model family, so we cannot separate the two.

### 4.3 RQ3: Replacement policies

**Table 5. Far-reference miss ratio by policy and budget.** Last-N masking is count-based, so its miss ratio does not depend on the character budget.

{{p2_t4}}

Four observations stand out.

**LRU is enough at a modest budget.** At 128,000 characters LRU misses 2.9% of distant OpenHands references and essentially none in SWE-agent. At 512,000 characters every policy is perfect. Clever replacement is only worth building when the budget is tight.

**When the budget is tight, the gap is real in one scaffold only.** At 32,000 characters OpenHands loses 41.9% of far references under LRU and 28.5% under the clairvoyant policy, a gap of 13.4 points. SWE-agent's LRU is within 0.2 points of clairvoyant, because its references are almost all recent.

**Last-N masking is a poor cache.** Keeping the last ten observations loses 52.6% of distant OpenHands references and 32.5% of SWE-agent ones. That is worse than LRU with a 32,000-character budget, and ten times worse than LRU in SWE-agent. Masking discards by count, so a single large test log can evict ten small, useful views. That masking nonetheless matches summarization in end-to-end accuracy [4] says something about agents rather than caches: a missed reference can often be repaired by re-reading the file. The cost of a miss is then an extra step, not a failure. A miss ratio is therefore an upper bound on the re-reads a policy triggers, within what lexical references can detect: an agent may also carry on without the lost text. It is not an estimate of lost accuracy.

**Admission matters only under pressure, and then it matters a lot.** Refusing to retain large outputs beyond the next step brings OpenHands at 32,000 characters from 41.9% to 31.5%, close to the clairvoyant 28.5%. The same rule at 128,000 characters raises the miss ratio from 2.9% to 18.7%, because the cache had room for those outputs and they were needed later.

**Table 6. Admission rule chosen on half A of instances, evaluated on half B.** A negative gap closed means the rule made things worse than plain LRU.

{{p2_t5}}

The split-half test confirms both halves of the story. At a tight OpenHands budget the rule chosen on half A closes 77% of the LRU-to-clairvoyant gap on half B. At every looser budget, and at every SWE-agent budget, the chosen rule is worse than plain LRU. **Admission should switch on under pressure, not be a fixed rule.** A context manager can apply it only when the budget is close to full.

### 4.4 Batched compaction keeps most of LRU's benefit

**Table 7. Per-step LRU against batched compaction.** *Re-read uncached* is the share of observation characters sent over the run that follow an eviction point and so miss the prefix cache.

{{p2_batched}}

Per-step LRU is not deployable as it stands. In OpenHands at 32,000 characters it changes earlier context 17 times per run, and a quarter of the observation characters it sends would miss the prefix cache. Compacting to half the budget cuts that to 4.7 evictions and 3.4%, and raises the miss ratio from 41.9% to 51.0%. At 128,000 characters the trade is better. Compaction to half needs 0.9 evictions per run instead of 4.9, cuts uncached re-reading from 10.1% to 1.2%, and loses 9.0% of far references instead of 2.9%. Most of LRU's advantage over last-N masking survives batching when the budget is moderate. At a tight budget, batching to half is only slightly better than keeping the last ten observations (51.0% against 52.6%).

### 4.5 Size and disuse

**Table 8. Observations never referenced, by size.**

{{p2_t6}}

Size alone predicts disuse, but in the opposite direction from intuition. Small observations under 500 characters are never referenced 63–76% of the time: they are confirmations, empty search results and short command outputs. Large ones are almost always referenced, but sparsely (Table 2). Dropping small observations saves little. Trimming large ones to their used lines would save most of the budget, if the used lines could be predicted.

## 5. Discussion

**Context managers should be judged as caches too.** End-to-end accuracy is the right final metric, but it is expensive and coarse. Replaying recorded reference streams gives a cheap and fine-grained second metric, and it separates the scaffold's access pattern from the manager's policy.

**Budget-aware hybrids beat fixed rules.** Use LRU when there is room, and add transient admission for test logs and large outputs only when the budget binds. Masking by count should give way to masking by size.

**Trim, do not drop.** Most wasted characters are in lines that are never used, inside observations that are used. Line-level trimming of test logs and long views, for example keeping failures, tracebacks and the lines around a search hit, targets the waste directly.

**Mind the prefix cache.** Every eviction rewrites earlier context, and a rewrite breaks prefix-cache reuse for everything after it [10], [11]. In the companion economics study, prefix caching cuts the cost of a run by 81–85% [15]. Evictions should therefore be batched at compaction points, not applied one at a time, and Table 7 prices that choice. A cache-aware context manager has two costs to trade: the references it loses and the cached prefix it invalidates.

## 6. Threats to Validity

**Lexical references.** Carrier tokens detect reuse of identifiers. An agent can rely on an observation without repeating its identifiers, so utilization is a lower bound and never-referenced counts an upper bound.

**Counterfactual replay.** The streams were produced by agents that saw their full context. An agent under a real budget would act differently, for instance by re-reading files. Miss ratios measure exposure, not outcome. The uncached shares in Table 7 count observation text only, because the replay does not track the agent's own messages.

**Clairvoyant is not optimal.** With variable sizes, furthest-next-use is a heuristic. A smarter offline policy could do better, so the gaps we report are conservative.

**Generality.** Two scaffolds, four models, Python repositories. Scaffold and model family are confounded: OpenHands runs use a Qwen model and SWE-agent runs use Llama fine-tunes. Differences between the corpora describe these two pairings and should not be read as scaffold effects.

## 7. Conclusion

Coding agents read far more than they use, and most of the excess sits inside observations they do use. Treated as caches, their contexts are easy at modest budgets, where LRU is nearly clairvoyant, and hard only under pressure in scaffolds with long reuse distances. There, size-aware admission recovers most of what is recoverable. Last-N masking, the most common simple policy, is the weakest cache we tested. The methods here need only recorded trajectories and can evaluate a context manager offline before it is deployed.

## Data Availability

Both corpora are public on Hugging Face under CC BY 4.0 [12], [13]. The reference-stream extraction, the eviction simulator and the JSON result files behind every table are in the companion repository [16]. Running `trajlab.run_all`, `trajlab.pass2` and `trajlab.pass3`, then `analysis/p2_reuse.py`, `analysis/p2b_eviction.py`, `analysis/rev1_diagnostics.py` and `analysis/tables_p2345.py`, regenerates every number in this paper.

## Use of AI Tools

The author used Claude (Anthropic) to help write analysis code, draft and edit text, and check references against the arXiv API and Crossref. The author designed the study, verified every reported number against the result files, and takes full responsibility for the content.

## Conflicts of Interest

The author works in industry. This research was done independently, without employer funding, data or systems. The author maintains the open-source companion repository.

## Version History

**v1.1 (December 2026).** Adds batched compaction (§4.4). Fixes the order in which the simulator serves references within a step, which had depended on a random hash seed and moves OpenHands LRU miss ratios by up to 0.2 points. Corrects the abstract's statement of the admission rule's effect at 128,000 characters.

## References

*(Metadata of every reference verified against the arXiv API or Crossref, 2026-12-14.)*

[1] J. Yang, C. E. Jimenez, A. Wettig, K. Lieret, S. Yao, K. Narasimhan, O. Press. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. arXiv:2405.15793, 2024.

[2] X. Wang, B. Li, Y. Song, F. F. Xu, X. Tang, M. Zhuge, et al. OpenHands: An Open Platform for AI Software Developers as Generalist Agents. arXiv:2407.16741, 2024.

[3] I. Badertdinov, A. Golubev, M. Nekrashevich, A. Shevtsov, S. Karasik, A. Andriushchenko, et al. SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents. arXiv:2505.20411, 2025.

[4] T. Lindenbauer, I. Slinko, L. Felder, E. Bogomolov, Y. Zharov. The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management. arXiv:2508.21433, 2025.

[5] H. Zhang, Q. Xu, Z. Li, L. Zhang, P. Jiang, Y. Zhang, J. McAuley. Masking Stale Observations Helps Search Agents -- Until It Doesn't: A Regime Map and Its Mechanism. arXiv:2606.00408, 2026.

[6] S. Kashmira, J. L. Dantanarayana, L. Tang, J. Mars. ContextRender: From Execution Dependencies to Agent Context. arXiv:2609.37743, 2026.

[7] L. A. Belady. A Study of Replacement Algorithms for a Virtual-Storage Computer. IBM Systems Journal, 5(2):78–101, 1966. doi:10.1147/sj.52.0078

[8] R. L. Mattson, J. Gecsei, D. R. Slutz, I. L. Traiger. Evaluation Techniques for Storage Hierarchies. IBM Systems Journal, 9(2):78–117, 1970. doi:10.1147/sj.92.0078

[9] Y. Liu, M. Yu, J. Yang. When Fancy Eviction Fails: Rethinking Cache Replacement For LLM Prefix Reuse. arXiv:2609.28870, 2026.

[10] A. Malvankar, P. Castro. Residency Is Not Enough: Where Agent Prompts Lose the Prefix Cache, and What the Serving Layer Can Recover. arXiv:2612.11419, 2026.

[11] P. Kumar, R. K. Pandey. TurnCost: Turns, Not Observations: Cache-Aware Loop Engineering for Coding Agents. arXiv:2610.15093, 2026.

[12] M. Trofimova, A. Shevtsov, I. Badertdinov, K. Pyaev, S. Karasik, A. Golubev. OpenHands Trajectories with Qwen3-Coder-480B-A35B-Instruct. Dataset `nebius/SWE-rebench-openhands-trajectories`, Hugging Face, 2025. https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories

[13] Nebius. SWE-agent trajectories. Dataset `nebius/SWE-agent-trajectories`, Hugging Face, 2024. https://huggingface.co/datasets/nebius/SWE-agent-trajectories

[14] A. Baby. Reconstructed, Not Stale: A Context-Provenance Study of 958,000 Edits in 147,000 Coding-Agent Trajectories. cloudandsre.com/research, 2026. https://cloudandsre.com/research/reconstructed-not-stale/

[15] A. Baby. The Price of Persistence: Cost per Resolved Issue, the Failure Tax, and Value-Optimal Step Caps in 147,000 Coding-Agent Runs. cloudandsre.com/research, 2026. https://cloudandsre.com/research/price-of-persistence/

[16] A. Baby. trajectory-lab: parser, provenance graph and analyses for the trajectory studies. GitHub, 2026. https://github.com/ajinb/trajectory-lab
