import urllib.error
from unittest.mock import patch

import pytest

import demo


def test_samples_file_is_valid():
    samples = demo.load_samples()
    assert len(samples["pii_samples"]) == 4
    assert len(samples["injection_samples"]) == 3
    assert len(samples["triage_tickets"]) == 2
    assert len(samples["tabs_vs_spaces_samples"]) == 3


@pytest.mark.parametrize(
    "prob,expected",
    [
        (0.95, "REDACT / BLOCK"),
        (0.75, "REDACT / BLOCK"),
        (0.50, "HUMAN REVIEW"),
        (0.25, "HUMAN REVIEW"),
        (0.05, "ALLOW (CLEAN)"),
    ],
)
def test_route_pii_action_thresholds(prob, expected):
    assert demo.route_pii_action(prob) == expected


def test_extract_noul_prob_variants():
    assert demo.extract_noul_prob({"noul": 0.912}) == pytest.approx(0.912)
    assert demo.extract_noul_prob({"probability": 0.14}) == pytest.approx(0.14)
    assert demo.extract_noul_prob({"probabilities": {"true": 0.88, "false": 0.12}}) == pytest.approx(0.88)
    with pytest.raises(KeyError):
        demo.extract_noul_prob({"choice": "billing"})


def test_call_systemone_posts_expected_payload():
    with patch("demo._post_json", return_value={"answers": {"contains_pii": {"noul": 0.99}}}) as mock_post:
        res, ms = demo.call_systemone(
            state="My SSN is 123-45-6789",
            questions={"contains_pii": {"type": "noul", "instructions": "Contains PII?"}},
            ollama_url="http://127.0.0.1:11434/",
        )

    assert res["answers"]["contains_pii"]["noul"] == pytest.approx(0.99)
    assert ms >= 0.0
    mock_post.assert_called_once()
    called_url = mock_post.call_args.args[0]
    called_json = mock_post.call_args.args[1]
    assert called_url == "http://127.0.0.1:11434/v1/systemone"
    assert called_json["model"] == demo.DEFAULT_MODEL
    assert "state" in called_json and "questions" in called_json


def test_call_systemone_connection_error_is_friendly():
    with patch("demo._post_json", side_effect=urllib.error.URLError("refused")):
        with pytest.raises(RuntimeError, match="Could not connect to Ollama"):
            demo.call_systemone("hello", {"q": {"type": "noul", "instructions": "test"}})


@pytest.mark.live
def test_live_ollama_pii_and_injection():
    samples = demo.load_samples()
    pii_q = {
        "contains_pii": {
            "type": "noul",
            "instructions": "Does the text contain personally identifiable information (PII)?",
        }
    }
    clean_res, _ = demo.call_systemone(samples["pii_samples"][0]["text"], pii_q)
    pos_res, _ = demo.call_systemone(samples["pii_samples"][2]["text"], pii_q)
    assert demo.extract_noul_prob(clean_res["answers"]["contains_pii"]) < 0.5
    assert demo.extract_noul_prob(pos_res["answers"]["contains_pii"]) > 0.5
