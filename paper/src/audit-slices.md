---
title: "Audit Slices: How Much of a Coding-Agent Trace a Reviewer Must Read, and How Often There Is Nothing to Read"
description: "The evidence behind an agent's file change is 10–21% of the trace before it. Transitive provenance covers 74–82%, and up to 28% of changes have no evidence at all."
authors: ["Ajin Baby"]
pubDate: "2026-12-14"
version: "v1.0"
status: "preprint"
keywords: ["AI governance", "human oversight", "coding agents", "audit", "provenance", "agent trajectories", "program slicing", "AI assurance"]
pdf: "/research/audit-slices.pdf"
code:
  url: "https://github.com/ajinb/trajectory-lab"
  label: "trajectory-lab"
  note: "Slice builder, analysis scripts, and the result file behind every table."
---

## Abstract

Human oversight of AI coding agents usually means a person reads the agent's trace, or its diff, and decides whether to trust the change. We ask how much of the trace that person actually needs. For every file-mutating action in 147,110 real runs from two public corpora (1.26 million actions), we compute an *audit slice*: the observations whose content the action demonstrably reused. Observations are the file views, search results and command outputs the environment returned. We compare the slice with everything the agent had seen up to that point. Four findings bear on how oversight should be designed. **First, direct evidence is small.** The median action reuses content from 21% of the preceding trace in OpenHands and 10% in SWE-agent. **Second, transitive evidence is useless for narrowing review.** Following provenance back through the actions that produced each piece of evidence covers 74–82% of the preceding trace. Tools that show "everything this depends on" show nearly everything. **Third, some changes have nothing to show.** In SWE-agent, 28% of mutating actions, and 7.3% of edits that land in the final patch, reuse no content from any observation and rest only on the task statement and the model's own text. In OpenHands the figures are 6.8% and 0.7%. Within the same task, SWE-agent runs whose patch rests more on such unwitnessed edits resolve less often, by 6.3 percentage points per unit share (z = −9.3). **Fourth, evidence is old.** In OpenHands the oldest evidence behind a median patch edit is 42 steps back, so a reviewer who reads only the last few steps misses most of it. We argue that review tools should present the direct slice of each change, flag unwitnessed changes for scrutiny, and never truncate by recency.

**Keywords:** AI governance, human oversight, coding agents, audit, provenance, agent trajectories, program slicing, AI assurance.

---

## 1. Introduction

When an AI coding agent proposes a change, someone has to decide whether to accept it. In practice that someone reads the diff, and perhaps skims the agent's trace: the sequence of files it viewed, commands it ran and outputs it saw. Traces are long. A median OpenHands run in our data has 61 actions, and its trace runs to about 55,000 tokens. Reading all of it for every change does not scale. Reading none of it means trusting the diff alone. Oversight, whether a code reviewer, an auditor or a control mandated by an internal AI policy, needs something in between: the part of the trace that bears on the change.

Software engineering has a name for that part. A *program slice* is the subset of a program that can affect a value at a point of interest [4]. Database research distinguishes the *why-provenance* of a result, the inputs that justify it, from everything that was read along the way [5]. Recent agent work has started to build such records. A survey of evidence tracing in LLM agents finds no benchmark that covers the full chain from evidence to action [6]. LEDGER builds claim-to-evidence graphs for auditing agent conclusions [7]. Janus records evidence before effect in a signed, offline-verifiable log [8]. Provenance-sensitivity audits test whether an agent's action depends on evidence it was authorized to use [9]. Trajectory-graph tools model agent runs as dependency graphs for diagnosis [10], [11], [12].

None of this work measures the size of the evidence. How much of a real agent's trace does a change actually rest on? How often does it rest on nothing the environment showed it? How far back does the evidence sit? These are the quantities that decide whether slice-based review is practical. We measure them over two large public corpora of real coding-agent runs.

- **RQ1.** How large is the direct evidence slice behind a file-mutating action, relative to the trace that precedes it? How large is its transitive closure?
- **RQ2.** How often does a mutating action rest on no observed evidence at all, and which actions are these?
- **RQ3.** How old is the evidence? Is the evidence slice related to whether the run succeeds?

