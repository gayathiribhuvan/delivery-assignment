import csv
import random
import statistics
import copy

priority_map = {"High": 3, "Medium": 2, "Low": 1}
num_agents = 3

def load_deliveries(filepath):
    deliveries = []
    skipped = []

    with open(filepath, newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, start=2):
            loc = row.get("Location_ID", "").strip()
            dist_raw = row.get("Distance", "").strip()
            pri = row.get("Priority", "").strip()

            if not loc:
                skipped.append(f"row {i}: no location id")
                continue

            try:
                dist = float(dist_raw)
                if dist < 0:
                    skipped.append(f"row {i} ({loc}): negative distance")
                    continue
            except ValueError:
                skipped.append(f"row {i} ({loc}): bad distance value '{dist_raw}'")
                continue

            if pri not in priority_map:
                skipped.append(f"row {i} ({loc}): unrecognized priority '{pri}'")
                continue

            deliveries.append({
                "location_id": loc,
                "distance": dist,
                "priority": pri,
                "priority_score": priority_map[pri],
            })

    if skipped:
        print("Skipped during load:")
        for s in skipped:
            print(f"  {s}")

    print(f"Loaded {len(deliveries)} deliveries")
    return deliveries


def sort_deliveries(deliveries):
    # Primary sort: priority (High first).
    # Secondary sort: distance descending within each priority group.
    # This is the LPT heuristic — larger tasks assigned earlier
    # gives the greedy step a better shot at balanced distribution.
    # Location ID breaks ties so output stays consistent across runs.
    return sorted(
        deliveries,
        key=lambda d: (-d["priority_score"], -d["distance"], d["location_id"])
    )


def greedy_assign(deliveries, n_agents=num_agents):
    if len(deliveries) < n_agents:
        print(f"Only {len(deliveries)} deliveries for {n_agents} agents — some will sit idle")

    agents = {i: {"workload": 0.0, "deliveries": []} for i in range(n_agents)}

    for delivery in deliveries:
        # always hand the next task to whoever has done the least so far
        target = min(agents, key=lambda a: agents[a]["workload"])
        agents[target]["deliveries"].append(delivery)
        agents[target]["workload"] += delivery["distance"]

    return agents


def compute_metrics(agents, label=""):
    loads = [agents[a]["workload"] for a in agents]
    mean = sum(loads) / len(loads)
    std = statistics.stdev(loads) if len(loads) > 1 else 0.0
    return {
        "label": label,
        "loads": loads,
        "max_diff": max(loads) - min(loads),
        "std_dev": std,
        "mean": mean,
    }


def print_metrics(m):
    print(f"\n{m['label']}")
    for i, load in enumerate(m["loads"]):
        print(f"  Agent {i + 1}: {load:.1f}")
    print(f"  max difference : {m['max_diff']:.1f}")
    print(f"  std deviation  : {m['std_dev']:.2f}")


def random_baseline(deliveries, n_agents=num_agents, n_runs=1000):
    diffs = []
    stds = []
    for _ in range(n_runs):
        loads = {i: 0.0 for i in range(n_agents)}
        for d in deliveries:
            loads[random.randint(0, n_agents - 1)] += d["distance"]
        vals = list(loads.values())
        diffs.append(max(vals) - min(vals))
        stds.append(statistics.stdev(vals))
    return {
        "avg_diff": sum(diffs) / n_runs,
        "avg_std": sum(stds) / n_runs,
    }


def print_comparison(baseline, greedy_m):
    print("\nComparison:")
    print(f"  {'method':<30} {'max diff':>10}  {'std dev':>8}")
    print(f"  {'random avg (1000 runs)':<30} {baseline['avg_diff']:>10.1f}  {baseline['avg_std']:>8.2f}")
    print(f"  {'greedy LPT':<30} {greedy_m['max_diff']:>10.1f}  {greedy_m['std_dev']:>8.2f}")


def print_assignment(agents):
    print("\nFinal assignment")
    for agent_id, data in agents.items():
        print(f"\nAgent {agent_id + 1}  (workload: {data['workload']:.1f})")
        print(f"  {'Location':<12} {'Priority':<10} {'Distance':>8}")
        sorted_d = sorted(
            data["deliveries"],
            key=lambda d: (-d["priority_score"], -d["distance"])
        )
        for d in sorted_d:
            print(f"  {d['location_id']:<12} {d['priority']:<10} {d['distance']:>8.1f}")


