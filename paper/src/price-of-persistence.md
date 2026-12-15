---
title: "The Price of Persistence: Cost per Resolved Issue, the Failure Tax, and Value-Optimal Step Caps in 147,000 Coding-Agent Runs"
description: "Failed runs absorb 58–92% of coding-agent spend. Whether a step cap pays depends on when the agent resolves issues, and on what a fix is worth."
authors: ["Ajin Baby"]
pubDate: "2026-12-14"
version: "v1.1"
status: "preprint"
keywords: ["coding agents", "LLM inference cost", "prompt caching", "optimal stopping", "step limits", "agent economics", "SWE-bench", "FinOps"]
pdf: "/research/price-of-persistence.pdf"
code:
  url: "https://github.com/ajinb/trajectory-lab"
  label: "trajectory-lab"
  note: "Cost model, cap and restart simulations, and the result file behind every table."
---

## Abstract

Organizations now pay for coding agents by the token, but they decide whether to deploy them by the issue. This paper connects the two. We replay the token stream of 147,109 real runs from two public corpora: 67,074 OpenHands runs with one model and 80,035 SWE-agent runs with three. We price each step under a no-cache tariff and a prefix-cache tariff, and report what an agent costs per *resolved* issue rather than per run. Four results follow. **First, most of the money buys failure.** Unresolved runs absorb 58% of OpenHands spend and 92% of SWE-agent spend, and an unresolved SWE-agent run costs 2.3 times a resolved one. **Second, prefix caching cuts the bill by 81–85%**, which moves the break-even value of a resolved issue from $12.57 to $1.94 (OpenHands) and from $5.64 to $1.05 (SWE-agent) at an illustrative $3 per million input tokens. **Third, whether a step cap pays depends on *when* an agent resolves issues, not on how long its runs are.** OpenHands resolves almost nothing before step 30, so every cap below 80 steps destroys value. SWE-agent reaches 39% of its successes within ten steps. A 15-step cap keeps 70% of its resolutions at 38% of its cost and halves the break-even value to $0.57. **Fourth, cap-and-restart can beat continuation.** For SWE-agent, capping at 20 steps and allowing a second attempt when the first ends without a patch matches the uncapped resolve rate at 29% lower cost. For OpenHands no restart policy comes close. The value-optimal cap is a function of the ratio between what a fix is worth and what a token costs. We give the curve for both scaffolds, and a procedure any team can run on its own traces.

**Keywords:** coding agents, LLM inference cost, prompt caching, optimal stopping, step limits, agent economics, SWE-bench, FinOps.

---

## 1. Introduction

Every agent framework ships with a step limit. OpenHands runs stop at 100 actions in the corpus studied here. SWE-agent runs in its corpus go past 1,000. The number is usually chosen to keep a benchmark run affordable. It is rarely chosen from the economics of the task: what a resolved issue is worth, what a step costs, and how the chance of resolution changes as a run gets longer.

Recent work has made the cost side precise. TurnCost shows that coding-agent cost is driven by the number of turns more than by observation size, and that 98.6% of input tokens are served from a prefix cache in the traces it studies [5]. *Token Reduction Is Not Cost Reduction* shows that compressing tool output can raise the billed cost once caching is accounted for [6]. *The Physical Cost of Context* makes the same point at the level of prefill work and energy [7]. On the stopping side, *Continue or Restart?* finds, over 147,002 traces from two public corpora, that learned early-stopping monitors barely discriminate between attempts on the same task, and that uninterrupted continuation beats restart policies in 216 of 224 configurations [8]. *Termination Lag* shows that successful agents often reach a correct patch well before they stop [9]. Fail-Fast/Restart-Smart and StopLoss train monitors that abort unpromising runs [10], [11], and BAGEN asks whether agents can estimate their own remaining budget [12].

None of these prices the task. Whether stopping early is a good idea depends on what is lost by stopping, which is the value of the resolutions forgone, against what is saved. That ratio differs by organization. A platform team using an agent for bulk dependency bumps values a fix differently from an on-call engineer using one on a production bug. This paper makes the value explicit and asks three questions of two large public corpora of real runs:

- **RQ1.** What does a coding agent cost per resolved issue, and how much of the spend goes to runs that resolve nothing?
- **RQ2.** How does the chance of resolution depend on run length, and what does a step cap do to cost and resolve rate?
- **RQ3.** For a given task value, which cap maximizes net value, and when does capping and restarting beat letting a run continue?

