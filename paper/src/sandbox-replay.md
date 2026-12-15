---
title: "What the Sandbox Would Have Blocked: Replaying Sandbox Policies over 147,000 Coding-Agent Runs"
description: "A blanket install ban costs 19% of solvable OpenHands tasks; allowing self-installs cuts that to 1.6%. Delete bans mostly hit end-of-run cleanup and cost under 1% without it."
authors: ["Ajin Baby"]
pubDate: "2026-12-14"
version: "v1.1"
status: "preprint"
keywords: ["coding agents", "sandboxing", "agent security", "least privilege", "policy enforcement", "agent trajectories", "AI safety", "platform engineering"]
pdf: "/research/sandbox-replay.pdf"
code:
  url: "https://github.com/ajinb/trajectory-lab"
  label: "trajectory-lab"
  note: "Shell-command parser, policy replay, ownership and need classification, and the result file behind every table."
---

## Abstract

Platform teams that deploy coding agents must choose sandbox policies: no network, no package installs, no deletes, no history rewrites. These policies are usually set from intuition, or tested by re-running a dozen agents on a benchmark. We measure their friction offline instead, at scale. We parse every shell command in 147,110 real runs from two public corpora of coding-agent trajectories, replay a set of common policies, and ask three questions of each. How many runs would hit a denial? When in the run would it happen? And would the task still have *some* compliant successful run? Blanket policies look expensive. Denying network access stops 29% of OpenHands runs, and removes every compliant successful run for 19.5% of the tasks the agent can solve. Denying deletes would hit 59% of OpenHands runs and 36% of SWE-agent runs, and 17–20% of solvable tasks have no successful run without a delete. **But most of those deletes are cleanup**, issued after the last write to any file in the final patch. If a denied cleanup delete leaves the finished patch alone, a delete ban costs only 0.4–0.6% of solvable tasks. How a denial is handled matters as much as what is denied. The picture also changes when a policy looks at *provenance*. **Most deletes remove files the agent itself created**: 172,000 against 6,000 pre-existing files in OpenHands. A policy that denies only deletes of pre-existing files touches 2.6–4.0% of runs and loses 0.6–0.7% of solvable tasks even when every denial ends the run. **Most installs in OpenHands reinstall the repository itself or its requirements.** Denying every other install stops 5.9% of runs and loses 1.6% of solvable tasks, against 19.0% for a blanket ban. Within the same task, runs that would violate a policy resolve no less often than compliant ones, and in SWE-agent deleting runs resolve 8 points *more* often, because a cleanup delete marks a finished workflow. Policy friction should be measured by tasks lost rather than runs flagged, and policies should be written over provenance, not over command names. Provenance says why a package is installed, not whether it is safe, so install rules still need an allowlist or a trusted mirror.

**Keywords:** coding agents, sandboxing, agent security, least privilege, policy enforcement, agent trajectories, AI safety, platform engineering.

---

## 1. Introduction

A coding agent with a shell can do anything its user can. Platform teams contain that power with sandbox policies, and the policies have a cost: an agent that cannot install a missing dependency or delete a stale build directory may fail a task it would otherwise solve. How large is that cost? The best current evidence comes from live re-runs. *The Hardening Tax* evaluates twelve agents on Terminal-Bench under nested enterprise policy levels and finds success losses of up to 18.4 points under the strictest level [4]. Live re-runs are the gold standard, but they are expensive, and they cover tens of tasks per policy.

Other work hardens the enforcement point. Tether enforces stateful policies over the observed side effects of an action in an ephemeral sandbox [5]. ParseGap shows that command checkers and shells disagree about what a command does [6]. Caper pre-executes commands in a snapshot before approval [7]. Aletheia tests whether the permissions an agent's rule files request are actually necessary [8]. These systems decide whether one action is allowed. None measures how often real agent workloads would collide with a given policy, or whether the collisions matter.