## 2. Data

Both corpora are public on Hugging Face under CC BY 4.0. **OpenHands** (`nebius/SWE-rebench-openhands-trajectories`) holds 67,074 runs of OpenHands v0.54 [2] with Qwen3-Coder-480B on 6,306 SWE-rebench instances [3], [13]. **SWE-agent** (`nebius/SWE-agent-trajectories`) holds 80,036 runs of SWE-agent [1] with fine-tuned Llama-family models on 3,591 instances [14]. Each run records every action, every observation, and whether the final patch resolved the issue. The parser and provenance graph are shared with a companion study of context coherence [15].

## 3. Method

### 3.1 Mutating actions

A *mutating action* is a successful editor edit, file creation or insertion, or a shell command that writes or deletes a path according to a conservative command parser. We record whether the path is in the run's final patch and whether it is a test path. Actions on files outside the final patch are often reproduction scripts and scratch tests.

### 3.2 Carrier tokens and the direct slice

We trace information flow lexically. A *carrier token* is an identifier of four or more characters whose first appearance in the run is inside an observation. It is not in the task statement and was not first written by the agent. When an action's arguments (an edit's anchor and replacement, a created file's content, a shell command) contain a carrier token, the action *references* the most recent observation that contained it. The **direct slice** of an action is the set of observations it references. The companion study validates this proxy against the exact provenance of OpenHands edit anchors and finds that the two agree on 84.8% of 242,345 edits [15].

### 3.3 Closure, prefix and age

Each observation is produced by an action, and that action has its own direct slice. The **closure** of an action follows these references transitively. The **prefix** is every observation before the action. We measure sizes in characters. The **age** of a piece of evidence is the number of steps between it and the action.

### 3.4 Unwitnessed actions

An action with an empty direct slice is **unwitnessed**. Its content draws only on the task statement, the system prompt and the agent's own earlier text, not on anything the environment returned. This is not automatically wrong. A reproduction script copied from the issue text is legitimately unwitnessed. But an edit to source code that lands in the patch and reuses nothing the agent saw is an edit made from the model's prior beliefs about the code. That is what a reviewer most needs to know.

### 3.5 Outcome association

To relate evidence to outcomes without confounding by task difficulty, we fit a within-instance linear probability model of *resolved* on the share of a run's patch mutations that are unwitnessed. It controls for log run length and log mutation count, and its standard errors are clustered by instance. Only instances with both resolved and unresolved runs inform the estimate.

## 4. Results

### 4.1 RQ1: The slice is small, the closure is not

**Table 1. Direct slice, closure and prefix of mutating actions.**

{{p4_t1}}

The direct slice is a small fraction of what the agent had seen. In OpenHands the median action reuses content from 5 observations, 19,524 characters (about 4,900 tokens), out of 96,000 characters of prefix. That is 21%. SWE-agent actions reuse a median of one observation, 10% of the prefix. Its windowed file viewer shows a hundred lines at a time, so a typical edit rests on the window just displayed.

The transitive closure is a different story. Following references back through the actions that produced each piece of evidence covers 74% of the prefix in OpenHands and 82% in SWE-agent. For 12.9% of SWE-agent actions it covers the entire prefix. Agent traces are densely interlinked. Each view was opened because of a search, each search because of an earlier view. "Show me everything this change depends on" therefore returns nearly the whole trace. A review tool that wants to reduce reading must stop at the direct slice.

### 4.2 RQ2: Changes with nothing behind them

**Table 2. Unwitnessed share and median direct slice by action type.** Groups with at least 5,000 actions.

{{p4_t2}}

The scaffolds differ sharply. **OpenHands patch edits to source files are almost always witnessed**: only 0.7% reuse nothing observed. Its `str_replace` editor requires the agent to quote the exact text it replaces, so an edit without a view behind it usually fails before it is recorded [15]. **SWE-agent patch edits to source are unwitnessed 7.3% of the time**, and its edits to test files that land in the patch 27.2% of the time. A line-numbered edit can be issued without quoting anything, so the agent can write code that does not echo a single identifier it observed.