The contribution is a measurement and a procedure. The measurement is the cost, failure-tax and cap curves for two scaffolds that differ in exactly the property that matters, the timing of resolution. The procedure takes a team's own traces and a value per resolved issue and returns a cap. It needs no model in the loop.

## 2. Data

Both corpora are public on Hugging Face under CC BY 4.0. **OpenHands** (`nebius/SWE-rebench-openhands-trajectories`) holds 67,074 runs of OpenHands v0.54 [2] driven by Qwen3-Coder-480B on 6,306 SWE-rebench instances [3], [13]. **SWE-agent** (`nebius/SWE-agent-trajectories`) holds 80,036 runs of SWE-agent [1] driven by fine-tuned Llama-family models on 3,591 instances [14]. One SWE-agent run could not be parsed and is dropped. Each run carries a binary label: whether the final patch passed the instance's tests. We call that *resolved*. We call a run *submitted* when it ended with a patch rather than by exhausting its budget or failing.

The two corpora are not a controlled comparison: they differ in scaffold, model and task pool. We compare them descriptively and draw every within-corpus conclusion from that corpus alone. Where we name a scaffold below, we mean the scaffold together with the models that ran in it. The same corpora and parser underlie a companion study of context provenance [4].

## 3. Cost Model

Neither corpus records billed tokens, so we reconstruct them from the messages. At step *t* the model reads the whole conversation so far, *I*<sub>t</sub> input tokens, and writes *O*<sub>t</sub> output tokens. Token counts are estimated as characters divided by four, the conventional rule for English text and code. Prices are expressed in units of the input-token price *p*:

- **No cache.** cost<sub>t</sub> = *p*·*I*<sub>t</sub> + 5*p*·*O*<sub>t</sub>.
- **Prefix cache.** The prefix sent at step *t*−1 (its input plus its output) is read from cache at 0.1*p*. The new suffix is written to cache at 1.25*p*. Output is 5*p*.

The output multiple of 5, cache-read multiple of 0.1 and cache-write multiple of 1.25 mirror common published price ratios for hosted frontier models. Every conclusion below is a statement about ratios. To make the tables readable we display dollars at an illustrative anchor of *p* = $3 per million input tokens. At any other price, multiply every dollar figure by the ratio of prices.

**Cost per resolved issue** is total spend divided by the number of resolved runs. It is the break-even value of a fix. **Failure tax** is the share of spend that went to unresolved runs.

## 4. Results

### 4.1 RQ1: What an agent costs, and who pays for failure

**Table 1. Spend per run and per resolved issue.**

{{p3_t1}}

The OpenHands runs are long and heavy: a mean of 1.94 million input tokens per run, because a median run of 61 actions re-sends a growing context at every step. Prefix caching is therefore the single largest cost lever in both corpora, cutting the bill by 85% and 81%. At the display anchor it moves the cost of a resolved OpenHands issue from $12.57 to $1.94.

The failure tax is the more striking number. **Ninety-two percent of SWE-agent spend goes to runs that resolve nothing.** In OpenHands the figure is 58%, because its resolve rate is higher. Failure is also more expensive per run, as Table 2 shows.

**Table 2. Resolved versus unresolved runs (prefix cache).**

{{p3_t1b}}

An unresolved SWE-agent run costs 2.3 times a resolved one, and the most expensive tenth of runs takes 34% of all spend. Failing runs do not fail fast. They fail long. This is the economic signature of the looping behavior that earlier trajectory studies describe qualitatively [15], [16].

### 4.2 RQ2: When resolution happens

The value of a step cap depends on the resolution hazard: the chance that a run of a given length ends in a fix. Table 3 bins runs by their length.

**Table 3. Resolve and submit rate by run length.** Bins with fewer than 50 runs are omitted.

{{p3_t2}}

The two scaffolds have opposite shapes. **OpenHands runs almost never finish early.** Only 0.3% of runs end before step 31, and those few resolve at 66%. Resolution peaks for runs of 31–40 steps (67.5%) and declines steadily. Runs that reach 81–100 steps still resolve 27% of the time, although many of them are cut by the 100-step limit (submit rate 57.5%). **SWE-agent resolves early or not at all.** A quarter of runs end within ten steps and resolve 25.4% of the time. Past step 30 the resolve rate falls below 5% and stays there, out to runs of more than 150 steps.

### 4.3 What a cap does

