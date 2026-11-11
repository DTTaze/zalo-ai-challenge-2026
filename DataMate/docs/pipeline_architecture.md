# DataMate pipeline architecture

This document describes the current implementation. The target changes and remaining acceptance work are tracked in [datamate-code-refactor-plan.md](datamate-code-refactor-plan.md).

## Data flow

```mermaid
flowchart LR
    A[Split questions, rulebook, calendar, shop files] --> B[DatasetSplit and BatchPipeline]
    B --> C[compile_business_bundle]
    C --> D[CSV, Excel, SQLite readers]
    D --> E[Common normalizer]
    E --> F[Bundle, manifest, cache]
    F --> G[BusinessStore and DuckDB]
    G --> H[Tool registry and query engine]
    B --> I[Tool agent or Python agent]
    H --> I
    I --> J[Verifier and submission sanitizer]
    J --> K[JSONL checkpoint and trace]
```

`src/app/pipeline.py` selects pending questions, compiles the required shops, creates a provider and solver through `DefaultBackendFactory`, runs workers, and appends predictions to the checkpoint. The selected `business_id` locates a shop directory and cache entry; it must not decide a business rule. Normal inference loads questions without `answers.jsonl`; references are read for scoring after workers finish. The explicit `--stratified` benchmark selection uses reference answer types before inference, without passing answers to the solver.

## Loading and normalization

`src/data/ingestion/` reads CSV, Excel, and SQLite. CSV and Excel readers retain source file, sheet, source row, original header position, and reasons for removed rows. The SQLite reader retains text identifiers and quotes table names when querying. `src/data/profiler.py` remains the compatible compiler entry point and reexports the CSV/Excel reader functions used by existing scripts.

Inference uses `common_normalizer.py` for every split. It records typed money columns, conservatively parsed quantities with source evidence, semantic alias candidates, order status and payment method profiles, table profiles, row and column lineage, and relationship candidates. The status and payment classifiers are shared with the legacy public export; unfamiliar labels remain unresolved in the profiles and source values are preserved. `revenue_clean` uses the status classifier and returns `unanswerable` when an unknown status could affect the selected orders. The explicit `normalization_mode="legacy_public_export"` keeps `schema_normalizer.py` available to regenerate the previously released public SQLite files; the export script is its caller. Each compile produces a pickle bundle and `meta.pkl`. Generic business transforms still need to replace the derived fields that exist only in the legacy public export.

Customer-name aliases include the source headers for customer, buyer, and named customer fields. The ambiguous `Đối tác` header is treated as a customer name only in sales, order, or invoice tables; elsewhere the profile records that its role is unverified. Conflicting headers remain separate candidates.

Customer-code aliases and relationship profiling recognize `Mã khách mua` on orders and `Mã khách lẻ/sỉ` in the customer catalog. The `biz_129` source data has a unique matching customer catalog key for all nonempty order customer codes. The profiler records this as a candidate relationship and leaves the join to an explicit query plan.

Generic status headers (`Trạng thái`, `Tình trạng`, `Xử lý`, `Status`) become order-status aliases only in sales, order, or invoice tables. Other tables retain an unverified role marker, and duplicate order-status headers remain conflicting candidates. The shared classifier treats the source label `Chờ giao` as in transit; the train rulebook counts such orders in revenue. Source values are preserved while the profile records known, unknown, and empty counts.

`debt_flow` uses that status classifier too: cancellation excludes the whole order, returns remain eligible for debt, and an unknown status on a contributing order produces `unanswerable` evidence. The shared payment classifier recognizes installment and credit purchases as debt orders and excludes COD from cumulative debt. The shared sales channel classifier excludes explicit marketplace orders from every debt mode. In period debt flows, an unresolved payment label on a potentially contributing order produces `unanswerable` evidence. A nonzero transaction without an order or payment key is also reported as `unanswerable` when it can affect the selected debt mode and period. A blank order date is filled only from a unique date within the same order and source file/sheet; payment dates remain separate events. An unresolved date that could change the result produces `unanswerable` evidence.

`revenue_clean(mode="rank")` ranks customers, items, or staff over the same valid order rows as revenue: whole cancelled and returned orders are removed, including returns recorded in another table with a differently named order key, while in-transit orders remain. It uses the same name and code identity implementation as `rank`; unknown order status remains `unanswerable`. The common manifest's order-status alias is used when `status_col` is omitted. The caller must choose the source amount column that represents rulebook revenue (line amount after line discount, before order discount). Numeric comparison modes reject ranking results.

