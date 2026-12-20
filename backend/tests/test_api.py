import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_engine
from app.database.tables import BanditFeedbackRow, BanditStateRow
from app.main import app
from app.ml import policy_store
from app.ml.linucb import LinUCB
from app.services.llm import LLMError, StubLLM, get_llm

SESSION = "test-session-0000000001"
OTHER = {"X-Session-Id": "another-session-00000002"}


def find(client, name):
    return next(n for n in client.get("/negotiations").json() if n["creator"]["name"].startswith(name))


def write(client, deal):
    r = client.post(f"/negotiations/{deal['id']}/draft")
    assert r.status_code == 200
    return client.get(f"/negotiations/{deal['id']}").json()


def approve(client, deal, text=None):
    d = write(client, deal)["draft"]
    return client.post(f"/negotiations/{deal['id']}/approve", json={"draft_id": d["id"], "text": text or d["text"]})


def say(client, deal, text, request_id="request-0001"):
    return client.post(f"/negotiations/{deal['id']}/message", json={"text": text, "request_id": request_id})


def rows(table):
    with Session(get_engine()) as db:
        return db.scalars(select(table)).all()


def test_samples_are_created_once_and_kept_apart(client):
    first = client.get("/negotiations").json()
    assert len(first) == 3 and len(client.get("/negotiations").json()) == 3
    assert len(client.get("/campaigns").json()) == 10
    theirs = client.get("/negotiations", headers=OTHER).json()
    assert {n["id"] for n in first}.isdisjoint(n["id"] for n in theirs)
    assert client.get(f"/negotiations/{first[0]['id']}", headers=OTHER).status_code == 404


def test_session_header_is_required(client):
    del client.headers["X-Session-Id"]
    assert client.get("/negotiations").status_code == 422


def test_creators_do_not_reveal_simulator_types(client):
    assert all("behaviour" not in c for c in client.get("/creators").json())


def test_counteroffer_turn_uses_bandit_scores_and_stays_in_budget(client):
    maya = find(client, "Maya")
    assert maya["interpretation"]["intent"] == "COUNTEROFFER" and maya["ask_fee"] == 900
    assert len(maya["decision"]["scores"]) == 4
    assert maya["preferences"][0]["supporting_quote"] in maya["messages"][-1]["text"]
    ready = write(client, maya)
    assert ready["draft"]["state"] == "ready" and all(c["passed"] for c in ready["draft"]["checks"])
    assert ready["draft"]["fee"] <= 900
    done = approve(client, maya).json()
    assert done["status"] == "waiting_creator" and done["current_fee"] == ready["draft"]["fee"]


def test_manager_edits_are_checked_again(client):
    maya = find(client, "Maya")
    bad = approve(client, maya, "We can offer you $5,000 for this.")
    assert bad.status_code == 422 and "$5,000" in bad.json()["detail"]
    assert client.get(f"/negotiations/{maya['id']}").json()["status"] == "needs_approval"


def test_nothing_is_approved_before_it_is_checked(client):
    maya = find(client, "Maya")
    r = client.post(f"/negotiations/{maya['id']}/approve", json={"draft_id": maya["draft"]["id"], "text": "Hello there"})
    assert r.status_code == 409


def test_over_budget_goes_to_the_brand(client):
    theo = find(client, "Theo")
    over = say(client, theo, "I'd need $1,400 for this.").json()
    assert over["draft"]["audience"] == "brand"
    assert approve(client, over).json()["status"] == "waiting_brand"
    url = f"/negotiations/{theo['id']}/brand-decision"
    assert client.post(url, json={"approved_cap": 500}).status_code == 422
    raised = client.post(url, json={"approved_cap": 1400}).json()
    assert raised["cap"] == 1400 and raised["draft"]["fee"] == 1400


def test_brand_can_refuse(client):
    theo = find(client, "Theo")
    approve(client, say(client, theo, "I'd need $1,400 for this.").json())
    kept = client.post(f"/negotiations/{theo['id']}/brand-decision", json={"approved_cap": None}).json()
    assert kept["cap"] == 1000 and kept["draft"]["fee"] == 1000


