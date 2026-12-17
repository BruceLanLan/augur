# The research loop from the command line (v15.1)

[中文](../RESEARCH_LOOP.md)

Before v15.1, theses, research questions and decisions could only be created on the dashboard's Thesis Journal page,
and prior guidance had no entry point at all, so `augur cycle` could never reach "ready" from the command line. Runs
did not record claim ids either, so `records citations report` and `records comments add claim …` could not check
the id they were given. v15.1 fixes both (ROADMAP item 56).

## One full round

```bash
augur watchlist add AAPL
augur earnings --backfill                 # calendar from SEC 8-K Item 2.02 filings (network)
augur workflow AAPL                       # saves an analysis run; the run carries claim ids
augur records thesis add AAPL "Services margin keeps expanding" \
      --catalyst "services growth" --risk regulation --falsify "services decline"
augur records questions add AAPL "Is services growth above 15%?"
augur records questions answer q_xxxxxxxx "Pending the call" --confidence low
augur records decisions record AAPL wait --reasoning "before earnings"
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9
augur cycle --days 60                     # AAPL: Readiness: ready
```

Then as before: `augur dossier AAPL` (before the call), `augur thesis-delta AAPL`, `augur scorecard AAPL` (after it).

## When `augur cycle` says ready

Only these count; theses, questions and decisions do not affect readiness (they feed `thesis-delta`, `scorecard`
and `dossier`):

| Condition | How to provide it |
|---|---|
| The ticker is on the watchlist | `augur watchlist add AAPL` |
| An earnings date inside `--days` | `augur earnings --backfill`; a cadence-estimated date may be more than 30 days out, use a longer `--days` |
| A saved analysis run (`fundamentals_snapshot`) | `augur workflow AAPL` |
| SEC/EDGAR evidence in the latest analysis run (`recent_filings`) | re-run `augur workflow AAPL` with SEC EDGAR reachable |
| A prior guidance record (`prior_guidance`) | `augur records guidance add …` |

(`augur guidance AAPL` is a different command: an opt-in LLM extraction of the management outlook from a
10-K/10-Q. It does not write guidance records.)

## New commands

All under `augur records`; the number of top-level commands is unchanged (39).

| Command | What it does |
|---|---|
| `records thesis add TICKER STATEMENT [--catalyst …] [--risk …] [--falsify …] [--run-id ID]` | Create a thesis; linked to the latest analysis run unless `--run-id` is given |
| `records thesis list [--ticker T] [--status active\|weakened\|refuted\|confirmed\|all]` | List theses |
| `records thesis status THESIS_ID STATUS [--reason …]` | Change status: `refuted` / `confirmed` close a thesis, `weakened`, or back to `active` |
| `records questions add TICKER QUESTION [--context …]` | Add a research question |
| `records questions answer QUESTION_ID ANSWER [--confidence high\|medium\|low] [--run-id ID]` | Answer it; records the latest analysis run unless `--run-id` is given |
| `records questions list [--ticker T] [--status open\|answered\|stale\|all]` | List questions |
| `records decisions record TICKER buy\|sell\|hold\|wait [--reasoning …] [--run-id ID …] [--thesis-id ID …]` | Record a decision; linked to the latest analysis run unless `--run-id` is given |
| `records guidance add TICKER --metric M --period P --low X --high Y [--source S] [--date YYYY-MM-DD]` | Record a management guidance range |
| `records guidance list TICKER` | List guidance |

The rules are the dashboard API's, from the same code (`augur.research_records`):

- ticker: `^\^?[A-Za-z0-9.\-]{1,15}$`, stored upper-case;
- decision action: `buy` / `sell` / `hold` / `wait` (any case);
- statement, question and reasoning up to 5000 characters; catalysts / risks / falsification conditions up to 50
  items of 500 characters;
- guidance `--low` must not exceed `--high`; dates are `YYYY-MM-DD`.

Exit codes follow [NO_DATA.md](../NO_DATA.md): invalid input, or a named thesis / question / run that does not
exist, exits 1 with the reason on stderr. Interface text follows `--lang` (Chinese by default); the validation
messages themselves are English.

Records go where the dashboard writes them: `<data dir>/thesis/theses.json`, `thesis/questions.json`,
`thesis/decisions.json`, `guidance/<TICKER>.json`, and every write adds an audit-log entry (`augur records audit`).
The dashboard reads these files on every request, so records created from the CLI show after a page refresh
(fixed in the v15.1 release review: the dashboard used to cache the journal and could save a stale copy over CLI records).

## Claim ids

`augur workflow` (and the `personas.analyze` skill) now records one claim per persona key finding (up to 3 per
persona), in a `claims` step of the run (a `claims` output for skill runs):

- `claim_id = cl_` + the first 12 hex digits of sha256(persona id + newline + finding text). The same persona
  saying the same thing in a later run keeps the id; zh and en runs have different text, so different ids.
- Personas do not record which evidence item each finding used, so `supports` is empty and `status` is `unknown`
  (the Claim schema's rule for claims without linked evidence). No evidence links are invented.
- Abstaining personas (fund not applicable) produce no claims.

`records citations report TICKER --claim-id …` and `records comments add claim …` check against these ids: an
id not in the saved runs exits 1. Runs saved before v15.1 carry no claim ids and are still accepted with a
"was not checked" note. `augur export` lists the claims in its Markdown report.

## Migration notes

- No RunBundle field changed; runs gain one step named `claims`. Old runs load as before.
- Scripts that read `step_results` and assume a fixed `fetch / analyze / consensus …` sequence will see the extra
  `claims` step.
- `/api/thesis/create`, `/api/questions/add` and `/api/decisions/record` keep their requests and responses; thesis
  and question text is now stripped, and a whitespace-only thesis or question returns 422 (it used to be stored).
- MCP has read-only thesis and decision resources (`augur://thesis/{id}`, `augur://decisions/{id}`) and no create
  tools; none were added in this version.
