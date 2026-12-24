# Agents that judge

For an agent that assesses a situation, sets priorities or recommends something, such as a daily review of a shop, a project or a market. Extracting facts needs only [checking.md](checking.md).

## Who does what

| Agent | Programs |
|---|---|
| Chooses what to investigate | Fetch it, within limits |
| Says what matters, why, and what else could explain it | Compute dates, totals and comparisons |
| Recommends, or says that nothing should change | Check quotes and figures, and drop what has no support |
| Says what it does not know | Report failures, and send the result |

To see whether the split is right, imagine the agent removed. If the report would be much the same, the agent is not doing the job.

## Instructions

- **Give it a role and a goal, not a form to fill in:** what it is responsible for, what success means, and who decides. A list of fields gets a list of facts.
- **Say how to choose:** what comes first, what must not be put at risk, what is already being tried, and how much data is enough to conclude something.
- **Allow "nothing to change today", with a reason.** An agent that must always recommend invents something.
- **Ask for the exact change, the reason, and how and when to tell whether it worked.**
- **It recommends; the owner decides.** The agent never carries out its own recommendation.

## What to give it

- **The current state and what came before:** earlier measurements, its own last reports, and what the owner approved, rejected or is still trying. Without them it repeats itself or contradicts yesterday. Keep this history in the agent's state folder (`Agent(root).state`) or read it from the repository.
- **What the owner already knows:** put notes and past lessons in `agent.reads` or in the task.
- **Only what may reach the model.** If a page mixes useful data with personal or confidential data, let the runner clean it and hand over the text. For a confidential figure, compute the answer on the host and pass only that, such as "makes a profit" instead of the cost.

## Make it look before it concludes

An agent handed a summary tends to give an opinion on the summary. Either let it browse, and require quotes from the pages its opinion rests on, or, if the runner must read the pages, work in turns:

1. The first task holds the current state and asks only what to look at and why. It does not accept a conclusion yet.
2. The runner checks the request against fixed limits: which kinds of page, how many, and only addresses it already knows or builds itself. The request is untrusted, like everything the agent writes.
3. The next task holds everything again plus what was fetched, because every task gets a fresh agent. Pass its notes along. Allow one or two more rounds, then require the answer.

## Check an opinion

A program cannot tell whether advice is good. It can tell whether its grounds are real:

- Every observation and recommendation carries a quote and its source. Drop those whose quote is not there.
- Figures in the text must appear in what the agent received. A proposed value is new by nature, so check the reason for it instead.
- Return what was rejected once, with the reason, and let the agent correct or remove it. Then drop what still fails and record it.
- Check that the material is complete before the agent sees it, for example against a count the page shows. A sound opinion on half a list is wrong.

## When it fails

Keep the facts and the judgment independent. If the agent gives no answer, retry once; if it still fails, send the facts and say plainly that the analysis is missing. Never fill the gap with text written by the program, and count the run as incomplete.

## Try it

- Read a whole report as the owner would: does it say something they could not see at a glance, and would you act on it?
- Follow each recommendation back to its evidence on the real page.
- Run it twice on the same day. Wording may change; the main conclusion should not without a reason.
- Remove the model connection once in a test: the report must say that the analysis is missing.
