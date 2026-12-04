import unittest

from grounded import EXAMPLES, check, claims


class GroundedTests(unittest.TestCase):
    def test_examples(self):
        expected = [
            [("supported", "The customer can request a refund within 30 days.")],
            [("not_supported", None)],
            [("supported", "Returns are free."),
             ("contradicted", "Gift cards are not refundable.")],
        ]
        for (name, reference, answer), verdicts in zip(EXAMPLES, expected, strict=True):
            with self.subTest(name=name):
                results = check(reference, answer)
                self.assertEqual(
                    [(result["verdict"], result["evidence_sentence"]) for result in results],
                    verdicts,
                )
                if name == "Unsupported":
                    self.assertIn(reference, results[0]["reason"])

    def test_claim_boundaries(self):
        self.assertEqual(list(claims(
            "We accept cards, and issue receipts; you can return items, unless they are opened. "
            "Refunds are free if you have a receipt, and you file online. "
            "Shipping is free, but exchanges cost $2.50. "
            "Refunds are free\nif you file online."
        )), [
            "We accept cards, and issue receipts",
            "you can return items, unless they are opened.",
            "Refunds are free if you have a receipt, and you file online.",
            "Shipping is free",
            "exchanges cost $2.50.",
            "Refunds are free\nif you file online.",
        ])

    def test_normalization_keeps_policy_details(self):
        reference = "The customer cannot return an item after 30 days unless it is defective."
        for answer, verdict in [
            ("Yes, a customer can’t return the item after 30 days unless it is defective.", "supported"),
            ("The customer can return an item after 30 days unless it is defective.", "not_supported"),
            ("The customer cannot return an item after 31 days unless it is defective.", "not_supported"),
            ("The customer cannot return an item after 30 days.", "not_supported"),
        ]:
            with self.subTest(answer=answer):
                self.assertEqual(check(reference, answer)[0]["verdict"], verdict)

    def test_no_false_support_from_wraps_or_questions(self):
        for reference, answer in [
            ("Refunds are available\nonly to members.", "Refunds are available."),
            ("Are returns free? Contact us.", "Are returns free."),
        ]:
            with self.subTest(reference=reference):
                self.assertEqual(check(reference, answer)[0]["verdict"], "not_supported")

    def test_list_markers(self):
        results = check("Returns are free.", "- Returns are free.\n2. Returns are free.")
        self.assertEqual([result["verdict"] for result in results], ["supported", "supported"])

    @unittest.expectedFailure
    def test_later_sentence_limits_verbatim_claim(self):
        reference = "Returns are free. This applies only to domestic orders."
        result, = check(reference, "Returns are free.")
        self.assertEqual(result["verdict"], "not_supported")

    @unittest.expectedFailure
    def test_abbreviation_hides_qualifier(self):
        result = check("We ship to the U.S. only.", "We ship to the U.S.")[0]
        self.assertEqual(result["verdict"], "not_supported")


if __name__ == "__main__":
    unittest.main()
