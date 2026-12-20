import json

import numpy as np
import pytest

from app.config import DATA_DIR
from app.ml.features import FEATURE_VERSION, N_FEATURES, Context, build_context
from app.ml.linucb import LinUCB, PolicyMismatch
from app.ml.reward import Outcome, compute_reward, credits
from app.ml.simulator import HELD_OUT, TRAINING, make_scenarios, run_episode, train
from app.schemas import Strategy, Terms

A, B = Strategy.COMPENSATION_FOCUSED, Strategy.CREATIVE_FREEDOM


def test_linucb_matches_a_hand_worked_example():
    policy = LinUCB(alpha=1.0, n_features=2)
    x = np.array([1.0, 0.0])
    policy.update(x, A, 1.0)
    # A = [[2,0],[0,1]], b = [1,0], so theta = [0.5,0] and the bonus is sqrt(1/2).
    s = policy.score(x, A)
    assert s.expected == pytest.approx(0.5)
    assert s.uncertainty == pytest.approx(0.5**0.5)
    assert policy.score(x, B).total == pytest.approx(1.0)


def test_learning_changes_the_choice():
    policy = LinUCB(alpha=0.1)
    x = np.ones(N_FEATURES) / 4
    for _ in range(20):
        policy.update(x, A, 0.0)
        policy.update(x, B, 1.0)
    assert policy.select(x, list(Strategy)[:2])[0] is B


def test_only_feasible_strategies_are_chosen():
    policy = LinUCB()
    x = np.ones(N_FEATURES)
    policy.update(x, B, 5.0)
    assert policy.select(x, [A])[0] is A
    with pytest.raises(ValueError):
        policy.select(x, [])


@pytest.mark.parametrize("bad", [np.ones(3), np.full(N_FEATURES, np.nan)])
def test_bad_features_are_refused(bad):
    with pytest.raises(ValueError):
        LinUCB().update(bad, A, 1.0)


def test_policy_survives_saving_and_rejects_old_layouts():
    policy = LinUCB(version="v")
    x = np.linspace(0, 1, N_FEATURES)
    policy.update(x, A, 0.7)
    saved = policy.to_dict()
    assert LinUCB.from_dict(saved).score(x, A) == policy.score(x, A)
    with pytest.raises(PolicyMismatch):
        LinUCB.from_dict({**saved, "feature_version": FEATURE_VERSION + "-old"})


def test_context_is_bounded():
    x = build_context(Context(10**9, 5.0, 10**6, 1, 99, True, 50, 10**6, 1, ["timeline"], ["long_term"]))
    assert x.shape == (N_FEATURES,) and x.min() >= 0 and x.max() <= 1


def outcome(**kw):
    base = dict(accepted=True, terms=Terms(fee=500), usual_rate=1000, opening_fee=500)
    return Outcome(**{**base, **kw})


def test_a_declined_deal_never_beats_an_accepted_one():
    worst_yes, _ = compute_reward(outcome(terms=Terms(fee=10), preferences=["fixed_pay", "long_term"], usual_rate=10**6))
    best_no, _ = compute_reward(outcome(
        accepted=False, terms=Terms(fee=900, creative_control=True), first_ask=900,
        objections=["compensation", "creative_control"], future_interest=True,
    ))
    assert best_no == pytest.approx(0.15)
    assert worst_yes >= 0.40 > best_no


def test_no_progress_earns_nothing():
    assert compute_reward(outcome(accepted=False, first_ask=900, objections=["compensation"]))[0] == 0


def test_earlier_strategies_get_less_credit():
    assert credits(3, 1.0) == pytest.approx([0.49, 0.7, 1.0])


def test_held_out_types_never_reach_training():
    assert not set(HELD_OUT) & set(TRAINING)
    with pytest.raises(ValueError, match="Held-out"):
        train(LinUCB(), make_scenarios((*TRAINING, HELD_OUT[0]), 12, seed=0))


def test_simulation_is_repeatable_and_within_budget():
    for s in make_scenarios(TRAINING + HELD_OUT, 120, seed=3):
        def pick(x, feasible, rng):
            return feasible[rng.integers(len(feasible))]
        first, again = run_episode(s, pick), run_episode(s, pick)
        assert first.reward == again.reward
        assert first.within_cap and first.fee <= s.cap and 0 <= first.reward <= 1


def test_simulated_deals_cover_the_app_data():
    """Guards against new creators or offers moving outside what the policy was trained on."""
    creators = json.loads((DATA_DIR / "creators.json").read_text())
    campaigns = json.loads((DATA_DIR / "campaigns.json").read_text())
    deals = make_scenarios(TRAINING, 2000, seed=1)
    trained = [s.usual_rate / s.cap for s in deals]
    live = [c["usual_rate"] / k["budget"] for c in creators for k in campaigns if c["min_rate"] <= k["budget"]]
    covered = sum(min(trained) <= r <= max(trained) for r in live) / len(live)
    assert covered > 0.85
    assert min(s.followers for s in deals) < 7000 and max(s.followers for s in deals) > 1_500_000
    assert all(s.min_rate <= s.cap for s in deals)
