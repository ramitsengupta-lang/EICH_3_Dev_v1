from src.reporting_engine.report_builder import build_report
from src.validation.validator import validate_data


def _base_data():
    return {
        "institution_profile": {
            "institution_name": "Example College",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "country": "India",
        },
        "governing_body": {
            "name": "Example Trust",
            "type": "Trust",
        },
        "financial_profile": {},
        "outcome_strength": {},
        "key_managerial_person": [
            {
                "name": "Jane Doe",
                "designation": "Secretary",
                "relationship_to_institution": "Secretary",
            }
        ],
        "relationship_map": [],
        "institution_network": [],
    }


def test_low_confidence_associated_entities_move_to_fallback():
    data = _base_data()
    data["associated_entities"] = [
        {
            "name": "Example Sister Institution",
            "type": "Educational Institution",
            "relationship": "Possible shared network entity",
        }
    ]

    validated = validate_data(data)

    assert validated["associated_entities"] == []
    assert len(validated["associated_entities_fallback"]) == 1
    fallback = validated["associated_entities_fallback"][0]
    assert fallback["verification_needed"] is True
    assert fallback["source_type"] == "unverified"
    assert fallback["disclosure"]


def test_strong_evidence_associated_entity_stays_validated():
    data = _base_data()
    data["associated_entities"] = [
        {
            "name": "Example Business School",
            "type": "Educational Institution",
            "relationship": "Shared governing body and KMP",
            "source_type": "government",
            "evidence": {
                "governing_body_match": "Example Trust",
                "kmp_matches": [{"name": "Jane Doe", "role": "Secretary"}],
                "source": "Official website and UGC filing",
            },
        }
    ]

    validated = validate_data(data)

    assert len(validated["associated_entities"]) == 1
    assert validated["associated_entities_fallback"] == []
    entity = validated["associated_entities"][0]
    assert entity["confidence_score"] >= 0.7
    assert entity["source_type"] == "government"
    assert entity["evidence"]
    assert entity["verification_needed"] is False


def test_report_builder_preserves_validated_and_fallback_entities():
    data = _base_data()
    data["associated_entities"] = [
        {
            "name": "Validated Entity",
            "type": "Educational Institution",
            "relationship": "Shared governing body",
            "confidence_score": 0.82,
            "confidence_tier": "high",
            "confidence_breakdown": {"source": 0.9, "role": 0.75, "ai": 0.8},
            "source_type": "government",
            "evidence": ["Shared governing body verified: Example Trust."],
            "verification_needed": False,
        }
    ]
    data["associated_entities_fallback"] = [
        {
            "name": "Fallback Entity",
            "type": "Educational Institution",
            "relationship": "Exploratory Lead",
            "confidence_score": 0.5,
            "confidence_tier": "low",
            "confidence_breakdown": {"source": 0.2, "role": 0.35, "ai": 0.4},
            "source_type": "unverified",
            "evidence": ["Exploratory lead only; no shared governing body or shared KMP evidence was validated."],
            "verification_needed": True,
            "disclosure": "Fallback associated entity only: confidence is below the validated threshold.",
        }
    ]

    report = build_report(
        data,
        {
            "final_score": 80,
            "rating": "AA",
            "financial_strength_score": 75,
            "outcome_strength_score": 70,
            "accreditation_multiplier": 1.0,
            "vintage_multiplier": 1.0,
            "city_multiplier": 1.0,
            "score_explanation": [],
            "outcome_source": "reported",
            "financial_model_used": "proxy",
        },
        {
            "banking_opportunity_indicators": [],
            "entry_strategy": None,
            "narrative": None,
            "disclosures": [],
        },
    )

    assert len(report["associated_entities"]) == 1
    assert len(report["associated_entities_fallback"]) == 1
    assert report["associated_entities_disclosure"]