We measure that offline, over existing trajectories. Every run in two public corpora is a recorded sequence of shell commands with a known outcome. Replaying a policy over the commands tells us which runs would hit a denial and where. Comparing compliant and non-compliant runs *on the same task* tells us whether a compliant path to success exists. This is cheaper than live re-runs by orders of magnitude, covers 147,110 runs on 9,897 tasks, and shows which part of a policy causes the friction.

- **RQ1.** How often do real agent runs use capabilities that common sandbox policies deny?
- **RQ2.** What would each policy cost, measured as tasks that lose every compliant successful run?
- **RQ3.** Can policies that use provenance, such as who created a file or why a package is installed, keep the protection and drop the friction?

## 2. Data

Both corpora are public on Hugging Face under CC BY 4.0. **OpenHands** (`nebius/SWE-rebench-openhands-trajectories`) holds 67,074 runs of OpenHands v0.54 [2] with Qwen3-Coder-480B on 6,306 SWE-rebench instances [3], [9]. **SWE-agent** (`nebius/SWE-agent-trajectories`) holds 80,036 runs of SWE-agent [1] with fine-tuned Llama-family models on 3,591 instances [10]. Each instance has several runs, from about 10 per instance in OpenHands to about 22 in SWE-agent. That multiplicity is what lets us ask whether a compliant successful run exists. The parser is shared with a companion study [11].

## 3. Method

### 3.1 Command categories

A conservative parser splits each shell command into simple commands, strips heredoc bodies and tracks the working directory. It assigns each simple command to categories:

- network: package installs, fetches such as `curl` and `wget`, and Python HTTP one-liners
- deletes and recursive deletes
- git history rewrites (`reset --hard`, `rebase`, `push --force`, branch deletion)
- privilege use (`sudo`, `chmod` and `chown` on system paths)
- writes to system paths or outside the repository root
- environment mutation (exports, shell profile edits)
- process control (`kill`, `pkill`)

Editor actions are not shell commands and are not covered by shell policies.

### 3.2 Policies and measures

A policy denies a set of categories. For each policy and corpus we report:

- the share of runs that would hit at least one denial;
- the same share among resolved runs;
- the median position of the first denial, as a fraction of run length;
- **solvable tasks lost**: instances with at least one resolved run where no resolved run is compliant. This treats any denial as ending the run.

That last assumption is too strict for deletes at the end of a run. We therefore split deletes by timing. A delete is **cleanup** if no later editor action or recognised shell write touches a file of the final patch, and **mid-run** otherwise. Runs without a patch count as mid-run. We recompute tasks lost with cleanup deletes set aside, which models a sandbox that refuses the delete, returns an error and lets the run finish.

We also report a within-instance linear probability model of *resolved* on a violation indicator. It controls for log run length, with standard errors clustered by instance. It asks whether, on the same task, violating runs succeed more or less often than compliant ones.

### 3.3 Provenance-aware variants

We classify each delete target and each install by provenance:

- **Delete ownership.** A deleted path is *agent-created* if the run wrote it earlier, through the editor or a shell redirect. Otherwise it is *pre-existing*, or *unknown* for globs and directories.
- **Install need.** An install is a *self-install* if it installs the repository itself (`pip install -e .`) or its requirements file. It is *need-driven* if a missing-module or command-not-found error appeared earlier in the run. Otherwise it is *unprompted*.

These classes define narrower policies: deny deletes of pre-existing files only, deny installs except self-installs, and deny unprompted installs only.

## 4. Results

### 4.1 RQ1: What agents actually do

**Table 1. Share of runs that use each capability at least once.**

{{p5_t1}}

Deleting is common in both scaffolds, and in SWE-agent it is concentrated in successful runs: 64% of resolved runs delete something, against 36% of all runs. Package installs appear in 28% of OpenHands runs and 4% of SWE-agent runs. Git history rewrites appear in 7.4% of OpenHands runs. Everything else is rare: privilege use, system-path writes and process control each appear in about 1% of runs or fewer.