A cap at *c* steps truncates every run longer than *c*. The truncated run pays for its first *c* steps and resolves nothing. A run that ends by itself within *c* steps keeps its outcome. Table 4 shows the effect under the prefix-cache tariff.

**Table 4. Resolve rate and cost under a step cap (prefix cache, $3/Mtok anchor).** For OpenHands, 100 is the corpus's own limit, so the cap-100 row is the uncapped baseline.

{{p3_t3}}

For OpenHands a cap is pure loss until it reaches the corpus limit. A 50-step cap cuts mean cost by 38% but resolve rate by 65%, so cost per resolved issue rises from $1.94 to $3.50. For SWE-agent the picture inverts. **A 15-step cap keeps 70% of resolutions (11.7% against 16.7%) at 38% of the cost ($0.067 against $0.176), and cost per resolved issue falls from $1.05 to $0.57.** The SWE-agent resolutions lost to the cap are real, but each one cost far more than an early one.

### 4.4 RQ3: The value-optimal cap

Let *V* be the value of a resolved issue. The net value of running the agent with cap *c* is *V*·*r*(*c*) − *C*(*c*), where *r* is the resolve rate and *C* the mean cost per run. Table 5 reports the cap that maximizes it, on a grid of caps from 5 steps to the longest run, for task values from zero to $30.

**Table 5. Value-optimal cap by task value (prefix cache, $3/Mtok anchor).** A best cap of 5 with a negative net value means that no cap breaks even and the right decision is not to run the agent.

{{p3_t4}}

Three regimes appear. **Below break-even**, no cap makes the agent pay and the best policy is to abstain. Break-even is $1.94 per fix for uncapped OpenHands, and $0.57 for SWE-agent with the right cap. **In a middle band**, roughly $0.90 to $9 for SWE-agent, a cap of 20 to 90 steps beats running uncapped. At $0.90 the cap turns a loss of $0.026 per run into a gain of $0.042. **Above it**, the cap stops mattering. At $30 per fix the best SWE-agent cap is effectively unlimited and its advantage over uncapped is under a tenth of a cent. OpenHands has no middle band: its only sensible caps are zero and its full limit.

Because the model is linear in price, the dollar values in Table 5 really stand for the *ratio* of task value to input-token price. A $30 fix at $3 per million tokens is the same decision as a $300 fix at $30 per million. That is why caps matter in practice for expensive models on low-value bulk work, such as automated dependency upgrades or lint-rule migrations across hundreds of repositories, and rarely for a high-value one-off fix.

### 4.5 Restart versus continuation

A cap need not end the attempt on a task. The agent can start over with a fresh context. We simulate cap-and-restart policies by resampling real runs. For each instance with at least five runs (6,148 OpenHands and 3,339 SWE-agent instances), an attempt draws a run at random from that instance's pool. It pays for the first *c* steps of that run. If the run submitted a patch within *c* steps, the sequence stops with that run's outcome. Otherwise a new attempt is drawn, up to *k* attempts. Each instance is simulated four times, and rates are averaged over instances, so they are instance-weighted. With about 13,000 to 25,000 simulated sequences per policy, the Monte Carlo standard error of a resolve rate is about 0.3 percentage points.

The weighting matters for SWE-agent. Its uncapped resolve rate is 16.7% in Table 1 and 10.5% in Table 7, and Table 6 shows why. Both columns use the same runs, from instances with at least five runs.

**Table 6. The same runs, weighted by run and by instance.** The last two columns give the mean resolve rate per instance, with the number of instances in parentheses.

{{p3_weighting}}

The five-run filter is not the cause: the run-weighted rate on the filtered sample is 16.9%. The cause is that the SWE-agent corpus holds more runs for the instances its agents can solve. Instances with more than 20 runs resolve 26.5% of the time on average, against 3.4% for the rest, so counting each instance once lowers the average to 10.3%. The simulated 10.5% matches that within Monte Carlo error. OpenHands has no such imbalance. Its uncapped rate in Table 7 (45.7%) is a little below the 47.6% here for a different reason: the simulation credits a resolution only when the run ended by submitting a patch, and some OpenHands runs resolved the issue but stopped at the step limit. The comparisons in Table 7 are unaffected, because every policy is simulated on the same instances with the same weights.

**Table 7. Cap-and-restart policies (prefix cache, $3/Mtok anchor).**

{{p3_t5}}

