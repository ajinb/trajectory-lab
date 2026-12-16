---
title: "Reconstructed, Not Stale: A Context-Provenance Study of 958,000 Edits in 147,000 Coding-Agent Trajectories"
description: "Content-anchored edits shrug off stale views; anchors the agent pieces together from fragments fail 24× more often. Line-number edits turn staleness into failure."
authors: ["Ajin Baby"]
pubDate: "2026-12-14"
updatedDate: "2026-12-16"
version: "v1.2"
status: "preprint"
keywords: ["coding agents", "agent trajectories", "context engineering", "context provenance", "cache coherence", "agent-computer interface", "SWE-bench", "empirical software engineering"]
pdf: "/research/reconstructed-not-stale.pdf"
code:
  url: "https://github.com/ajinb/trajectory-lab"
  label: "trajectory-lab"
  note: "Parser, provenance graph, every analysis script, and the result files behind each table."
---

## Abstract

A coding agent's context is an append-only log of observations of a file system that the agent itself keeps changing. Nothing in the log is invalidated when the file changes, so the context behaves like a cache without coherence. We measure what that costs, using a *context-provenance graph* built for every run in two public corpora of real agent trajectories: 67,074 OpenHands runs (one model, content-anchored `str_replace` edits) and 80,036 SWE-agent runs (three models, line-numbered `edit a:b` edits), 147,110 runs and 957,979 edits in all. For each edit we find the observation its addressing came from and whether a later write made that observation stale, then compare first-attempt failure rates across provenance classes. Three findings change the usual advice. **First, staleness barely matters when edits are anchored by content**: anchors copied from a view that a later write had made stale fail 1.7% of the time, against 1.0% for fresh ones, because an anchor survives any edit that does not touch it. **Second, the hazard is reconstruction**: anchors that no single observation contains, which the agent assembled from several partial views and its own earlier edits, fail 24.3% of the time, and anchors containing lines the agent never observed fail 57.9%. Those two classes are 4.7% of edits but cause 86% of the first-attempt failures in excess of the fresh rate. **Third, line-number addressing converts staleness into failure**: SWE-agent edits whose line range came from a window predating a line-shifting write fail 25.9% of the time, and blind edits to lines never displayed fail 44.8%, against 16.0% for fresh ranges. On repository source files the gap is wider for shifted ranges (37.9% against 20.9%), and 70% of their excess failures show the direct sign of a range that is off by a few lines. Blind edits on source fail more often than fresh ones for each of the three SWE-agent models. The excess for shifted ranges rests on the 70B model, which made 90% of them. Writes made through the shell, which the editor never echoes, make content anchors stale with about five times the failure rate of editor writes (8.4% vs 1.7%). Within a task, the share of hazardous edits in a run is only weakly associated with whether the run resolves the issue. Its cost shows up as failed edits and retries more than as failed tasks. We release the parser, the graph builder and every analysis script.

**Keywords:** coding agents, agent trajectories, context engineering, context provenance, cache coherence, agent-computer interface, SWE-bench, empirical software engineering.

---

## 1. Introduction

An LLM coding agent works by alternating actions and observations. It views part of a file, runs a test, searches the repository, edits a function, and every tool result is appended to its context. That context is the agent's only model of the repository. It is also a strange kind of memory. Each observation is a snapshot of something mutable, and the thing that mutates it most often is the agent. After an edit, every earlier view of the edited file is out of date, but nothing marks it so. Systems people would call this a cache with no invalidation protocol: reads are cached forever, writes go around the cache, and the reader is left to remember which lines are still true.

Recent work has noticed the problem from the side of the runtime. CORVUS replaces append-only file reads with a synchronized registry so that only current contents are shown [7]. Concord tracks the source of each observation and updates, annotates or suppresses stale context before reuse, and evaluates this on a benchmark built from files that change after they are read [8]. Coherence-debt experiments supply or withhold the facts a task needs and show that availability, not distance, decides outcomes [9]. A controlled study of edit formats shows that line-numbered edits silently corrupt almost every file under a one-line shift, while content-anchored formats fail loudly [10]. What is missing is the field measurement: in real runs, at scale, how often agents act on context their own writes made stale, what kind of staleness it is, and what it turns into.

This paper supplies that measurement. We build a **context-provenance graph** for every run in two public corpora of real coding-agent trajectories. Its nodes are actions and observations. Its edges say which observation an action's content came from, and which later write invalidated an observation. For every edit we then ask where its addressing came from. For a content anchor that means the text it promises to find. For a line range it means the window that displayed those lines. We also ask whether that source was still current. The two corpora differ in the property that matters most here. OpenHands edits name the text they replace [2]. SWE-agent edits name line numbers in the currently open file [1]. Nearly a million edits, each with a recorded success or failure, let us read the consequences of staleness directly off the trajectories.

Our research questions:

- **RQ1 (prevalence).** How often does an edit rest on an observation that a later write had already made stale, or on content no single observation contains?
- **RQ2 (consequence).** What happens to such edits under content addressing and under position addressing?
- **RQ3 (mechanism).** Which writes cause the harmful staleness, and which observations keep the agent coherent?
- **RQ4 (outcome).** Within a task, are runs with more hazardous edits less likely to resolve the issue?

Our contributions:

1. **A context-provenance graph for agent trajectories** (§3), with addressing-provenance classes for content-anchored and line-numbered edits and a lexical reference model. We validate the reference model against exact anchor provenance: it agrees on 84.8% of 242,345 edits.
2. **A field measurement over 147,110 runs and 957,979 edits** (§5) that separates first attempts from retries and reports every rate with a 95% interval.
3. **Three findings that change design advice** (§5–§6). Under content addressing, staleness is nearly harmless and reconstruction is the hazard. Under position addressing, a shifted range, an unseen range and the wrong open file are the hazards. Shell writes the editor never sees are where content anchors go stale in a way that hurts.

## 2. Related Work

**Context management for agents.** Observation masking, which replaces all but the latest observations with placeholders, matches LLM summarization at about half the cost of an unmanaged agent on SWE-bench Verified [4]. Its benefit for search agents depends on the regime [5]. ContextRender selects historical tool results from a persistent execution-dependency graph within a fixed budget [6]. CORVUS removes stale snapshots by injecting only current file contents each cycle and reports 26% redundant re-reads for one model [7]. These systems change what the agent sees. We do not propose a context manager. We measure, in runs that used none, which observations edits actually depended on and when that dependence was unsafe.

**Staleness and coherence.** Concord is the closest work [8]. It defines context incoherence for observations whose sources change, provides a mitigation framework, and evaluates it on ConcordBench, where file contents become stale after subsequent edits. Coherence-debt experiments manipulate whether needed facts are present in context or in parametric memory [9]. Both are controlled studies. Ours is observational and complementary: it reports how often the conditions those systems guard against arise in real runs, and which of them matter.

**Edit interfaces.** SWE-agent introduced the agent-computer interface and its line-numbered `edit` command [1]. OpenHands uses a `str_replace_editor` whose `str_replace` command requires the old text to appear exactly once [2]. *Look Before You Leap* compares edit formats on constructed edits and reports that line-number edits corrupt 99.1% of files under a one-line shift, while search/replace fails cleanly [10]. Our position-addressed results are the in-the-wild counterpart of that controlled result: SWE-agent's linter catches many shifted edits, so we observe them as loud failures.

**Trajectory analysis.** Graphectory encodes 4,000 SWE-agent and OpenHands trajectories as graphs and links chaotic or backtracking structure to unresolved issues [11]. GRADE adds a dependency layer to execution graphs for failure prediction [12]. Behavioral profiles over 143,209 trajectories recover the agent stack from what agents do [13]. Failed trajectories are longer than successful ones [14]. Two recent studies show that pooled failure prediction is dominated by task difficulty and that within-task signals are weak [15], [16]. We therefore estimate outcome associations only within task instances (§4.4).

**Provenance.** A survey of evidence tracing and execution provenance for agents finds that no benchmark in its catalogue evaluates the complete provenance chain [17]. Our graph is a lexical, post-hoc instance of the provenance relations it describes, specialized to file state.

| Work | Real runs at scale | Measures staleness | Content vs position addressing | Outcome within task |
|---|---|---|---|---|
| Complexity Trap [4] | SWE-bench Verified runs | no | no | no |
| CORVUS [7] | 4 models, 2 benchmarks | re-reads | content only | no |
| Concord [8] | constructed benchmark | yes (external edits) | no | no |
| Coherence debt [9] | controlled tasks | fact availability | no | no |
| Look Before You Leap [10] | 640 constructed edits | shifts | yes | no |
| Graphectory [11] / GRADE [12] | 4,000 / six corpora | no | no | failure prediction |
| **This paper** | **147,110 runs, 957,979 edits** | **yes (self-induced)** | **yes** | **yes (fixed effects)** |

**The gap.** We found no measurement of how often coding agents act on context that their own writes made stale, in real runs, or of what that staleness becomes under each addressing mode.

## 3. The Context-Provenance Graph

A run is a sequence of actions $a_0, a_1, \ldots$. Action $a_t$ produces observation $o_t$, the text the tool returned. We build a directed graph with three edge types.

**Produced-by.** $a_t \rightarrow o_t$.