Most unwitnessed actions are benign by construction. Of the SWE-agent reproduction scripts created outside the patch, 63.7% are unwitnessed because they are written from the issue text. Shell mutations, mostly cleanup and file moves, are unwitnessed 44–74% of the time because their arguments are paths the agent named itself. The actions that matter for oversight are the patch edits. Table 2 shows that they are rare in one scaffold and not rare in the other.

### 4.3 RQ3: Evidence is old

**Table 3. Age of the oldest evidence behind a witnessed mutating action.**

{{p4_t3}}

In OpenHands the oldest piece of evidence behind a median patch edit is 42 steps back, and for 60% of patch edits it is more than 20 steps back. Agents explore first and edit later, and the edit draws on what they read during exploration. A review interface that shows "the last ten steps before this change" would omit the oldest evidence for 77% of OpenHands patch edits. In SWE-agent the median is six steps, but the tail is long: 3.4% of patch edits rest on evidence more than 40 steps old.

### 4.4 Reviewer workload

**Table 4. Reading needed to review a run's patch through its direct slices, against the whole trace.** Slices of different mutations are summed without removing shared observations, so the slice figures are upper bounds.

{{p4_t4}}

To review every mutation that lands in the patch through its direct slice, a reviewer reads at most 31.5% of the trace in a median OpenHands run and 18.2% in a median SWE-agent run. In a tenth of OpenHands runs the undeduplicated sum exceeds the trace, because several patch edits rest on the same large observations. Deduplicating slices can only lower these figures.

### 4.5 Unwitnessed patches and outcomes

**Table 5. Within-instance association between the unwitnessed share of patch mutations and resolution.**

{{p4_t5}}

In SWE-agent, runs whose patch rests more on unwitnessed mutations resolve less often than other runs on the same task: −6.3 percentage points per unit share (SE 0.7, z = −9.3). The raw means point the same way: 12.8% unwitnessed in resolved runs against 19.6% in unresolved ones. In OpenHands, where unwitnessed patch edits are rare, there is no detectable association. The direction is what a reviewer would hope for. Unwitnessed changes are a cheap, computable flag, and in the scaffold where they are common they mark weaker runs.

## 5. Implications for Oversight

**Show the direct slice of each change, not the closure.** The direct slice is a fifth of the trace or less and is computable from the trace alone, with no model in the loop. The closure is most of the trace and adds little.

**Flag unwitnessed patch edits.** An edit that lands in the patch but reuses nothing the agent observed was written from the model's beliefs about the code. It should be marked for scrutiny, much as a code reviewer looks harder at a change with no test. The flag is free to compute and is associated with failure where it is common.

**Never truncate by recency.** Evidence is often tens of steps old. Oversight tools, and summaries handed to approvers, that keep only the recent tail of a trace will routinely omit the evidence for the change being approved.

**Prefer interfaces that force a witness.** Content-anchored editing makes unwitnessed source edits nearly impossible, because the agent must quote what it changes. The choice of agent-computer interface [1] is therefore an oversight control as well as a reliability one.

**Record evidence with the effect.** These slices were reconstructed after the fact, from lexical overlap. Systems that record the evidence for each action at the time it is taken [7], [8] would make the slice exact and tamper-evident.

## 6. Threats to Validity

**Lexical provenance.** Carrier tokens detect reuse of identifiers, not of ideas. An action can depend on an observation without repeating any identifier from it, so some unwitnessed actions have evidence we cannot see. The 84.8% agreement with exact anchor provenance bounds this error for one action type only.

**Slice is necessary, not sufficient.** A reviewer who reads the direct slice sees what the change reused, not whether the reuse was correct.

**Upper-bound workload.** Table 4 sums slices without deduplication.

**Association, not cause.** The within-instance estimate removes task difficulty but not run-level differences in model behavior that drive both unwitnessed edits and failure.

**Generality.** Two scaffolds, four models, Python repositories.

## 7. Conclusion

The evidence behind a coding agent's change is usually a small, identifiable part of its trace, often far back in it. In one widely used scaffold, a noticeable share of patch edits rest on no evidence at all. Oversight that reads the direct slice of each change, flags unwitnessed edits and ignores recency would cost a reviewer a fifth of the reading or less, and would point attention at the changes that most need it.

