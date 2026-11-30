import unittest

from iqana.shared.infrastructure.model_cost import estimate_cost_usd


class ModelCostTest(unittest.TestCase):
    def test_estimates_cached_and_uncached_input_and_output(self):
        value = estimate_cost_usd("m", input_tokens=100, cached_input_tokens=20,
                                  output_tokens=10, pricing={"m": {
                                      "input_per_million_usd": 1,
                                      "cached_input_per_million_usd": .5,
                                      "output_per_million_usd": 2}})
        self.assertEqual(value, .00011)

    def test_unknown_model_has_unavailable_cost(self):
        self.assertIsNone(estimate_cost_usd("unknown", input_tokens=10,
                                            cached_input_tokens=0, output_tokens=1,
                                            pricing={}))