**Invalidates.** A successful write $a_s$ to path $p$ invalidates every earlier observation $o_j$ ($j < s$) that showed content of $p$. Writes come from the editor (`create`, successful `str_replace`, `insert` and `undo_edit` in OpenHands; successful `edit` and `create` in SWE-agent) and from the shell. Shell writes are recognised when the target is syntactically evident: redirection, `tee`, `sed -i`, `perl -pi`, `mv`, `cp`, `rm` and `touch`. Repository-wide operations (`git checkout`, `git stash`, `git reset --hard`, `git apply`, `patch`) invalidate every observation. A Python script that writes a file is *opaque* and is not counted, so our shell-write counts are lower bounds.

**References.** We call an identifier (at least four characters, not a stop word) a *carrier token* if it first appears in the run inside an observation, not in the system prompt or issue text and not first written by the agent. Action $a_t$ references observation $o_j$ if $a_t$'s arguments or reasoning use a carrier token whose most recent holder before $t$ is $o_j$. This is a lexical proxy for information flow. §4.3 validates it.

### 3.1 Addressing provenance of a content-anchored edit

An OpenHands `str_replace` names `old_str`, which must occur exactly once in the file. We normalize observations by stripping the line-number prefixes of `cat -n`, `grep -n` and the viewer, then search backwards for the most recent observation that contains the whole anchor. The edit falls into one of five classes:

- **Fresh.** The source observation exists and no write to the target file, and no repository-wide invalidation, happened between it and the edit.
- **Stale.** The source observation exists, but a later write to the target file invalidated it, and no fresher observation contains the anchor.
- **Self-authored.** No observation contains the anchor, but a single text the agent itself wrote does: the `file_text` of a `create`, or an earlier `new_str`.
- **Reconstructed.** No single observation or authored text contains the anchor, but at least 90% of its non-blank lines appear somewhere among earlier observations and authored text. The agent assembled it from fragments.
- **Unseen.** Fewer than 90% of its lines were ever observed or written by the agent.

### 3.2 Addressing provenance of a line-numbered edit

A SWE-agent `edit a:b` replaces lines $a$ through $b$ of the file that is currently open. Every window the viewer displays carries a header with the file and its total line count, and line-numbered content. We record each window as (file, first line, last line, file version). For an edit, we find the most recent window of that file that covers $[a, b]$:

- **Fresh.** A covering window exists and the file has not been successfully edited since it was displayed.
- **Stale, shifted.** A covering window exists, the file was edited since, and at least one of those edits started at or above line $b$ and changed the file's line count. The numbers the agent is using now point at different lines.
- **Stale, unshifted.** A covering window exists and the file was edited since, but no intervening edit shifted lines at or above $b$. The coordinates are still valid, but the content under them may have changed.
- **Partly seen.** Some window showed line $a$, but none covered the whole range.
- **Blind.** No window ever showed line $a$.

### 3.3 Failure signals

OpenHands reports a failed `str_replace` with *No replacement was performed* when the anchor is absent (`nomatch`) or occurs more than once (`multi`). SWE-agent runs a linter on every edit and rejects any edit that introduces a syntax or undefined-name error. It shows the agent how the edit would have looked and what the original was. The two signals are not equivalent. `nomatch` is a pure addressing failure. A lint rejection also fires for edits that are correctly addressed but badly written, which is why SWE-agent's fresh-edit failure rate is high. To separate the two, we look for two signs of misaddressing in every rejected edit. The first is that the replacement repeats a line of at least 12 characters that sits within 15 lines outside the edited range and not inside it, so that applying the edit would duplicate the line. The second is that the agent's reasoning names a file it has handled, but not the one that is open. Both are conservative: an edit can be misaddressed and show neither. We compare classes *within* each corpus, never failure levels across corpora.

## 4. Data and Method

### 4.1 Corpora

| | OpenHands | SWE-agent |
|---|---|---|
| Runs | 67,074 | 80,036 |
| Task instances | 6,306 | 3,591 |
| Models | 1 | 3 |
| Resolved runs | 47.9% | 16.7% |
| Median actions per run | 61 | 17 |

**Table 1.** The two corpora.

*OpenHands.* `nebius/SWE-rebench-openhands-trajectories` [18]: 67,074 runs of OpenHands v0.54 driven by Qwen3-Coder-480B-A35B-Instruct on SWE-rebench issues [3] from 1,823 Python repositories, each labelled resolved or not by the issue's tests. The editor is content-anchored, and every successful edit echoes a snippet of the edited region.

*SWE-agent.* `nebius/SWE-agent-trajectories` [19]: 80,036 runs of SWE-agent with three fine-tuned Llama-family models (8B, 70B and 405B parameters; 70B produces most runs) on SWE-bench-style issues, labelled by test outcome. The editor is line-numbered and stateful: `edit` applies to whichever file is open.

Both datasets are CC BY 4.0. Each task instance has many runs: about 10.6 per instance in OpenHands and 22 in SWE-agent. That makes within-instance comparison possible (§4.4). We did not re-run any agent. Every number below is a property of runs that already happened.

### 4.2 Parsing and first attempts

