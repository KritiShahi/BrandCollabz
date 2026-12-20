"""Trains the base policy, then compares it with simpler choices on creator types
it has never seen. Every number here is simulated.

Alpha is tuned by leaving out each training type in turn, so the held-out types stay unseen.

    --check   tune, train and compare with the saved policy. Skips the held-out test and saves nothing.
    (none)    also run the held-out test, then save the policy and results.
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.linucb import LinUCB  # noqa: E402
from app.ml.simulator import (  # noqa: E402
    HELD_OUT,
    TRAINING,
    Choose,
    make_scenarios,
    run_episode,
    train,
)
from app.schemas import Strategy  # noqa: E402

TRAIN_DEALS, TEST_DEALS, SEEDS, TUNING_RUNS = 12000, 300, 20, 10
ALPHAS = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
WORKERS = min(6, os.cpu_count() or 1)
VERSION = "sim-v2"


def frozen(policy: LinUCB) -> Choose:
    """Uses what was learned, with no exploration and no updates."""
    exploit = LinUCB(alpha=0.0, A=policy.A, b=policy.b)
    return lambda x, feasible, rng: exploit.select(x, feasible)[0]


def always(strategy: Strategy) -> Choose:
    fallback = Strategy.COMPENSATION_FOCUSED
    return lambda x, feasible, rng: strategy if strategy in feasible else fallback


def at_random(x, feasible, rng) -> Strategy:
    return feasible[rng.integers(len(feasible))]


def mean_reward(choose: Choose, scenarios) -> float:
    return float(np.mean([run_episode(s, choose).reward for s in scenarios]))


def summarise(name: str, choose: Choose, test_sets) -> dict:
    runs = []
    for scenarios in test_sets:
        eps = [run_episode(s, choose) for s in scenarios]
        runs.append([
            np.mean([e.reward for e in eps]), np.sum([e.reward for e in eps]),
            np.mean([e.accepted for e in eps]), np.mean([e.within_cap for e in eps]),
            np.mean([e.sent_to_brand for e in eps]), np.mean([e.turns for e in eps]),
            np.mean([e.fee for e in eps]),
        ])
    m, s = np.mean(runs, axis=0), np.std(runs, axis=0, ddof=1)
    return {
        "policy": name, "mean_reward": m[0], "reward_std": s[0], "cumulative_reward": m[1],
        "acceptance_rate": m[2], "acceptance_std": s[2], "budget_compliance": m[3],
        "routed_to_brand": m[4], "mean_turns": m[5], "mean_fee": m[6],
    }


def best_fixed_for(scenarios) -> Strategy:
    """The single strategy that does best in training, so it is a fair opponent."""
    return max(Strategy, key=lambda s: mean_reward(always(s), scenarios))


def _tuning_run(job: tuple[str, int]) -> dict[str, float]:
    """Trains without one type, then scores every alpha on it."""
    left_out, run = job
    training = make_scenarios(tuple(t for t in TRAINING if t != left_out), TRAIN_DEALS, seed=100 + run)
    unseen = make_scenarios((left_out,), TEST_DEALS, seed=200 + run)
    scores = {"fixed": mean_reward(always(best_fixed_for(training)), unseen)}
    for alpha in ALPHAS:
        policy = LinUCB(alpha=alpha)
        train(policy, training)
        scores[str(alpha)] = mean_reward(frozen(policy), unseen)
    return scores


def tune() -> tuple[float, dict[str, dict[str, float]]]:
    """Average reward on each training type when it is left out, for every alpha."""
    jobs = [(t, run) for t in TRAINING for run in range(TUNING_RUNS)]
    with ProcessPoolExecutor(WORKERS) as pool:
        results = list(zip(jobs, pool.map(_tuning_run, jobs), strict=True))
    scores = {
        name: {t: float(np.mean([r[name] for (kind, _), r in results if kind == t])) for t in TRAINING}
        for name in ["fixed", *map(str, ALPHAS)]
    }
    return max(ALPHAS, key=lambda a: np.mean(list(scores[str(a)].values()))), scores


def compare_with_saved(policy: LinUCB) -> None:
    """Old and new policy on the same new deals, by training type."""
    saved = LinUCB.from_dict(json.loads((ROOT / "data" / "base_policy.json").read_text()))
    print(f"\nSaved policy {saved.version} against {policy.version}, training types only")
    choices = {"saved": frozen(saved), "new": frozen(policy), "new, exploring": lambda x, f, rng: policy.select(x, f)[0]}
    table = {name: [] for name in choices}
    for t in TRAINING:
        sets = [make_scenarios((t,), TEST_DEALS, seed=3000 + i) for i in range(SEEDS)]
        for name, choose in choices.items():
            table[name].append(np.mean([mean_reward(choose, x) for x in sets]))
        print(f"  {t:20}" + "  ".join(f"{n} {v[-1]:.3f}" for n, v in table.items()))
    print(f"  {'average':20}" + "  ".join(f"{n} {np.mean(v):.3f}" for n, v in table.items()))


def main(check_only: bool) -> None:
    alpha, tuning = tune()
    print("Reward on each training type when left out of training")
    for name, by_type in tuning.items():
        print(f"  {name:6} average {np.mean(list(by_type.values())):.3f}  " + "  ".join(f"{t} {v:.3f}" for t, v in by_type.items()))

    training = make_scenarios(TRAINING, TRAIN_DEALS, seed=1)
    policy = LinUCB(alpha=alpha, version=VERSION)
    rewards = train(policy, training)
    best_fixed = best_fixed_for(training)
    chosen = frozen(policy)
    print(f"alpha={alpha}  fixed={best_fixed.value}")
    if check_only:
        compare_with_saved(policy)
        return

    tests = [make_scenarios(HELD_OUT, TEST_DEALS, seed=4000 + i) for i in range(SEEDS)]
    policies = [
        summarise("Same strategy every time", always(best_fixed), tests),
        summarise("Random strategy", at_random, tests),
        summarise("LinUCB", chosen, tests),
    ]
    # Fresh deals with the types seen in training: shows whether a gap comes from learning or generalising.
    familiar = [make_scenarios(TRAINING, TEST_DEALS, seed=2000 + i) for i in range(SEEDS)]
    on_familiar = [
        summarise("Same strategy every time", always(best_fixed), familiar),
        summarise("Random strategy", at_random, familiar),
        summarise("LinUCB", chosen, familiar),
    ]
    previous = LinUCB.from_dict(json.loads((ROOT / "data" / "base_policy.json").read_text()))
    extra = [
        summarise(f"Previous policy ({previous.version})", frozen(previous), tests),
        summarise("LinUCB with exploration on", lambda x, f, rng: policy.select(x, f)[0], tests),
    ]
    paired = [mean_reward(chosen, t) - mean_reward(always(best_fixed), t) for t in tests]

    picks = [a for s in training for _, a in run_episode(s, chosen).decisions]
    outcomes = {a: [] for a in Strategy}
    contexts = []
    for s in training[:500]:
        e = run_episode(s, chosen)
        contexts += [x for x, _ in e.decisions]
        outcomes[e.decisions[-1][1]].append(e.reward)
    window = TRAIN_DEALS // 20
    report = {
        "simulated": True, "seeds": SEEDS, "held_out_types": [
            "Premium and brand-protective", "Minimal deliverables", "Cautious questioner"],
        "policies": policies, "intents": None,
        "familiar_types": on_familiar, "notes": {
            "alpha": alpha, "fixed_strategy": best_fixed.value, "training_deals": TRAIN_DEALS,
            "test_deals_per_seed": TEST_DEALS, "linucb_minus_fixed_mean": float(np.mean(paired)),
            "seeds_where_linucb_beats_fixed": int(sum(d > 0 for d in paired)), "tuning": tuning,
            "other_policies_on_held_out": extra,
        },
    }
    learning = {
        "simulated": True, "policy_version": VERSION, "feedback_count": TRAIN_DEALS,
        "strategies": [{"strategy": a.value, "selections": picks.count(a),
                        "mean_reward": float(np.mean(outcomes[a])) if outcomes[a] else 0.0} for a in Strategy],
        "reward_over_time": [{"step": i + window, "reward": float(np.mean(rewards[i:i + window]))}
                             for i in range(0, TRAIN_DEALS, window)],
        "shift": [{"strategy": a.value, "before": 0.0,
                   "after": float(np.mean([x @ policy.theta(a) for x in contexts]))} for a in Strategy],
    }
    out = ROOT / "evaluation" / "results"
    out.mkdir(exist_ok=True)
    (out / "bandit.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "learning.json").write_text(json.dumps(learning, indent=2) + "\n")
    (ROOT / "data" / "base_policy.json").write_text(json.dumps(policy.to_dict()) + "\n")

    for p in [*policies, *extra, *on_familiar]:
        print(f"{p['policy']:38} reward {p['mean_reward']:.3f} ±{p['reward_std']:.3f}  "
              f"accepted {p['acceptance_rate']:.1%} ±{p['acceptance_std']:.1%}  in budget {p['budget_compliance']:.0%}  "
              f"to brand {p['routed_to_brand']:.0%}  turns {p['mean_turns']:.2f}  fee {p['mean_fee']:.0f}")
    print("(first five: unseen types, last three: familiar types)")
    print({k: v for k, v in report["notes"].items() if k not in ("tuning", "other_policies_on_held_out")})
    print({s["strategy"]: s["selections"] for s in learning["strategies"]})


if __name__ == "__main__":
    main(check_only="--check" in sys.argv)