### 4.2 RQ2: What blanket policies would cost

**Table 2. Blanket policies.** Position is the fraction of the run elapsed at the first denial. *Strict* denies every category in Table 1 except plain deletes, plus writes outside the repository root.

{{p5_t2}}

Measured by runs flagged, the network and delete policies look prohibitive for OpenHands: 29% and 59% of runs would hit a denial. Measured by tasks lost they are still costly, at 19.5% and 17.2% of solvable tasks. Yet the within-task estimates show no penalty for the behavior the policies target. On the same task, runs that use the network resolve as often as compliant runs, and runs that delete resolve slightly more often (+1.1 points). A blocked install happens early, at a median of 12% into the run, as the agent sets up its environment. A blocked delete happens at the very end, at a median of 94%, as the agent cleans up. The rare categories cost almost nothing. Denying privilege use and system writes loses 0.2% of solvable OpenHands tasks and none in SWE-agent. Denying git history rewrites loses 1.0% in OpenHands.

SWE-agent behaves differently. Its network use is rare, so a no-network policy loses two solvable tasks out of 838. Its deletes, however, are tied to success: violating runs resolve 8.4 points more often than compliant runs on the same task. Most SWE-agent deletes remove files the agent created itself (Table 4) and come late in the run, at a median of 85% of its length: the agent clears its own scratch and reproduction files before submitting. A delete is a marker of a finished workflow. A blanket delete ban would block the last step of a successful run.

That makes the delete rows of Table 2 an upper bound that is far from the likely cost. Table 3 sets cleanup aside.

**Table 3. Delete policies with and without end-of-run cleanup.** Every delete is counted here, including globs and directories, so the first row of each corpus differs slightly from Table 2.

{{p5_cleanup}}

In OpenHands 98% of deletes of agent-created files happen after the patch is complete, and in SWE-agent 81% do. With cleanup set aside, a blanket delete ban costs 16 of 3,792 solvable OpenHands tasks (0.4%) and 5 of 838 SWE-agent tasks (0.6%), instead of 17.4% and 20.2%. The cost of a delete ban therefore depends mostly on enforcement. A sandbox that aborts the run on a denial pays the high figure. One that returns an error and continues should pay something near the low one. It also keeps the scratch files, which have to be excluded from the patch when it is collected.

### 4.3 RQ3: Provenance changes the answer

**Table 4. Who created the files that get deleted.**

{{p5_t3}}

**Agents mostly delete their own files.** In OpenHands, 171,618 deletes remove files the run created, against 5,926 that remove pre-existing files. Only 4.0% of OpenHands runs and 2.6% of SWE-agent runs ever delete a file that existed before the run started.

**Table 5. Why packages get installed.**

{{p5_t4}}

**Most OpenHands installs reinstall the repository under test or its requirements**: 19,853 of 25,107 installs. Another 4,057 follow an error that named a missing module or command. Only 1,197 installs, in 1.3% of runs, are unprompted. SWE-agent installs are fewer and mostly need-driven.

**Table 6. Provenance-aware policies.** Every denial is treated as ending the run, as in Table 2. *Deny any delete* counts deletes whose target could be resolved to a file (agent-created or pre-existing). Glob and directory deletes are left out, so its figures are slightly lower than the blanket delete policy in Table 2.

{{p5_t5}}

The narrower policies keep most of the protection and shed most of the friction:

- **Deny deletes of pre-existing files.** This stops 4.0% of OpenHands runs instead of 57.1%, and loses 0.6% of solvable tasks instead of 14.6%. In SWE-agent it loses 0.7% instead of 20.2%. It still protects every file the agent did not create. Unlike a blanket ban, its low cost does not depend on how denials are handled.
- **Deny installs except self-installs.** This stops 5.9% of OpenHands runs instead of 28.0%, and loses 1.6% of solvable tasks instead of 19.0%. A self-install can be served from a pre-built environment or a local package cache with no external network.
- **Deny unprompted installs only.** This stops 1.3% of OpenHands runs and loses 0.2% of solvable tasks. It allows installs that answer an observed missing dependency. That makes the install explicable, not safe (§5).