A single parser normalizes both corpora into actions with tool, path, anchor or range, shell command, observation and error class, and the graph is built in one pass per run. Failed edits cluster: an agent that fails often retries the same edit several times, and later attempts are not independent of the first. We therefore mark an edit as a **retry** when the previous edit in the run failed, and report **first-attempt** failure rates as the primary measure. 690,248 of the 957,979 classified edits are first attempts. All-attempt rates are reported alongside. Rates carry Wilson 95% intervals.

### 4.3 Validating the reference model

For OpenHands edits whose anchor has a source observation, the exact provenance is known: it is that observation. The lexical reference model agrees, in that the edit references the same observation, for 205,396 of 242,345 edits (84.8%, 95% CI 84.6–84.9%). The disagreements are mostly anchors made of punctuation, keywords and short identifiers, which carry no carrier token. We also inspected 40 randomly sampled edits that the first version of our classifier called *unwitnessed*. Most were long anchors, often whole scratch scripts, that the agent had assembled from several partial views and its own edits. The inspection was done with an AI assistant (see *Use of AI Tools*). It is why §3.1 separates *reconstructed* from *unseen*.

### 4.4 Outcome association within a task

Run outcome depends mostly on task difficulty [15], [16], and hard tasks also produce long, edit-heavy runs. We therefore regress resolution on a run's share of stale edits and its share of reconstructed, unseen, partly-seen or blind edits, controlling for log run length and log edit count, with task-instance fixed effects (a within-instance linear probability model). Standard errors are clustered by instance. Only instances with both resolved and unresolved runs inform the slopes.

## 5. Results

### 5.1 Prevalence (RQ1)

Stale addressing is common in OpenHands and rare in SWE-agent. In OpenHands, 16.4% of edits copy their anchor from a view that a later write had made stale, and 34.1% of runs contain at least one such edit. Reconstructed and unseen anchors are 4.7% of edits. In SWE-agent, 3.8% of edits use a range from a stale window, 7.6% of runs contain one, and 7.4% address lines that were only partly or never displayed. The difference is mechanical. SWE-agent re-displays the edited window after every successful edit, so its agent usually works from a fresh view. OpenHands echoes only a snippet, and its agent often edits a file several times from one long view.

### 5.2 Content anchors: staleness is nearly harmless (RQ2)

| Class | Edits (all) | Share | First attempts | First-attempt failure [95% CI] | All-attempt failure |
|---|---|---|---|---|---|
| Fresh | 186,780 | 55.1% | 175,219 | 1.0% [1.0, 1.1] | 1.6% |
| Self-authored | 80,607 | 23.8% | 77,137 | 1.3% [1.2, 1.4] | 1.6% |
| Stale | 55,565 | 16.4% | 53,791 | 1.7% [1.6, 1.8] | 2.0% |
| Reconstructed | 14,011 | 4.1% | 12,303 | 24.3% [23.6, 25.1] | 29.0% |
| Unseen | 1,790 | 0.5% | 1,506 | 57.9% [55.4, 60.4] | 62.3% |

**Table 2.** OpenHands content-anchored edits by addressing provenance.

The table counts every `str_replace` call. In 10,010 of them, 8,765 of them first attempts, the editor rejected the call before it looked for the anchor, almost always because the old and new text were identical. We do not count those as addressing failures. With those calls left out, first attempts fail 24.9% of the time for reconstructed anchors, 61.5% for unseen ones, 1.7% for stale ones and 1.0% for fresh ones.

A stale anchor fails 1.7% of the time on its first attempt, against 1.0% for a fresh one. That is statistically clear and practically small. The reason is in what an anchor is. An anchor asserts that a specific piece of text exists. An intervening write invalidates that assertion only if it touched that text, and most intervening writes are to other parts of the file. Most stale views are stale somewhere else.

Fresh anchors also fail for a different reason than the others. Of the 2,964 failed fresh edits (all attempts), 2,668 failed because the anchor occurred more than once, and only 296 because it was absent. A fresh anchor is right but not unique. Reconstructed and unseen anchors fail the other way: 4,032 of 4,061 and 1,109 of 1,115 failed because the text did not exist.

### 5.3 The hazard is reconstruction (RQ2)

An anchor that no single observation contains fails 24.3% of the time on its first attempt even when nearly all of its lines were observed somewhere. That is 24 times the fresh rate. An anchor containing lines the agent never observed fails 57.9% of the time. Together these two classes are 4.7% of edits. Measured against the fresh rate, OpenHands has about 4,310 excess first-attempt failures, which is 57% of all its first-attempt failures. Reconstructed and unseen anchors cause 86% of that excess. Stale anchors, at 16.4% of edits, cause 9%, and self-authored anchors 5%. The mechanism is the one the inspection showed. The agent creates a scratch script, edits it three times, and later wants to change a block that now exists only as the merge of its original text and three diffs. It writes the anchor from that mental merge and gets the merge wrong. Reconstruction failure is a property of how the agent knows the text, not of how old its knowledge is. A recently written block can still be reconstructed wrongly.