## Data Availability

Both corpora are public on Hugging Face under CC BY 4.0 [13], [14]. The parser, slice builder, analysis scripts and the JSON result file behind every table are in the companion repository [16]. Running `trajlab.run_all`, then `analysis/p4_slices.py` and `analysis/tables_p2345.py`, regenerates every number in this paper.

## Use of AI Tools

The author used Claude (Anthropic) to help write analysis code, draft and edit text, and check references against the arXiv API and Crossref. The author designed the study, verified every reported number against the result files, and takes full responsibility for the content.

## Conflicts of Interest

The author works in industry. This research was done independently, without employer funding, data or systems. The author maintains the open-source companion repository.

## References

*(Metadata of every reference verified against the arXiv API or Crossref, 2026-12-14.)*

[1] J. Yang, C. E. Jimenez, A. Wettig, K. Lieret, S. Yao, K. Narasimhan, O. Press. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. arXiv:2405.15793, 2024.

[2] X. Wang, B. Li, Y. Song, F. F. Xu, X. Tang, M. Zhuge, et al. OpenHands: An Open Platform for AI Software Developers as Generalist Agents. arXiv:2407.16741, 2024.

[3] I. Badertdinov, A. Golubev, M. Nekrashevich, A. Shevtsov, S. Karasik, A. Andriushchenko, et al. SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents. arXiv:2505.20411, 2025.

[4] M. Weiser. Program Slicing. IEEE Transactions on Software Engineering, SE-10(4):352–357, 1984. doi:10.1109/TSE.1984.5010248

[5] P. Buneman, S. Khanna, W.-C. Tan. Why and Where: A Characterization of Data Provenance. In Database Theory — ICDT 2001, LNCS, pp. 316–330, 2001. doi:10.1007/3-540-44503-X_20

[6] Y. Wang, J. Zhang, Z. Wu, T. Cai, Z. Liu, Z. Sun, et al. From Agent Traces to Trust: A Survey of Evidence Tracing and Execution Provenance in LLM Agents. arXiv:2606.04990, 2026.

[7] D. Kim, H. Miao, S. Liu. LEDGER: Claim-to-Evidence Trace Graphs for Auditing LLM Agents. arXiv:2608.18398, 2026.

[8] M. Arslan. Janus: Evidence-Before-Effect Sagas and Offline-Verifiable Provenance for Agentic LLMs. arXiv:2609.38266, 2026.

[9] J. Liao, Q. Huang, R. Qian, X. Mao, J. Cheng, K. Cui, et al. Auditing Provenance Sensitivity in LLM Agent Action Selection. arXiv:2607.20827, 2026.

[10] S. Liu, Y. Chen, R. Krishna, S. Sinha, J. Ganhotra, R. Jabbarvand. Process-Centric Analysis of Agentic Software Systems. arXiv:2512.02393, 2025.

[11] Y. Zhao. GRADE: Graph Representation of LLM Agent Dependency and Execution. arXiv:2606.22741, 2026.

[12] R. Shu, C. Y. Chong, X. Zhou, Y. Peng, Z. Wu, X. Han. What Resolve Rate Hides: Trajectory Structure Diagnostics for Coding Agents. arXiv:2607.06184, 2026.

[13] M. Trofimova, A. Shevtsov, I. Badertdinov, K. Pyaev, S. Karasik, A. Golubev. OpenHands Trajectories with Qwen3-Coder-480B-A35B-Instruct. Dataset `nebius/SWE-rebench-openhands-trajectories`, Hugging Face, 2025. https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories

[14] Nebius. SWE-agent trajectories. Dataset `nebius/SWE-agent-trajectories`, Hugging Face, 2024. https://huggingface.co/datasets/nebius/SWE-agent-trajectories

[15] A. Baby. Reconstructed, Not Stale: A Context-Provenance Study of 958,000 Edits in 147,000 Coding-Agent Trajectories. cloudandsre.com/research, 2026. https://cloudandsre.com/research/reconstructed-not-stale/

[16] A. Baby. trajectory-lab: parser, provenance graph and analyses for the trajectory studies. GitHub, 2026. https://github.com/ajinb/trajectory-lab
