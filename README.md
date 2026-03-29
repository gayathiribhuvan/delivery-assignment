# Delivery Assignment System

Assigns delivery tasks across 3 agents, keeping high-priority deliveries first and workloads as balanced as possible.

---

## The Problem

Each delivery has a location, a distance from the warehouse and a priority (High, Medium, or Low). The goal is to split all deliveries across 3 agents so that:

1. High-priority deliveries are handled before Medium or Low ones
2. No single agent ends up with significantly more work than the others

These two goals occasionally conflict. If all the High-priority deliveries happen to be long-distance, one agent could get disproportionately loaded just from those. The algorithm manages this tension.

**Why not check every possible assignment?**
With 33 deliveries and 3 agents there are 3^33 possible assignments — roughly 5.5 trillion. That's not feasible to check. The underlying problem (multi-way number partitioning) is NP-hard, meaning no efficient exact algorithm exists for all cases.

**Why not use an ILP solver?**
Integer Linear Programming can find the exact optimum but requires an external solver and slows down badly as input grows. For a dispatch system that needs to be fast and dependency-light, that's not practical.

**Why greedy?**
The LPT (Longest Processing Time) greedy heuristic is well-studied, runs in O(n log n), and stays within 4/3 of the theoretical optimum in the worst case. It's fast enough to run repeatedly and simple enough to reason about when something goes wrong.

---

## Algorithm

**Step 1 — Encode priority**

Priorities are mapped to numbers so they can be sorted:

```
High   -> 3
Medium -> 2
Low    -> 1
```

**Step 2 — Sort**

Deliveries are sorted by priority descending, then by distance descending within each priority group, then by location ID as a tiebreaker.

Sorting by distance descending within each priority group is the LPT part. Feeding heavier tasks into the greedy loop first reduces the worst-case imbalance.

**Step 3 — Greedy assignment**

Go through the sorted list one delivery at a time. Each delivery goes to whichever agent currently has the lowest total workload. That's the entire core algorithm.

The priority hard constraint is satisfied structurally here — because all High deliveries sit at the top of the sorted list, every High delivery is assigned before any Medium or Low delivery is even considered.

---

## Priority: hard vs soft

**Hard constraint** applies at assignment time. The sort order guarantees all High deliveries are assigned first. This is not a preference or a best-effort — it is structural and cannot be violated without changing the sort.

**Soft constraint** applies at execution time, after assignment. Once an agent has their list of deliveries, the order in which they physically do them is not enforced here. In practice, an agent should work through their High tasks before starting Medium ones, but that requires knowing estimated travel times and agent schedules — a scheduling problem that sits on top of this assignment problem. It's a natural extension but out of scope for this implementation.

---

## Metrics

Three numbers are reported for each assignment:

**Total distance per agent** — the raw workload each agent carries. This is the primary thing you're trying to balance.

**Max difference** — the gap between the busiest and least busy agent. Zero means perfect balance. This is the most direct measure of how well the algorithm did.

**Standard deviation** — captures how spread out the workloads are across all three agents, not just the extremes. Useful when you have more than two agents and want to know if one is in the middle pulling more than their share.

---

## Baseline comparison

Random assignment (1000 runs) is included as a reference point. Without it, saying "max difference of 8" means nothing. Knowing that random assignment gives ~340 on average makes the greedy result meaningful.

On this dataset:

| method               | max diff | std dev |
|----------------------|----------|---------|
| random (1000 run avg)| ~340     | ~178    |
| greedy LPT           | 8        | 4.00    |

The greedy result is roughly 97% better than random on max difference.

---

## Dynamic insertion

When a new delivery arrives after agents have already started working, rerunning the full algorithm is not appropriate — it would reassign deliveries that are already in progress. Instead, the new delivery goes to whoever has the least workload at that moment. This is O(1) and leaves all existing assignments untouched.

The tradeoff: if many new deliveries keep arriving this way, the balance will gradually drift. A reasonable fix is to re-optimize unstarted deliveries every N insertions, but that is an extension for later.

---

## Edge cases

| situation | how it's handled |
|-----------|-----------------|
| Missing location ID | Row skipped at load time, logged |
| Negative distance | Row skipped at load time, logged |
| Invalid priority string | Row skipped at load time, logged |
| Zero-distance delivery (L031) | Assigned normally, adds 0 to workload |
| Large outlier (L032 = 130) | Gets assigned first due to LPT sort, balance minimized around it |
| All equal distances | Greedy naturally gives each agent the same total |
| Fewer deliveries than agents | Some agents stay idle, no crash |
| Same priority and same distance | Location ID used as tiebreaker, output is deterministic |
| Skewed priority distribution | Sort order holds regardless of how many are High vs Low |

---

## Files

| file | what it is |
|------|-----------|
| `deliveries.csv` | Input — 33 deliveries with location, distance, priority |
| `optimizer.py` | Source code |
| `assignment_output.csv` | Output — each delivery with its assigned agent |
| `README.md` | This file |

---

## Running

```
python optimizer.py
```

Python 3.10 or higher. No external libraries.

---

## Possible extensions

- Generate a per-agent execution order sorted by priority and estimated travel time
- Add a max workload cap per agent to model shift length limits
- Trigger a re-optimization pass on unstarted deliveries after N dynamic insertions
- Replace greedy with simulated annealing for harder inputs where the gap doesn't close easily