The hazard is there whether the target is repository source or the agent's own test or scratch file (Table 6). Reconstructed anchors fail 22.9% of the time on source files and 26.0% on scratch files.

### 5.4 What keeps the agent coherent, and what does not (RQ3)

| Write that made the anchor stale | First attempts | Failure [95% CI] |
|---|---|---|
| Editor | 52,236 | 1.7% [1.6, 1.8] |
| Repository-wide (git, patch) | 1,317 | 1.6% [1.0, 2.4] |
| Shell (redirect, `sed -i`, `mv`, …) | 238 | 8.4% [5.5, 12.6] |

**Table 3.** Stale OpenHands anchors by the write that made them stale.

When the write that made an anchor stale went through the editor, the stale anchor fails no more often than any other stale anchor. When it went through the shell, it fails about five times as often. The editor confirms every write with an echo of the edited region, so the agent's context sees the change it made. A `sed -i` or a heredoc redirect prints nothing about the file's new content, so the agent's latest view of that file is silently out of date. Shell writes are rare here (238 first attempts), and the interval is wide, but the direction is consistent with the next table.

| Source observation | Class | First attempts | Failure [95% CI] |
|---|---|---|---|
| Edit echo | fresh | 59,526 | 0.6% [0.5, 0.7] |
| File view | fresh | 111,551 | 1.1% [1.0, 1.2] |
| File view | stale | 29,002 | 1.5% [1.4, 1.7] |
| Edit echo | stale | 23,222 | 1.6% [1.5, 1.8] |
| Shell inspection (`cat`, `grep`, `sed -n`) | fresh | 2,713 | 3.4% [2.8, 4.2] |
| Shell inspection | stale | 1,098 | 3.9% [2.9, 5.2] |
| Python script output | fresh | 857 | 6.7% [5.2, 8.5] |
| Git output | fresh | 302 | 3.0% [1.6, 5.6] |
| Python script output | stale | 218 | 16.5% [12.2, 22.0] |
| Test output | fresh | 187 | 12.8% [8.8, 18.4] |

**Table 4.** OpenHands first-attempt failure by the kind of observation the anchor came from (cells with at least 150 edits).

Anchors copied from the editor's own echo are the most reliable of all: 0.6%, about half the rate for anchors copied from a file view. Anchors taken from shell inspection fail three to six times as often as editor-sourced ones, even when fresh. Shell output reformats text: `grep -n` prefixes, truncated lines, tabs rendered differently. The echo is an under-appreciated design feature. It is the editor's write-through acknowledgement, and it keeps the context coherent at the point where the agent is most likely to edit next.

### 5.5 Line numbers: staleness becomes failure (RQ2)

| Class | Edits (all) | Share | First attempts | First-attempt failure [95% CI] | All-attempt failure |
|---|---|---|---|---|---|
| Fresh | 549,636 | 88.8% | 346,921 | 16.0% [15.8, 16.1] | 36.5% |
| Stale, shifted | 13,792 | 2.2% | 5,660 | 25.9% [24.8, 27.0] | 56.8% |
| Stale, unshifted | 9,766 | 1.6% | 4,525 | 47.0% [45.5, 48.4] | 64.9% |
| Partly seen | 14,993 | 2.4% | 2,708 | 19.9% [18.5, 21.5] | 60.8% |
| Blind | 31,039 | 5.0% | 10,478 | 44.8% [43.8, 45.7] | 69.9% |

**Table 5.** SWE-agent line-numbered edits by addressing provenance. Failure is a linter rejection.

Under position addressing, every non-fresh class fails more often than fresh. A range from a window that a later line-shifting edit invalidated fails 25.9% of the time on its first attempt, against 16.0% for a fresh one. A range over lines never displayed fails 44.8%. *Stale, unshifted* ranges fail most often of all (47.0%) although their coordinates are still valid. We return to them below. The failures we observe are the loud subset. A line-shifted edit that happens to lint cleanly corrupts the file silently, which is the failure mode a controlled study found in 99.1% of shifted edits [10], and our data cannot see it.

**How much of this is addressing, and how much is bad code?** A linter rejects both. Table 5a applies the two signs of §3.3 to first attempts on repository source files.

{{p1_lint}}

**Table 5a.** SWE-agent first-attempt failures on repository source, as a share of first attempts in each class. An edit can show both signs.

Shifted ranges fail 17.0 points more often than fresh ones, and 70% of that excess is edits that would have duplicated a line just outside the range. That is what a range that is off by a few lines looks like. Blind edits fail 16.6 points more often, and 46% of the excess is edits whose reasoning names another file. The rest of the blind excess carries neither sign, so we cannot say whether those edits missed their target or were badly written. Fresh edits are not free of addressing errors either: 5.8% of them fail with a repeated boundary line, because an agent can miscount lines it is looking at.