def test_question_keeps_the_strategy(client):
    theo = find(client, "Theo")
    asked = say(client, theo, "Who owns the videos?").json()
    assert asked["interpretation"]["intent"] == "CLARIFICATION"
    assert asked["decision"] == theo["decision"] and asked["draft"]["fee"] == theo["current_fee"]


def test_repeated_objection_keeps_the_strategy(client):
    maya = find(client, "Maya")
    waiting = approve(client, maya).json()
    again = say(client, waiting, "Could you do $900? My rate is firm and I want creative control.").json()
    assert again["decision"] == maya["decision"]


def test_acceptance_closes_the_deal_and_teaches_only_this_session(client):
    theo = find(client, "Theo")
    base = next(r.policy for r in rows(BanditStateRow) if r.owner == "base")
    closed = approve(client, say(client, theo, "Sounds great, happy to go ahead.").json()).json()
    assert closed["status"] == "agreed"
    feedback = rows(BanditFeedbackRow)
    assert len(feedback) == 1 and feedback[0].reward >= 0.4 and feedback[0].outcome == "accepted"
    after = {r.owner: r.policy for r in rows(BanditStateRow)}
    assert after["base"] == base
    assert after["test-session-0000000001"]["updates"] == base["updates"] + 1


def test_decline_earns_at_most_the_small_reward(client):
    theo = find(client, "Theo")
    closed = approve(client, say(client, theo, "This is not a fit for me.").json()).json()
    assert closed["status"] == "declined"
    assert rows(BanditFeedbackRow)[0].reward <= 0.15


def test_unclear_reply_waits_for_the_manager(client):
    theo = find(client, "Theo")
    unclear = say(client, theo, "Hmm, let me think.").json()
    assert unclear["status"] == "needs_intent" and unclear["draft"] is None
    read = client.post(f"/negotiations/{theo['id']}/intent", json={"intent": "DECLINE"}).json()
    assert read["status"] == "needs_approval" and read["messages"][-1]["intent"] == "DECLINE"


def test_retried_reply_counts_once(client):
    theo = find(client, "Theo")
    first, second = (say(client, theo, "Who owns the videos?") for _ in range(2))
    assert first.json()["turn"] == second.json()["turn"] == 1
    assert len(second.json()["messages"]) == 2


def test_rejected_draft_is_replaced(client):
    old = write(client, find(client, "Maya"))
    url = f"/negotiations/{old['id']}/reject"
    new = client.post(url, json={"draft_id": old["draft"]["id"]}).json()
    assert new["draft"]["state"] == "needed" and new["draft"]["id"] != old["draft"]["id"]
    assert client.post(url, json={"draft_id": old["draft"]["id"]}).status_code == 409


def test_preferences_carry_over_to_the_next_deal(client):
    find(client, "Maya")
    pasta = next(c for c in client.get("/campaigns").json() if c["category"] == "Food")
    deal = client.post("/negotiations/start", json={"campaign_id": pasta["id"], "creator_id": "c01"}).json()
    assert [p["key"] for p in deal["preferences"]] == ["creative_control"]


class Misbehaving(StubLLM):
    def stream(self, system, user):
        yield "Great news! We can offer $9,999 and guarantee future campaigns."


class Offline(StubLLM):
    def stream(self, system, user):
        raise LLMError("The AI model isn't available right now.")
        yield

    def extract(self, system, user, schema):
        raise LLMError("The AI model isn't available right now.")


@pytest.fixture
def use_llm():
    yield lambda llm: app.dependency_overrides.update({get_llm: lambda: llm})
    app.dependency_overrides.clear()


def test_rule_breaking_model_is_replaced_by_a_safe_message(client, use_llm):
    maya = find(client, "Maya")
    use_llm(Misbehaving())
    d = write(client, maya)["draft"]
    assert "9,999" not in d["text"] and all(c["passed"] for c in d["checks"])