No provenance-aware policy shows a within-task difference in resolution that would suggest it blocks the runs that succeed.

## 5. Discussion

**Count tasks lost, not runs flagged.** A policy that flags 59% of runs sounds unusable. A policy that removes the compliant solution for 19% of tasks, as a blanket install ban does, is costly, and its provenance-aware variant, which costs 1.6%, is cheap. Platform teams evaluating policies should measure against their own traces with the solvable-tasks-lost measure. It needs only several runs per task and a pass label.

**Write policies over provenance.** "No `rm`" and "no `pip`" are written over command names, and command names are a poor proxy for risk. The risk in a delete is destroying something the agent did not make. The risk in an install is fetching code nobody asked for. Both can be decided from the run's own history: what it wrote, and what errors it saw. Stateful policy engines such as Tether [5] can express exactly these conditions. Our data says which conditions matter.

**Provenance answers why, not what.** A missing-module error explains an install but does not vouch for the package. Code-generating models often name packages that do not exist [13], and an attacker can register such a name. An agent that meets `ModuleNotFoundError` and installs the name it guessed would pass our need-driven rule. So would an install steered by text injected into an earlier observation. A self-install is not harmless either: `pip install -e .` runs the repository's own build code. Provenance rules should decide whether an install is allowed to proceed, and an allowlist, a pinned lockfile or a vetted mirror should decide what can be fetched. We measure the friction of these rules, not the protection they give.

**Place denials where they cost least.** Install denials land early, when the agent can still adapt, for example by using what is already installed. Delete denials land at the end, when they mostly block cleanup. A sandbox that refuses the delete, lets the run continue and discards the workspace afterwards avoids nearly all of the cost in Table 2.

**Offline replay complements live re-runs.** Live re-runs [4] observe adaptation but cover few tasks. Offline replay covers every recorded run but cannot observe adaptation. Together they bracket the true cost.

## 6. Threats to Validity

**No adaptation.** A blocked agent might find another way, so tasks lost is an upper bound on the real cost. It might also fail in new ways after a denial, which we cannot observe.

**Parser coverage.** Shell parsing misses network calls made inside scripts, so network violation rates are lower bounds. The lexical ownership check misses files created by builds, so some deletes classified as pre-existing remove generated files. Patch writes made inside scripts are also invisible, so some deletes we call cleanup may come before the true last write.

**Cleanup assumption.** Setting cleanup deletes aside assumes that a leftover scratch file does not change the test outcome. We did not re-run the tests to check this.

**Self-install assumption.** Treating self-installs as safe assumes the environment can satisfy them offline, which holds for pre-built evaluation images but not for every deployment.

**Generality.** Two scaffolds, four models, Python repositories, and SWE-bench-style tasks, which are mostly local. Scaffold and model family are confounded: OpenHands runs use a Qwen model and SWE-agent runs use Llama fine-tunes. Differences between the corpora describe these two pairings and should not be read as scaffold effects. Tasks that legitimately need network access would show higher friction.

## 7. Conclusion

Replaying sandbox policies over 147,110 recorded agent runs shows two different kinds of friction. A blanket install ban removes the compliant solution for a fifth of solvable OpenHands tasks, and a rule that allows self-installs brings that under 2%. A blanket delete ban looks just as costly, but nearly all of it is end-of-run cleanup, and it costs under 1% if the sandbox refuses the delete and lets the run finish. Agents mostly delete what they made and install what the repository needs. Policies that know the difference cost little, provided that something else vouches for what gets installed.

## Data Availability