For SWE-agent, **capping at 20 steps and allowing a second attempt resolves 10.8% of instances at $0.135, against 10.5% at $0.191 uncapped.** The resolve rates are within Monte Carlo error of each other, and the cost is 29% lower. A third attempt raises the resolve rate to 11.2%, still below the uncapped cost. For OpenHands every capped policy loses. A 75-step cap with three attempts costs 36% more than continuation for a slightly lower resolve rate, and shorter caps collapse because no run finishes in time.

This differs from *Continue or Restart?* [8], which found continuation better in 216 of 224 configurations over what appear to be the same two corpora. The policies differ in two ways that matter. Their caps are measured in tokens and their restarts are triggered by a learned or random stop. Ours are measured in steps and restart only when an attempt ends without submitting a patch. The SWE-agent hazard in Table 3 explains why our restart works: a SWE-agent run still going at step 20 has a low and flat chance of resolving, while a fresh attempt has the high early hazard of a new run. The two results agree on the underlying lesson. Restarting helps only when long runs are nearly hopeless and fresh runs are not. That is a measurable property of a scaffold and model, not a general law.

## 5. Discussion

**Price the fix, not the token.** Dashboards that report tokens per run or cost per run hide the failure tax. Cost per resolved issue is the number a budget owner can compare with the cost of a human fix. It moves by a factor of six depending on whether prefix caching is on, so it should always be reported with the caching regime.

**Measure the hazard before choosing a cap.** The same 30-step cap is close to optimal for one scaffold in Table 4 and fatal for the other. The resolution hazard by run length can be read from any team's own logs with a pass label and a step count, and it should be read before a cap is set.

**Caps belong to the task, not the framework.** Because the optimal cap depends on the value-to-price ratio, one framework-wide default cannot be right for both a bulk migration and a production incident. The cap should travel with the task. It can be set from the task's value class and the model's price, and revised when either changes.

**Fail long, not fast.** The most expensive runs are the failures. Early-stopping monitors attack this directly, but the evidence that they can tell a doomed attempt from a slow successful one on the same task is weak [8]. A step cap set from the hazard curve needs no monitor and captures much of the same saving where the hazard is front-loaded.

## 6. Threats to Validity

**Token estimates.** Tokens are estimated from characters, not from a tokenizer, and neither corpus records the billed counts. The characters-per-token ratio for code varies by tokenizer, which scales costs but changes no ratio between policies.

**Idealized caching.** The prefix-cache tariff assumes every prefix is still cached at the next step. Real caches expire and evict [7], [17], so the 81–85% saving is an upper bound. The same idealization probably understates what a cap saves. When a cached prefix is lost, the next step pays full price for everything before it, and that costs most late in a long run, which is the part a cap removes.

**Counterfactual truncation.** A capped run is assumed to resolve nothing. An agent that knows its budget might behave differently, for example by submitting earlier [12]. This makes Table 4 conservative for caps that an agent is told about.

**Restart independence.** The restart simulation draws attempts independently from a pool of real runs on the same instance. This assumes a restarted agent samples a new trajectory, as the repeated runs in these corpora did. An agent run deterministically, at temperature zero, could repeat its first attempt and gain nothing from a restart. A real restart might reuse what the first attempt learned, which would favor restart.

**Generality.** Two scaffolds, four models, and Python repositories. Scaffold and model family are confounded: OpenHands runs use a Qwen model and SWE-agent runs use Llama fine-tunes. Differences between the corpora describe these two pairings and should not be read as scaffold effects. The procedure transfers, but the curves do not.

## 7. Conclusion

In two large public corpora, most of the money spent on coding agents buys failure. Prefix caching is the largest single saving. Whether a step cap helps depends on when the scaffold resolves issues and on what a fix is worth. For the scaffold that resolves early, a short cap or a cap with a restart cuts cost by a third or more at little or no loss of resolutions. For the scaffold that resolves late, any cap destroys value. Teams should measure their own resolution hazard, price the fix, and set the cap per task.

## Data Availability

Both corpora are public on Hugging Face under CC BY 4.0 [13], [14]. The parser, the cost model, the cap and restart simulations, and the JSON result file behind every table are in the companion repository [18]. Running `trajlab.run_all`, then `analysis/p3_economics.py`, `analysis/rev1_diagnostics.py` (which also needs `trajlab.pass3`) and `analysis/tables_p2345.py`, regenerates every number in this paper. The restart simulation uses a fixed random seed.

## Use of AI Tools