**Why edits with valid coordinates fail.** In 97% of *stale, unshifted* first attempts the agent had already seen a newer window of the same file, but it showed a different region. A common sequence is an edit further down the file, then a script run, then an edit higher up. In 68% of cases every intervening edit was below the range, so neither the line numbers nor the lines had changed. Those edits fail 60.9% of the time. The others fail at most 20.9%. Staleness cannot be the cause when nothing in the range changed. The open-file pointer is: 25% of the source-file edits in this class name another file in their reasoning, and those fail 78.7% of the time, against 37.7% for the rest. They account for 68% of the class's excess over fresh edits. In a typical case the agent has patched the library, runs its reproduction script, decides to change the script, and sends `edit 1:1` while the library file is still open. The automatic sign undercounts: in a fixed sample of 14 failures it did not flag, nine were also meant for another file. Seven say they are editing a test or reproduction script, and two contain only demonstration code. The sample is in the companion repository. This class is therefore mainly a wrong-file hazard that our window-based definition picks up, and we do not count it as evidence that stale content causes failure.

The hazard is not confined to this class. SWE-agent's `edit` applies to the file that is open, and that file is a piece of state the agent must track. In 21,102 edits the agent's own reasoning named a file other than the open one. Those edits failed 52.1% of the time, against 39.2% for the rest (all attempts). In one case the agent meant to change its reproduction script and rewrote the head of the library's configuration module instead.

### 5.6 Robustness

{{p1_model_target}}

**Table 5b.** SWE-agent first-attempt failure by model and edit target, with 95% intervals. *Scratch* covers test and reproduction files.

On source files, blind and *stale, unshifted* ranges fail more often than fresh ones for all three models, although for 405B the blind interval overlaps the fresh one. The result for *stale, shifted* ranges is narrower. It is clear for the 70B model (39.5% against 20.8%), which made 5,081 of the 5,660 shifted edits. For 8B the source-file difference is small and within the interval (25.6% against 23.0%), and 58% of its shifted edits are in scratch files, where they almost never fail. That mix is why its pooled rate looks low. For 405B the 130 shifted source edits fail less often than fresh ones (13.8% against 20.2%). We therefore claim the shifted-range hazard for the 70B model and not for the other two.

| Corpus | Target | Fresh | Stale (any) | Reconstructed / blind |
|---|---|---|---|---|
| OpenHands | repository source | 0.8% | 1.4% | 22.9% |
| OpenHands | test or scratch file | 2.3% | 3.7% | 26.0% |
| SWE-agent | repository source | 20.9% | 43.4% | 37.5% |
| SWE-agent | test or scratch file | 10.7% | 6.5% | 54.7% |

**Table 6.** First-attempt failure by edit target.

On repository source files, which are the edits that end up in the patch, SWE-agent's stale ranges fail more than twice as often as fresh ones (43.4% vs 20.9%). On scratch files stale ranges fail less often than fresh ones. We have not established why.

### 5.7 Run outcome (RQ4)

| Corpus | Runs | Informative instances | Stale share β (SE) | Reconstructed/blind share β (SE) | log steps β (SE) |
|---|---|---|---|---|---|
| OpenHands | 66,756 | 1,712 | −0.1 pp (0.9) | −0.5 pp (1.2) | −5.9 pp (0.9) |
| SWE-agent | 76,970 | 805 | −2.4 pp (1.0) | −2.6 pp (0.8) | −3.1 pp (0.3) |

**Table 7.** Within-instance linear probability of resolution. Coefficients are percentage points per unit change in each share (0 to 1). Instance fixed effects; SEs clustered by instance.

Within a task, hazardous addressing has a small association with whether a run resolves the issue. In OpenHands it is indistinguishable from zero. In SWE-agent, moving a run from no stale edits to all stale edits lowers its resolution probability by 2.4 points, and the same is true of blind and partly-seen edits. Run length, the usual marker of a struggling run, matters more in both corpora. The cost of incoherent context is paid mainly in failed edits and retries: 267,731 of the 957,979 edits are retries of a failed edit, and retries fail at 68.9%. It is paid much less in failed tasks. Agents notice a loud failure, re-read, and try again. That is the reason to prefer loud failures. It is also a warning about the silent kind that §5.5 cannot see.

## 6. Discussion

**Content addressing is the coherence protocol.** The cheapest way to make an append-only context safe against the agent's own writes is to make every write assert what it expects to find. An anchor is a compare-and-swap: it succeeds only if its precondition still holds. Under that discipline, 16% of edits copy from a stale view and pay almost nothing for it. Position addressing has no precondition. It must be fresh to be safe, and we observe the cost when it is not. Interfaces that still accept line numbers, including tools that act on "the current file", should carry a content check or reject ranges whose window predates a shifting write.