For best-selling item questions, the caller supplies a quantity metric on a column already expressed in base units, or provides `metric.unit_conversion` mapping a raw quantity column and product/unit keys to conversion rules. With a lookup table, the mapping names the table, source and lookup product/unit columns, factor, and base unit. With product equations in the README, it uses `source="readme"` and source product/unit columns. Matching rules convert selected rows; rows already using a uniquely known base unit retain factor one. An unlisted product uses factor one only when the shop README explicitly says the conversion table lists only products with larger units. Missing, ambiguous, or conflicting rules yield `unanswerable` with source locations. `revenue_clean(mode="rank")` uses valid orders, omits service-fee rows, and returns `unanswerable` for invalid included quantities. A cancelled or returned order with a bad quantity does not affect the ranking. On train `biz_102` January 2025, a source smoke query used 366 explicit rule rows, 5,960 known base-unit rows, and 41 README-verified unlisted rows among 6,367 eligible item rows. On train `biz_130`, filtered item `Bia Tiger lon` ranked 7,282 base units from both the raw quantity plus README rules and the source `Số lượng quy đổi` column. These are tool smoke results, not graded-answer comparisons.

When a cafe README defines the `main + topping (price)` source format, item ranking can pass `topping_split` with its product, quantity, and amount columns. The shared `src/data/toppings.py` transform is used by both query-time ranking and the legacy public export. Ranking expands only selected valid orders, preserves the original line's total amount across main item and toppings, and reports a selected malformed source row as `unanswerable`. On public `dev_002`, all 84,146 source sales rows expanded to 85,241 rows, with 1,095 topping rows. For October 2025, all 5,325 expanded rows matched the existing public export on source row, item, item type, quantity, and line amount; the query-time rank used 75 composite rows after valid-order filtering. This is source reconciliation, not answer grading.

Period debt added sums each order's positive balance after payments made on its purchase date; an overpayment on one order cannot cancel another order's new debt. Repayment sums payments made after the purchase date. Validation of order totals, payment amounts, statuses, and payment labels is scoped to the selected debt mode so unrelated bad cells do not block a result. A blank amount on a contributing order or payment yields `unanswerable` evidence instead of silently disappearing from a sum.

Failed money parses retain source file, sheet, and row in the manifest. `aggregate`, `compare`, `ratio`, `balance`, `rank`, `revenue_clean`, and `debt_flow` check those addresses against the rows contributing to a money result and return `unanswerable` when an invalid value remains. Filters and cutoff dates can remove an invalid row from the calculation. Ranking checks all eligible groups before choosing the top K. For a joined money column, the query tools resolve the invalid lookup row to its join key and check whether that key contributes to the selected result.

Columns marked as a single-date snapshot in the manifest are checked against each query's as-of date. This applies to aggregate variants, comparisons, signed balances, and ranking as well as a single aggregate call.

The cache stamp includes the selected normalization mode's version, the schema version, and content digests for source files, rulebook, and calendar. A cache hit requires a matching stamp and the expected bundle files. `BusinessStore` materializes the bundle into DuckDB using a temporary file and atomic replacement, then exposes a catalog of physical columns, aliases, profiles, and candidate relationships. A candidate relationship is evidence for review; query joins still require a unique lookup key.

Query joins accept one key or an ordered list of up to three keys on each side. They preserve source row count, reject nonunique lookup tuples, and report matched and unmatched rows. Joined money-error provenance is scoped by the complete key tuple. A missing factor after joining a conversion table is still unresolved; the join does not assume factor one.

When querying a source fragment, negative quantity return rows can affect sibling fragments only when `combined_tables.source_tables` links them in the manifest. This prevents an unrelated table with the same column names and order IDs from changing revenue. Bundles predating source group manifests retain a compatibility lookup.

Period and part fragments are grouped by column names populated in the source. Column order and entirely empty extra source columns do not change the grouping; a column whose values fail parsing still counts as populated so its error provenance survives. Populated extra columns keep a fragment separate.

For shops that state product-specific unit equations in their README, the common compiler stores resolved rules and source line numbers in the manifest. `convert_units` can use these rules from product, unit, and quantity columns, or continue using an explicit factor column. Missing, conflicting, or incompatible rules produce `unanswerable` evidence.

`convert_units` also accepts `unit_conversion` with the same verified table or README mapping as item ranking. It sums only when selected rows share one base unit; mixed base units yield `unanswerable` and list those units. This lets callers use the conversion table directly without a lossy join or an assumed factor for unmatched base-unit rows.

Selected rows with an unparseable or missing quantity, or a missing or nonpositive factor, also produce `unanswerable` with source locations and raw values. Filters are applied before this check, so an unrelated bad row does not block a valid result.

The conversion tool rejects a quantity column already expressed in base units, including source headers `Số lượng lẻ`, `SL lẻ`, `SL (ĐV cơ bản)`, and `Quy ra ĐV lẻ` documented by train and public shops. Ranked item conversion uses the same guard.