class Forgetful(StubLLM):
    def stream(self, system, user):
        yield "Hi Maya, we'd love to work with you on two Instagram reels. Let me know how that sounds to you!"


def test_offer_must_include_the_chosen_terms(client, use_llm):
    maya = find(client, "Maya")
    use_llm(Forgetful())
    d = write(client, maya)["draft"]
    assert f"${d['fee']:,}" in d["text"] and "creative control" in d["text"]


class Presumptuous(StubLLM):
    def stream(self, system, user):
        yield "Hi Theo, the agreed fee is $1,000 for two Instagram reels. I'll ask the brand for more money."


def test_an_offer_is_never_called_agreed(client, use_llm):
    theo = find(client, "Theo")
    approve(client, say(client, theo, "I'd need $1,400 for this.").json())
    kept = client.post(f"/negotiations/{theo['id']}/brand-decision", json={"approved_cap": None}).json()
    use_llm(Presumptuous())
    text = write(client, kept)["draft"]["text"]
    assert "agreed" not in text and "as far as they can go" in text


def test_model_outage_is_reported_and_changes_nothing(client, use_llm):
    theo, maya = find(client, "Theo"), find(client, "Maya")
    use_llm(Offline())
    assert say(client, theo, "Who owns the videos?").status_code == 503
    assert client.post(f"/negotiations/{maya['id']}/draft").status_code == 503
    assert client.get(f"/negotiations/{theo['id']}").json()["turn"] == 0


def test_new_offer_to_matches(client):
    text = "Hi, we're GlowUp and have $1,000 for two reels, with a small bonus."
    details = client.post("/campaigns/parse", json={"text": text}).json()
    assert details["budget"] == 1000 and details["deadline"] == ""
    assert client.post("/campaigns", json=details).status_code == 422  # the manager must add a date
    campaign = client.post("/campaigns", json={**details, "deadline": "2030-01-20"}).json()
    result = client.post("/creators/match", json={"campaign_id": campaign["id"]}).json()
    assert result["matches"][0]["creator"]["niche"] == "Skincare" and result["excluded"]


def test_usage_limit(client, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "session_llm_limit", 1)
    theo = find(client, "Theo")
    assert say(client, theo, "Who owns the videos?").status_code == 200
    assert client.post(f"/negotiations/{theo['id']}/draft").status_code == 429


def test_analytics_are_marked_simulated(client):
    assert client.get("/analytics/bandit").json()["simulated"] is True
    assert client.get("/analytics/evaluation").json()["simulated"] is True


def test_retraining_replaces_copies_of_the_old_policy(client):
    theo = find(client, "Theo")
    approve(client, say(client, theo, "Sounds great, happy to go ahead.").json())
    with Session(get_engine()) as db:
        assert "+" in policy_store.load(db, SESSION).version
        db.get(BanditStateRow, "base").policy_version = "newer"
        policy = LinUCB(version="newer")
        db.get(BanditStateRow, "base").policy = policy.to_dict()
        db.flush()
        assert policy_store.load(db, SESSION).version == "newer"


def test_live_deals_pick_the_best_expected_strategy(client):
    with Session(get_engine()) as db:
        assert db.get(BanditStateRow, "base").policy["alpha"] > 0  # training still explores
    for deal in client.get("/negotiations").json():
        scores = deal["decision"]["scores"]
        assert all(s["uncertainty"] == 0 for s in scores)
        best = max((s for s in scores if s["feasible"]), key=lambda s: s["expected"])
        assert deal["decision"]["strategy"] == best["strategy"]


def test_learning_continues_without_exploration(client):
    theo = find(client, "Theo")
    with Session(get_engine()) as db:
        before = policy_store.load(db, SESSION)
        approve(client, say(client, theo, "Sounds great, happy to go ahead.").json())
        db.expire_all()
        after = policy_store.load(db, SESSION)
    assert after.updates == before.updates + 1 and after.alpha == 0
