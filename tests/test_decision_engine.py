from docvault.agent.pipeline.decision_engine import decide


def test_decisions():
    assert decide(0.95)["decision"] == "GREEN"
    assert decide(0.75)["decision"] == "YELLOW"
    assert decide(0.40)["decision"] == "RED"
