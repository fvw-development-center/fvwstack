# End-to-end verification

Unit tests and guards check parts. End-to-end verification runs the system as a user or operator would, with faults where recovery matters, and observes the result independently. Use it once the system is something people or agents run as a whole.

## Before running

Get the user's approval for each of these:

- **Candidate:** the exact revision or artifact under test, installed the way users get it.
- **Environment:** a disposable environment isolated from production: its own credentials, accounts, data and network targets. A temporary directory is not isolation when the system can reach real services, billing or shared state.
- **Scenario:** the input, the expected outcome, and how each will be observed.
- **Faults:** which faults are injected, where and when, and what makes the run stop early (cost, time, an effect outside the scenario).
- **Operator rules:** what the verifier may answer or do during the run. In a qualification run the verifier gives only the scenario's inputs and never intervenes.

## Running

- Observe outcomes independently of the system's own report: inspect the produced artifact, the target state or the records directly.
- Keep the evidence (logs, records, reports) outside commits and outside the disposable environment's teardown, and treat it as private when it contains prompts, credentials or customer data.
- Record anything you did during the run as an intervention.

## Reporting

Record each dimension as a status, not prose: at least **product** (did it deliver the expected outcome) and **recovery** (did injected faults recover as required), each **PASS**, **FAIL** or **INCONCLUSIVE**, plus **NOT EXERCISED** for a path the run never reached. A path not exercised is not a pass. Put explanations in the summary and findings, with references to the evidence.

## After

Turn each finding into an issue, then a fix with a guard, test or decision record. Re-run the same scenario on the fixed revision before calling it resolved. Clean up the environments and agents the run created, only with approval when cleanup deletes data, and keep the evidence.