The legacy `lot_inventory_as_of` tool reconstructs inventory from dated receipts and sales. When a lot has a returned quantity without a return date, it reports `missing_return_date` for an affected cutoff and identifies the lot in its evidence. It does not assign a date to that return.

The same tool now accepts explicit source table and column mappings for lot receipts and sales movements on the common bundle. Receipt, sale, and return dates and order status can come from a directly mapped column or a lookup table with a unique key to value mapping. Optional mappings add returns, SKU, expiry date, and unit cost. It checks dates and quantities used at the cutoff, unlinked movements and negative balances; unresolved source facts yield `unanswerable` evidence. The legacy mapping remains available for previously exported public bundles.

`phone_debt_as_of` also accepts mapped source contract and payment ledgers on the common bundle. A contract may provide its initial debt directly or as total price less the purchase-day down payment; payment events after the purchase date reduce that debt. Optional installment count, amount and due-day columns generate the schedule at the cutoff. Missing event keys, dates, amounts and conflicting contract values produce `unanswerable` evidence. Calls without mappings continue to use the legacy public export tables.

## Answering a question

The tool agent uses `src/domain/tools/registry.py` for names, descriptions, top level argument schemas, and handlers. The same registry generates the model facing guide and guided JSON tool enum through `src/agents/prompts/tool_decision.py`; `python -m scripts.generate_tools_reference` generates [tools_reference.md](tools_reference.md). `src/domain/tools/query_engine.py` loads tables and applies joins, filters, periods, metrics, and provenance. Handler modules cover discovery, inspection, calculation, ranking, time, debt, and revenue. `src/data/query_tools.py` preserves the old `execute_tool` and helper imports as a compatibility facade.

When a tool cannot represent the calculation, the tool agent calls the Python agent in `src/agents/agent.py`. Its code runs through `src/runtime/sandbox.py`. Both paths use `QuestionBudget` for one shared step, model request, and elapsed time limit. The pipeline reuses that budget across its transient retries. For Groq and local vLLM, an HTTP retry consumes another model request before it is sent; ChatGPT Web consumes one for each `chat_completion` call. `src/domain/verifier.py` checks the result, and `src/domain/sanitizer.py` enforces the submission record shape. Exhausting the budget yields `abstain`; the trace includes budget usage and call count.

`src/app/checkpoints.py` writes predictions and traces so a run can resume. Evaluation references are used by the post-run summary when present, and are not passed to the agent's shop bundle or prompts. For an offline competition run, configure a local model backend; ChatGPT Web and Groq are development backends.

Text grouping in `aggregate`, name ranking in `rank`, and customer grouping without customer codes in `debt_flow` preserve Vietnamese diacritics. Case, whitespace, and punctuation variants share an identity; an unaccented spelling joins an accented identity only if there is exactly one accented candidate. Exact and substring filters on name columns reject an ambiguous unaccented spelling instead of selecting multiple distinct names. Customer codes remain the primary identity where present; code, number, and status filters keep their existing normalization.

When ranking items or staff with an entity code column, rows without a code remain eligible. A missing code is attached to a uniquely matching coded name; otherwise it forms a name group. If the same name maps to multiple codes, ranking returns `unanswerable` with the candidate codes. Customer ranking follows the train rulebook: if a customer code column is present or identified by the common manifest, uncoded rows are excluded. A coded customer with no name remains eligible and is displayed by code.

`debt_flow` also applies that name identity to its `customer_filter`. A lookup name that maps to multiple customer codes is rejected as ambiguous, and a customer filter without an order customer column is rejected instead of being ignored.

## Current validation and remaining work

`aggregate.weighted_avg` computes quantity weighted receipt prices from explicitly mapped unit price and quantity columns. Receipt status filters must exclude cancelled receipts; selected rows with missing prices or nonpositive or missing quantities return `unanswerable` with row counts and source examples instead of silently changing the denominator.

- `python -m pytest -q` checks readers, normalization, tool queries, provider adapters, pipeline resume, budget behavior, and output contracts. Targeted tests live in `tests/test_profiler_ingestion.py`, `tests/test_query_tools.py`, `tests/test_question_budget.py`, and `tests/test_pipeline.py`.
- `python -m scripts.generate_tools_reference --check` verifies that the tool reference matches the registry.
- `python -m scripts.benchmark.audit_ingestion --output benchmarks/ingestion_audit.json` cold compiles all 30 train and 14 public shops in a temporary cache, checks row accounting and public normalization audit, confirms warm cache reuse, and builds each query catalog. The latest report has 44/44 shops passing, zero unaccounted source rows, and zero unresolved public normalization rows. Its timing totals cover compile and cache lookup separately; catalog build time is recorded per shop.
- The code refactor still requires generic business transforms and more source based checks for the common pipeline. Penalized Accuracy and Docker offline validation are deferred to the later benchmark and release stage.
