import unittest
from unittest.mock import patch, MagicMock

from backend.app.ai_pipeline.generate import (
    generate_ai_response,
    parse_json_response
)


class TestAIPipeline(unittest.TestCase):

    def test_parse_valid_json(self):
        result = parse_json_response(
            '{"domain": "medical"}',
            "Invalid JSON"
        )

        self.assertEqual(result["domain"], "medical")

    def test_parse_invalid_json(self):
        with self.assertRaises(ValueError):
            parse_json_response(
                "This is not JSON",
                "Invalid JSON"
            )

    def test_invalid_domain(self):
        with self.assertRaises(ValueError):
            generate_ai_response(
                "Test query",
                domain="invalid"
            )

    def test_empty_query(self):
        with self.assertRaises(ValueError):
            generate_ai_response("")

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            generate_ai_response(
                "Test query",
                top_k=0
            )

    @patch("backend.app.ai_pipeline.generate.review_ai_response")
    @patch("backend.app.ai_pipeline.generate.generate_response")
    @patch("backend.app.ai_pipeline.generate.search_chunks")
    @patch("backend.app.ai_pipeline.generate.generate_embeddings")
    def test_successful_ai_response(
        self,
        mock_embeddings,
        mock_search,
        mock_llm,
        mock_review
    ):
        mock_embeddings.return_value = [[0.1] * 384]

        match = MagicMock()
        match.to_dict.return_value = {
            "text": "If you disagree with a Medicare decision, you can file an appeal.",
            "page": None,
            "source_url": "https://www.medicare.gov/claims-appeals",
            "document_id": "test-document"
        }

        mock_results = MagicMock()
        mock_results.matches = [match]
        mock_search.return_value = mock_results

        mock_llm.return_value = """
        {
            "domain": "medical",
            "draft_letter": "I request a review of my claim.",
            "citations": [
                {
                    "page": null,
                    "source_url": "https://www.medicare.gov/claims-appeals",
                    "text": "If you disagree with a Medicare decision, you can file an appeal."
                }
            ],
            "checklist": [],
            "risk_check": "Human review required."
        }
        """

        mock_review.return_value = {
            "potential_weaknesses": [],
            "missing_information": [],
            "suggested_improvements": [],
            "overall_risk_assessment": "Low risk."
        }

        result = generate_ai_response(
            "How can I appeal a Medicare decision?",
            domain="medical"
        )

        self.assertEqual(result["domain"], "medical")
        self.assertIsInstance(result["draft_letter"], str)
        self.assertEqual(len(result["citations"]), 1)
        self.assertIsInstance(result["checklist"], list)
        self.assertIn("Independent Review", result["risk_check"])

    @patch("backend.app.ai_pipeline.generate.search_chunks")
    @patch("backend.app.ai_pipeline.generate.generate_embeddings")
    def test_no_retrieved_documents(
        self,
        mock_embeddings,
        mock_search
    ):
        mock_embeddings.return_value = [[0.1] * 384]

        mock_results = MagicMock()
        mock_results.matches = []
        mock_search.return_value = mock_results

        with self.assertRaises(ValueError):
            generate_ai_response(
                "Test query",
                domain="medical"
            )


if __name__ == "__main__":
    unittest.main()