The author used Claude (Anthropic) to help write analysis code, draft and edit text, and check references against the arXiv API. The author designed the study, verified every reported number against the result files, and takes full responsibility for the content.

## Conflicts of Interest

The author works in industry. This research was done independently, without employer funding, data or systems. The author maintains the open-source companion repository.

## Version History

**v1.1 (December 2026).** Adds Table 6, which reconciles the run-weighted and instance-weighted resolve rates. Corrects the abstract: SWE-agent reaches 39% of its successes within ten steps, not a quarter.

## References

*(Metadata of every arXiv reference verified against the arXiv API, 2026-12-14.)*

[1] J. Yang, C. E. Jimenez, A. Wettig, K. Lieret, S. Yao, K. Narasimhan, O. Press. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. arXiv:2405.15793, 2024.

[2] X. Wang, B. Li, Y. Song, F. F. Xu, X. Tang, M. Zhuge, et al. OpenHands: An Open Platform for AI Software Developers as Generalist Agents. arXiv:2407.16741, 2024.

[3] I. Badertdinov, A. Golubev, M. Nekrashevich, A. Shevtsov, S. Karasik, A. Andriushchenko, et al. SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents. arXiv:2505.20411, 2025.

[4] A. Baby. Reconstructed, Not Stale: A Context-Provenance Study of 958,000 Edits in 147,000 Coding-Agent Trajectories. cloudandsre.com/research, 2026. https://cloudandsre.com/research/reconstructed-not-stale/

[5] P. Kumar, R. K. Pandey. TurnCost: Turns, Not Observations: Cache-Aware Loop Engineering for Coding Agents. arXiv:2610.15093, 2026.

[6] S. Weinberger, A. Hozez. Token Reduction Is Not Cost Reduction. arXiv:2607.12161, 2026.

[7] Z. Yu, Y. Ma, H. Yu, B. Yuan, X. Lin, H. Zhang. The Physical Cost of Context: Quality-Constrained Resource Accounting for Coding Agents. arXiv:2610.34763, 2026.

[8] S. Srinivasan, L. Li, T. Menzies, W. Assunção. Continue or Restart? The Limits of Early Failure Prediction in Coding Agents. arXiv:2610.35971, 2026.

[9] M. Cim, B. Topcu, M. T. Kandemir. Termination Lag: Coding Agents Solve Early but Stop Late. arXiv:2611.14960, 2026.

[10] C. Wang, Y. Lyu, J. He, Z. Yang, C. Zhong, Y. Harel, D. Lo. Fail-Fast, Restart-Smart: Early Failure Prediction and Restart for SWE Agentic Tasks. arXiv:2608.03222, 2026.

[11] J. Liang, X. Ma, D. Jiang, Y. Zhang, P. Nie, W. Chen. StopLoss: Teaching Agents to Predict Failure and Stop Early. arXiv:2610.25525, 2026.

[12] Y. Lin, Z. Wang, M. Liu, Y. Shan, L. Bai, J. Zhang, et al. BAGEN: Are LLM Agents Budget-Aware? arXiv:2606.00198, 2026.

[13] M. Trofimova, A. Shevtsov, I. Badertdinov, K. Pyaev, S. Karasik, A. Golubev. OpenHands Trajectories with Qwen3-Coder-480B-A35B-Instruct. Dataset `nebius/SWE-rebench-openhands-trajectories`, Hugging Face, 2025. https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories

[14] Nebius. SWE-agent trajectories. Dataset `nebius/SWE-agent-trajectories`, Hugging Face, 2024. https://huggingface.co/datasets/nebius/SWE-agent-trajectories

[15] O. Majgaonkar, Z. Fei, X. Li, F. Sarro, H. Ye. Understanding Code Agent Behaviour: An Empirical Study of Success and Failure Trajectories. arXiv:2511.00197, 2025.

[16] R. Shu, C. Y. Chong, X. Zhou, Y. Peng, Z. Wu, X. Han. What Resolve Rate Hides: Trajectory Structure Diagnostics for Coding Agents. arXiv:2607.06184, 2026.

[17] A. Malvankar, P. Castro. Residency Is Not Enough: Where Agent Prompts Lose the Prefix Cache, and What the Serving Layer Can Recover. arXiv:2612.11419, 2026.

[18] A. Baby. trajectory-lab: parser, provenance graph and analyses for the trajectory studies. GitHub, 2026. https://github.com/ajinb/trajectory-lab