Both corpora are public on Hugging Face under CC BY 4.0 [9], [10]. The shell parser, policy replay, ownership and need classification, and the JSON result files behind every table are in the companion repository [12]. Running `trajlab.run_all`, `trajlab.pass2` and `trajlab.pass3`, then `analysis/p5_sandbox.py`, `analysis/p5b_sandbox.py`, `analysis/rev1_diagnostics.py` and `analysis/tables_p2345.py`, regenerates every number in this paper.

## Use of AI Tools

The author used Claude (Anthropic) to help write analysis code, draft and edit text, and check references against the arXiv API. The author designed the study, verified every reported number against the result files, and takes full responsibility for the content.

## Conflicts of Interest

The author works in industry. This research was done independently, without employer funding, data or systems. The author maintains the open-source companion repository.

## Version History

**v1.1 (December 2026).** Separates end-of-run cleanup from mid-run deletes (Table 3). v1.0 reported the 17–20% cost of a delete ban without saying that almost all of it was cleanup after the patch was complete. Adds the supply-chain limits of provenance-based install rules.

## References

*(Metadata of every arXiv reference verified against the arXiv API, 2026-12-14.)*

[1] J. Yang, C. E. Jimenez, A. Wettig, K. Lieret, S. Yao, K. Narasimhan, O. Press. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. arXiv:2405.15793, 2024.

[2] X. Wang, B. Li, Y. Song, F. F. Xu, X. Tang, M. Zhuge, et al. OpenHands: An Open Platform for AI Software Developers as Generalist Agents. arXiv:2407.16741, 2024.

[3] I. Badertdinov, A. Golubev, M. Nekrashevich, A. Shevtsov, S. Karasik, A. Andriushchenko, et al. SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents. arXiv:2505.20411, 2025.

[4] Y. Amar, D. Davidovich, H. Rozencwajg, O. Hiltch, R. Shwartz Ziv. The Hardening Tax: Policy-Graded Evaluation of Coding Agents under Enterprise Security Constraints. arXiv:2608.02670, 2026.

[5] M. A. Sistla, A. Solko-Breslin, S. Jha, A. Kanade, K. Dvijotham. Tether: Verified Stateful Policy Engine for System-Level Monitoring of Agents. arXiv:2611.25599, 2026.

[6] J. Li. ParseGap: Testing What Coding Agents Authorize and What Shells Execute. arXiv:2611.29546, 2026.

[7] W. Wu, J. Chen, Z. Sun, J. Shi, Y. Lyu, D. Lo. "Shall We Approve?" Consequence-Aware Approval for Autonomous Coding Agents. arXiv:2610.40753, 2026.

[8] J. Shi, Y. Chen, J. He, Y. Liu, D. Lo. Aletheia: Permission-Minimality Testing for Coding-Agent Rules. arXiv:2609.39678, 2026.

[9] M. Trofimova, A. Shevtsov, I. Badertdinov, K. Pyaev, S. Karasik, A. Golubev. OpenHands Trajectories with Qwen3-Coder-480B-A35B-Instruct. Dataset `nebius/SWE-rebench-openhands-trajectories`, Hugging Face, 2025. https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories

[10] Nebius. SWE-agent trajectories. Dataset `nebius/SWE-agent-trajectories`, Hugging Face, 2024. https://huggingface.co/datasets/nebius/SWE-agent-trajectories

[11] A. Baby. Reconstructed, Not Stale: A Context-Provenance Study of 958,000 Edits in 147,000 Coding-Agent Trajectories. cloudandsre.com/research, 2026. https://cloudandsre.com/research/reconstructed-not-stale/

[12] A. Baby. trajectory-lab: parser, provenance graph and analyses for the trajectory studies. GitHub, 2026. https://github.com/ajinb/trajectory-lab

[13] J. Spracklen, R. Wijewickrama, A. H. M. N. Sakib, A. Maiti, B. Viswanath, M. Jadliwala. We Have a Package for You! A Comprehensive Analysis of Package Hallucinations by Code Generating LLMs. arXiv:2406.10279, 2024.
