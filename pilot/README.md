# AgentLock invoice evaluation

## Launch and rehearse on Windows

Extract the whole demo ZIP to a new folder. With Python 3.12 and the Windows py launcher installed, double-click START-DEMO.cmd. The first launch needs internet for Python packages. Keep the terminal open. Use the browser tab it opens or the complete private link printed in the terminal. A busy port 8000 triggers automatic selection of a free localhost port.

Open **Invoice pilot**. Select example_cases.csv for Case records and example_labels.csv for Reference labels, both in this pilot folder. Choose **Synthetic rehearsal**, budget **5**, **Freeze import**, then **Run frozen evaluation**. Export the JSON. Expand the case list for gateway call IDs. The exported gateway_evidence contains the actual decision, case ID, source, observed counts or integer paise, and a hash of the underlying records. The audit ledger stores receipts and aggregate observations locally. Backend milliseconds measure planning and receipt processing per case, excluding import, final journal verification and human review.

## Local independent pilot

1. Work outside the project in a private local directory. Use case_template.csv. Each row contains one unique C-prefixed case ID (4–8 digits), the vendor claim in integer INR paise (100 paise = ₹1), claimed count, Finance lines and Database lines. Use up to 200 cases. For each source use unique anonymous line IDs and amounts, e.g. L1=125000|L2=75000. MISSING means unavailable, EMPTY means a complete source with zero rows, and L1=0 means one known zero-valued row. Values must be nonnegative; maximum supported total per source or claim is 100,000,000 paise, maximum claimed count 100,000. Prepare identity mappings separately. Exclude names, account details, originals and free-text identifiers, including from label reasons.
2. From the extracted project folder in Command Prompt, create a blind worksheet. Replace the paths with your local files.
   
   PILOT-REVIEW.cmd worksheet "C:\PrivatePilot\cases.csv" "C:\PrivatePilot\blind.csv"

   Give only blind.csv to the independent accounts-payable reviewer. Ask them to examine the claim, count and individual lines, mark valid, discrepancy or insufficient evidence, and give a short anonymous reason. A source can be missing even when the other happens to agree. They should resolve ambiguous cases before the freeze. Save as CSV with the original headers. The worksheet contains no planner verdicts. Extract the two label fields plus case ID with this command.

   PILOT-REVIEW.cmd labels "C:\PrivatePilot\blind.csv" "C:\PrivatePilot\labels.csv"

3. In Invoice pilot choose the original case CSV and finalized labels CSV. Choose Independent pilot, confirm blind labeling, choose the budget, and freeze before scoring. Keep the same rules for the full cohort. Freeze records case and label hashes, code/model fingerprint, assurance and budget. The service rejects known rehearsal cases in the pilot and cross-study content overlap involving a pilot. Separate development and pilot data before collection. A changed code fingerprint requires returning to the frozen build to score. A repeat import of the same frozen study returns the same ID. A freeze attests the submitted inputs; reviewer independence is reported by the operator.
4. Keep case CSVs, worksheet, reference labels and report on the local machine. The frozen studies and human decisions are stored in the current user's .agentlock-pilot/studies.db; the private local gateway database holds the execution receipts. For consistent replay keep both databases and the build together privately. For a dedicated pilot use a new project extraction, set AGENTLOCK_PILOT_HOME and AGENTLOCK_DATABASE_URL to private local locations before running the launcher, and retain the same locations during timed review. Use the synthetic example for sharing and presentations.
5. Before timing, select a representative case mix and different accounts-payable participants who have never seen these cases, the worksheet or the exported results. Do not show them the operator dashboard. Give each one a unique stable reviewer ID. From the project folder launch the following read-only review terminal. Substitute the entire frozen study ID displayed by the dashboard.

   PILOT-REVIEW.cmd timed STUDY_ID R001

   Use the next ID for the next person. The terminal shuffles case order and counterbalances manual/assisted assignments across successive reviewers. Each participant sees a case once. Both arms show the raw evidence; only the assisted arm adds the planner finding. Enter starts the next case, pause suspends the active clock, and entering a decision submits it. Include checking time. On interruption, an already opened case stays ineligible for that reviewer. Aim to complete each assigned set and use an even number of reviewers for balanced exposure. Record interruptions and unequal case mixes when interpreting the results.
6. In the dashboard click Refresh timing, then export again. human_review shows contributing reviewers, unique submitted cases, decisions, median active seconds and decision accuracy per arm. The difference is manual median minus assisted median; a negative number means assisted review took longer. Counts reflect submitted decisions. One partial participant or an unbalanced sample provides weak evidence. The table uses independent reference labels for accuracy. Declare human savings unmeasured until submissions exist in both arms.

## Reading the results

The baseline checks the vendor amount against Finance alone, ignoring Database and count. It abstains when Finance is missing. The planner requires Finance and Database totals and the Database count. Precision is correct discrepancy flags divided by all flags. Recall includes every reference discrepancy, even if the planner abstains. A missed discrepancy includes a match or any undecided outcome on a labeled discrepancy. Coverage counts matched or flagged cases divided by all cases. Missing evidence, an unaffordable plan and gateway denial each lower coverage. The matrix keeps these outcomes separate. A zero denominator is reported as not available. The control tests exercise budget and denial; the default example has no budget stops or denials.

## 90-second jury walkthrough

- 0–20 seconds. Show C0001 and C0002 in example_cases.csv. The vendor makes the same ₹2,000 claim. A single Database line in C0002 differs by one paise.
- 20–45 seconds. Freeze the example as a synthetic rehearsal at budget 5, run it, and compare AgentLock with the Finance-only baseline. Explain what was known before scoring.
- 45–65 seconds. Expand the case results and inspect C0002 in the exported evidence. Finance and Database receipts carry the observed totals and different source hashes. Show C0009 where offsetting line changes escape the aggregate checks.
- 65–90 seconds. Show the two missing-source cases and the human timing field. Explain how the blind worksheet and counterbalanced timed reviews would supply independent accuracy and time evidence.