**Guard against reconstruction, not age.** Age-based context policies, such as masking old observations or re-reading after N steps, aim at the wrong variable for content-anchored editors. The hazardous edits are those whose anchor no single observation contains. That is cheap to detect before the call: search the context for the anchor. If it is absent, re-view the target region first. The check costs one substring search, and it targets the 4.7% of edits that cause 86% of the excess failures.

**Echo every write; invalidate on side channels.** The editor's echo is why editor-made staleness is harmless and editor-sourced anchors are the most reliable. Shell writes have no echo. A runtime that sees `sed -i`, a heredoc or a `mv` touching a file the agent has viewed should either echo the new region or annotate the old view as stale. Concord's annotation policy [8] is exactly this mechanism. Our data say where it matters most: side-channel writes, not editor writes.

**The provenance graph as a runtime monitor.** Everything in §3 can be computed online, as each action arrives, in linear time per run. A runtime could keep the graph and refuse, or warn about, an edit whose provenance class predicts failure: a reconstructed or unseen anchor, a blind or shifted range, or an edit whose reasoning names a file other than the open one. These are pre-flight checks that cost nothing to run.

## 7. Threats to Validity

**Two corpora, two models, two scaffolds.** Addressing mode is confounded with model and scaffold across corpora. We never compare failure levels across corpora, only orderings of classes within each, and §5.6 reports the SWE-agent classes separately for each of its three models. The shifted-range result rests on one of them.

**Failure signals differ.** `nomatch` and `multi` are pure addressing failures. Linter rejections include correctly addressed edits that are badly written, and they miss wrongly addressed edits that lint cleanly. Table 5a separates the rejections that carry a direct sign of misaddressing, but its signs are heuristics and leave many failures unexplained. The SWE-agent rates are therefore an underestimate of positional harm and an overestimate of pure addressing failure.

**Parsing is conservative.** Shell writes are recognised only when their target is syntactically evident. Opaque writers such as Python scripts are not counted. Some edits we call fresh may therefore be stale, which would bias the stale-versus-fresh contrast toward zero. Reconstruction uses a 90% line-coverage threshold. A different threshold moves edits between *reconstructed* and *unseen*, not into *fresh*.

**The reference model is lexical.** It agrees with exact provenance 84.8% of the time where exact provenance is known. It is used here only to validate provenance and in the robustness description, not to define any class in Tables 2–6.

**Training-data collection runs.** Both corpora were generated to train agents. The models are not the strongest available, and SWE-agent's models are fine-tuned on similar data. Rates will differ for other models. The mechanisms (anchors survive unrelated writes; line numbers do not; shell writes are not echoed) are properties of the interfaces.

**Observational design.** Class membership is not randomized. Hard regions of hard files may attract both reconstructed anchors and failures. The within-instance analysis removes task difficulty but not within-task selection.

## 8. Conclusion

Agents keep their context in an append-only log and then change the world it describes. In 147,110 real runs, the damage that does depends on how edits address the file. When an edit names the text it expects to find, a stale view almost never hurts. What hurts is an anchor the agent reconstructed in its head from fragments, and a file changed through the shell, behind the editor's back. When an edit names line numbers, the hazards are ranges that have shifted, ranges never displayed, and the wrong file being open, and the linter catches only the loud part of them. For runtime and tool designers the lessons are short. Address by content, and name the file in the edit. Echo every write. Check that an anchor exists in context before sending it. Treat shell writes as invalidations.

## Data Availability

Both corpora are public on Hugging Face under CC BY 4.0 [18], [19]. The parser, the graph builder, every analysis script, and the JSON result file behind each table are in the companion repository [20]. Running `trajlab.run_all` and `trajlab.pass3`, then `analysis/p1_coherence.py` and `analysis/rev1_diagnostics.py`, regenerates every number in this paper except the two sample readings (§4.3, §5.5).

## Use of AI Tools

The author used Claude (Anthropic) to help write analysis code, inspect the sampled cases in §4.3 and §5.5, draft and edit text, and check references against the arXiv API. The author designed the study, verified every reported number against the result files, and takes full responsibility for the content.

## Conflicts of Interest

The author works in industry. This research was done independently, without employer funding, data or systems. The author maintains the open-source companion repository.

## Version History

**v1.2 (December 2026).** Corrects the OpenHands failure counts. The parser searched only the first 2,000 characters of an error message, and an error that quotes a long anchor gives its reason after the quote. v1.0 and v1.1 therefore counted 1,272 failed edits, 910 of them first attempts, as successes. The first-attempt failure rate rises from 18.4% to 24.3% for reconstructed anchors and from 53.7% to 57.9% for unseen ones. The other three classes move by at most 0.1 points. Tables 2, 3, 4 and 6 and every figure in the text that depends on them are updated. The provenance classes, the SWE-agent results and Table 7 do not change. This version also says how calls rejected before the anchor was looked up are counted, corrects the share of reconstructed and unseen anchors from 4.6% to 4.7%, and adds two rows that were missing from Table 4.

