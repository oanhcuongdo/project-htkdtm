from unittest import TestCase

from .news_analysis_schema import (
    NEWS_ANALYSIS_SCHEMA_VERSION,
    NEWS_TOPIC_LABELS,
    news_analysis_schema,
)


class NewsAnalysisSchemaTests(TestCase):
    def test_proposal_fields_taxonomy_and_version_are_defined(self):
        schema = news_analysis_schema()
        props = schema["properties"]
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["required"], list(props))
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(props["schema_version"]["const"], NEWS_ANALYSIS_SCHEMA_VERSION)
        self.assertEqual(
            props["topics"]["items"]["enum"],
            ["supply_demand", "weather_crop", "exports", "policy", "other"],
        )
        self.assertEqual(len(NEWS_TOPIC_LABELS), 5)
        self.assertEqual(props["event_date"], {"type": ["string", "null"], "format": "date"})
        self.assertEqual(
            props["evidence"]["items"]["properties"]["source_field"]["enum"],
            ["title", "excerpt"],
        )
        self.assertEqual(schema["then"]["properties"]["evidence"]["minItems"], 1)
        self.assertEqual(schema["else"]["properties"]["topics"]["maxItems"], 0)

    def test_caller_cannot_change_schema_for_another_request(self):
        schema = news_analysis_schema()
        schema["properties"]["topics"]["items"]["enum"].clear()
        self.assertEqual(len(news_analysis_schema()["properties"]["topics"]["items"]["enum"]), 5)
