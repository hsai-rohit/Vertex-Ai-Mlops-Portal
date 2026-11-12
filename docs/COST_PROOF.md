# Cost proof: where the estimate's prices come from (Part 9d)

Rakesh's question: *"Where do the prices in the cost estimate come from, and can you prove them?"*

This page has three parts:
1. where every price lives in the code;
2. blanks to fill in from the Google Cloud pricing calculator;
3. one real run worked out by hand, which must give the same number as the portal.

Only the blanks marked `____` need filling. Everything else is copied from the code or from the portal.

---

## 1. The formula (unchanged since Part 2a/2c)

For each step of a run:

```
machine price per hour = vCPUs × price per vCPU-hour + memory GB × price per GB-hour
GPU price per hour     = number of GPUs × price per GPU-hour          (0 if no GPU)
disk price per hour    = boot disk GB × disk price per GB-hour
step cost              = (machine + GPU + disk price per hour) × step runtime in hours
```

For the whole run:

```
run cost = sum of all step costs + pipeline run fee
```

| What | Code |
|---|---|
| runtime seconds → hours | [backend/costs.py:64](../backend/costs.py#L64) `hours = duration_seconds / 3600` |
| machine price per hour | [backend/costs.py:33](../backend/costs.py#L33) `compute_cost_per_hour` |
| GPU price per hour | [backend/costs.py:40-43](../backend/costs.py#L40) `accelerator_cost_per_hour` |
| disk price per hour (falls back to the default disk) | [backend/costs.py:50-55](../backend/costs.py#L50) `storage_cost_per_hour` |
| adds the run fee once per run | [backend/costs.py:120-122](../backend/costs.py#L120) `estimate_run_cost` |
| prices come from `settings["pricing"]` (config.yaml) | [backend/costs.py:200](../backend/costs.py#L200) per-run cost route, [backend/run_sync.py:23](../backend/run_sync.py#L23) cost saved with each stored run (9c) |

Step runtimes come from Vertex AI (each step's start and end time). The machine type,
GPUs and boot disk come from each step's custom job ([backend/pipelines.py:145](../backend/pipelines.py#L145) `machine_spec_of`).

## 2. Where every price lives

All prices are in the `pricing:` section of `config.yaml`. The committed copy,
`config.example.yaml`, has the same numbers (checked 12 Nov 2026: the two `pricing`
sections are identical). The comment at
[config.example.yaml:24](../config.example.yaml#L24) says they were taken from the Vertex AI
pricing page (Mumbai) on 29 Oct 2026. They are on-demand list prices in USD.

| Config key | Value | Line | Used in |
|---|---|---|---|
| `pricing.currency` | `USD` | [config.example.yaml:26](../config.example.yaml#L26) | costs.py:126 |
| `pricing.pipeline_run_fee` | `0.03` per run | [config.example.yaml:29](../config.example.yaml#L29) | costs.py:120, 122 |
| `pricing.machine_types.e2-highmem-2` (**our steps**) | 2 vCPU × `0.0301`, 16 GB × `0.00404` | [config.example.yaml:31](../config.example.yaml#L31) | costs.py:30-33 |
| `pricing.machine_types.e2-standard-4` | 4 vCPU × `0.0301`, 16 GB × `0.00404` | [config.example.yaml:32](../config.example.yaml#L32) | costs.py:30-33 |
| `pricing.machine_types.n1-standard-4` | 4 vCPU × `0.0436`, 15 GB × `0.00585` | [config.example.yaml:33](../config.example.yaml#L33) | costs.py:30-33 |
| `pricing.accelerator_hour.NVIDIA_TESLA_T4` | `0.4715` per GPU-hour | [config.example.yaml:35](../config.example.yaml#L35) | costs.py:40 |
| `pricing.disk_gb_hour.pd-ssd` | `0.000321` per GB-hour | [config.example.yaml:37](../config.example.yaml#L37) | costs.py:52 |
| `pricing.default_disk` | `pd-ssd`, 100 GB | [config.example.yaml:38](../config.example.yaml#L38) | costs.py:50-51 |

Not part of this estimate: `prediction_pricing` ([config.example.yaml:45](../config.example.yaml#L45))
holds the prices for deployed endpoints (Module 5), which are different prices.

Our sample run uses only three keys: `e2-highmem-2`, `pd-ssd` (100 GB) and `pipeline_run_fee`.
It has no GPU.

## 3. Prices from the Google Cloud pricing calculator (fill in)

- Calculator: https://cloud.google.com/products/calculator
- Settings: Vertex AI, custom training, region **asia-south1 (Mumbai)**, on-demand price
  (no committed-use discount).
- Date checked: `____`
- Screenshot saved as: `____`

| Price | Calculator value (USD) | Portal's value | Same? |
|---|---|---|---|
| e2-highmem-2: price per vCPU-hour | `____` | 0.0301 | `____` |
| e2-highmem-2: price per GB-hour of memory | `____` | 0.00404 | `____` |
| *or*, if the calculator shows one price for the whole machine: e2-highmem-2 per hour | `____` | 2 × 0.0301 + 16 × 0.00404 = `____` | `____` |
| pd-ssd boot disk, per GB-month | `____` | n/a | n/a |
| pd-ssd per GB-hour (= per GB-month ÷ 730, the hours in Google's month) | `____` | 0.000321 | `____` |
| Vertex AI Pipelines run fee, per run | `____` | 0.03 | `____` |

## 4. One real run worked out by hand

The run is `sample-training-pipeline-20261028160109` (SUCCEEDED). Its inputs are copied
from the portal (Cost Analysis → Cost per step):

| Step | Machine | GPU | Boot disk | Runtime |
|---|---|---|---|---|
| load-data | e2-highmem-2 | none | pd-ssd, 100 GB | 732 s |
| train-model | e2-highmem-2 | none | pd-ssd, 100 GB | 112 s |
| save-model | e2-highmem-2 | none | pd-ssd, 100 GB | 153 s |

**Step A: prices per hour, using your calculator prices from section 3**

```
machine per hour = 2 × ____ (vCPU-hour) + 16 × ____ (GB-hour)   = ____
disk per hour    = 100 GB × ____ (GB-hour)                      = ____
step per hour    = machine per hour + disk per hour             = ____
```

**Step B: each step's cost = step per hour × runtime hours**

| Step | Runtime hours (seconds ÷ 3600) | × step per hour | = step cost |
|---|---|---|---|
| load-data | 732 ÷ 3600 = `____` | `____` | `____` |
| train-model | 112 ÷ 3600 = `____` | `____` | `____` |
| save-model | 153 ÷ 3600 = `____` | `____` | `____` |
| **sum of steps** | | | `____` |

**Step C: whole run**

```
run cost = sum of steps ____ + run fee ____ = ____
```

**Step D: compare with the portal**

The portal shows these numbers for this run (Cost Analysis, rounded to 4 decimals on screen):

| | Portal | By hand | Same? |
|---|---|---|---|
| Estimated cost (total) | $0.0735 | `____` | `____` |
| Compute (machine + run fee) | $0.0646 | `____` | `____` |
| Storage (boot disk) | $0.0089 | `____` | `____` |
| Accelerator | $0.0000 | 0 (no GPU) | yes |

If a calculator price differs from the one in config.yaml, the by-hand total will differ
from the portal too. The fix is to update `pricing:` in config.yaml (and the copy in
config.example.yaml), then delete `runs.db` and click Refresh, so the stored costs (9c)
are worked out again with the new prices.

## 5. Honest limits (good answers to panel questions)

- **List prices only.** Credits, discounts and taxes are not included. The exact billed
  cost comes from the BigQuery billing export (Approach 1, Part 2b), when it is set up.
- **Boot disk.** Vertex AI gives each step a 100 GB pd-ssd boot disk by default. The
  estimate counts it for the step's runtime.
- **Runtime.** The estimate uses each step's start-to-end time from Vertex AI. Google bills
  in small time steps, so small differences are expected.
- **Machine type.** Vertex picks e2-highmem-2 from the step's CPU and memory limits
  (2 CPU, 4G in `sample_pipeline.py`). We read the real machine type from each step's
  custom job instead of guessing it.