def dynamic_insert(agents, new_delivery):
    # When a new delivery comes in after work has started, we can't reshuffle everything.
    # Assign to whoever is least loaded at this moment.
    agents = copy.deepcopy(agents)
    new_delivery["priority_score"] = priority_map[new_delivery["priority"]]
    target = min(agents, key=lambda a: agents[a]["workload"])
    agents[target]["deliveries"].append(new_delivery)
    agents[target]["workload"] += new_delivery["distance"]
    print(f"\nInserted {new_delivery['location_id']} "
          f"(priority={new_delivery['priority']}, dist={new_delivery['distance']}) "
          f"-> Agent {target + 1}")
    return agents


def save_output_csv(agents, filepath):
    rows = []
    for agent_id, data in agents.items():
        for d in data["deliveries"]:
            rows.append({
                "Agent": f"Agent_{agent_id + 1}",
                "Location_ID": d["location_id"],
                "Distance": d["distance"],
                "Priority": d["priority"],
            })
    rows.sort(key=lambda r: (r["Agent"], -priority_map[r["Priority"]], -r["Distance"]))
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Agent", "Location_ID", "Distance", "Priority"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved to {filepath}")


def main():
    print("Delivery Assignment")
    deliveries = load_deliveries("deliveries.csv")
    if not deliveries:
        print("Nothing to assign.")
        return

    # sort: High first, then within each group heaviest first
    sorted_deliveries = sort_deliveries(deliveries)

    print("\nQueue (top 5 after sort):")
    for d in sorted_deliveries[:5]:
        print(f"  {d['location_id']}  {d['priority']:<8}  {d['distance']:.0f}")

    # greedy assignment
    agents = greedy_assign(sorted_deliveries)
    greedy_m = compute_metrics(agents, "Greedy LPT")
    print_metrics(greedy_m)

    # baseline comparison
    print("\nRunning random baseline...")
    baseline = random_baseline(deliveries)
    print_comparison(baseline, greedy_m)

    # show assignment
    print_assignment(agents)

    # dynamic insertion
    print("\nDynamic insertion test")
    new_delivery = {"location_id": "L034", "distance": 95, "priority": "High"}
    updated_agents = dynamic_insert(agents, new_delivery)
    print_metrics(compute_metrics(updated_agents, "After inserting L034"))

    # edge case handling is inside load_deliveries (bad data),
    # greedy_assign (idle agents) and the sort (zero dist, equal dist, outliers).
    # The cases below show they work without crashing.
    print("\nEdge case checks")

    # fewer deliveries than agents
    few = [
        {"location_id": "X1", "distance": 40, "priority": "High", "priority_score": 3},
        {"location_id": "X2", "distance": 20, "priority": "Low", "priority_score": 1},
    ]
    result = greedy_assign(sort_deliveries(few), n_agents=3)
    idle = [i + 1 for i in result if not result[i]["deliveries"]]
    print(f"  fewer deliveries than agents -> idle: {idle}")

    # zero distance
    zero = [
        {"location_id": "Y1", "distance": 0, "priority": "Low", "priority_score": 1},
        {"location_id": "Y2", "distance": 50, "priority": "High", "priority_score": 3},
    ]
    result = greedy_assign(sort_deliveries(zero))
    for a in result:
        for d in result[a]["deliveries"]:
            if d["location_id"] == "Y1":
                print(f"  zero-distance delivery -> Agent {a + 1}, no crash")

    # all equal distances
    equal = [
        {"location_id": f"Z{i}", "distance": 30, "priority": "Medium", "priority_score": 2}
        for i in range(1, 7)
    ]
    m = compute_metrics(greedy_assign(sort_deliveries(equal)))
    print(f"  all equal distances -> loads {[round(l) for l in m['loads']]}, gap {m['max_diff']:.0f}")

    # large outlier
    outlier = [
        {"location_id": "W1", "distance": 500, "priority": "High", "priority_score": 3},
        {"location_id": "W2", "distance": 10, "priority": "Low", "priority_score": 1},
        {"location_id": "W3", "distance": 10, "priority": "Low", "priority_score": 1},
    ]
    m = compute_metrics(greedy_assign(sort_deliveries(outlier)))
    print(f"  large outlier (500) -> loads {[round(l) for l in m['loads']]}, gap unavoidable")

    save_output_csv(agents, "assignment_output.csv")
    print("\nDone.")


if __name__ == "__main__":
    main()