**v1.1 (December 2026).** Adds Table 5a and the per-model, per-target Table 5b. Corrects the explanation of *stale, unshifted* edits: v1.0 said they were mostly re-edits of lines the agent had just changed, but only 2.8% are. Limits the shifted-range claim to the 70B model. Corrects who inspected the samples.

## References

*(Metadata of every arXiv reference verified against the arXiv API, 2026-12-14.)*

[1] J. Yang, C. E. Jimenez, A. Wettig, K. Lieret, S. Yao, K. Narasimhan, O. Press. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. arXiv:2405.15793, 2024.

[2] X. Wang, B. Li, Y. Song, F. F. Xu, X. Tang, M. Zhuge, et al. OpenHands: An Open Platform for AI Software Developers as Generalist Agents. arXiv:2407.16741, 2024.

[3] I. Badertdinov, A. Golubev, M. Nekrashevich, A. Shevtsov, S. Karasik, A. Andriushchenko, et al. SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents. arXiv:2505.20411, 2025.

[4] T. Lindenbauer, I. Slinko, L. Felder, E. Bogomolov, Y. Zharov. The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management. arXiv:2508.21433, 2025.

[5] H. Zhang, Q. Xu, Z. Li, L. Zhang, P. Jiang, Y. Zhang, J. McAuley. Masking Stale Observations Helps Search Agents -- Until It Doesn't: A Regime Map and Its Mechanism. arXiv:2606.00408, 2026.

[6] S. Kashmira, J. L. Dantanarayana, L. Tang, J. Mars. ContextRender: From Execution Dependencies to Agent Context. arXiv:2609.37743, 2026.

[7] M. Zheng, D. OBrien, S. Cui, P. Pashakhanloo, R. Mukherjee, M. Kim, S. Kuhar. CORVUS: Context Optimization and Reduction Via Underlying Synchronization for LLM Coding Agents. arXiv:2607.22711, 2026.

[8] Y. Liu, J. Fang, C. Qian. When Agent Context Goes Stale: Incoherence in Volatile Agent Context. arXiv:2610.05281, 2026.

[9] B. Mohammadi, L. Klein, A. Chadha, A. Arora, L. Bindschaedler. The Working Set of a Coding Agent: Coherence Debt in Repository-Scale Tasks. arXiv:2608.16630, 2026.

[10] A. Althoubi. Look Before You Leap: Pre-Action Verification for LLM Agents. arXiv:2609.11957, 2026.

[11] S. Liu, Y. Chen, R. Krishna, S. Sinha, J. Ganhotra, R. Jabbarvand. Process-Centric Analysis of Agentic Software Systems. arXiv:2512.02393, 2025.

[12] Y. Zhao. GRADE: Graph Representation of LLM Agent Dependency and Execution. arXiv:2606.22741, 2026.

[13] I. Badertdinov, A. Golubev. Interpreting Coding Agents Through Their Behavioral Trajectories. arXiv:2611.17440, 2026.

[14] O. Majgaonkar, Z. Fei, X. Li, F. Sarro, H. Ye. Understanding Code Agent Behaviour: An Empirical Study of Success and Failure Trajectories. arXiv:2511.00197, 2025.

[15] M. EsfandyariDoulabi, L. Arkoh, B. Tadesse, V. Patel, M. Sharma, M. d'Amorim, W. Assunção. Disentangling Task Difficulty from Run-Level Failure in Agent Failure Prediction. arXiv:2610.05572, 2026.

[16] X. Shi, W. K. G. Assunção. Hard Issue, Weak Model, or Bad Run? Rethinking Failure Prediction for Coding Agents. arXiv:2611.08285, 2026.

[17] Y. Wang, J. Zhang, Z. Wu, T. Cai, Z. Liu, Z. Sun, et al. From Agent Traces to Trust: A Survey of Evidence Tracing and Execution Provenance in LLM Agents. arXiv:2606.04990, 2026.

[18] M. Trofimova, A. Shevtsov, I. Badertdinov, K. Pyaev, S. Karasik, A. Golubev. OpenHands Trajectories with Qwen3-Coder-480B-A35B-Instruct. Nebius blog and dataset `nebius/SWE-rebench-openhands-trajectories`, Hugging Face, 2025. https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories

[19] Nebius. SWE-agent trajectories. Dataset `nebius/SWE-agent-trajectories`, Hugging Face, 2024. https://huggingface.co/datasets/nebius/SWE-agent-trajectories

[20] A. Baby. trajectory-lab: context-provenance analysis of public coding-agent trajectories. Companion artifact, 2026. https://github.com/ajinb/trajectory-lab
