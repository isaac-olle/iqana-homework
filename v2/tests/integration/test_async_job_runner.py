import unittest

from iqana.modules.step.infrastructure.async_job_runner import AsyncJobRunner


class AsyncJobRunnerTest(unittest.IsolatedAsyncioTestCase):
    async def test_returns_successes_and_exceptions_in_job_order(self):
        class Successful:
            async def run(self):
                return "done"

        class Failed:
            async def run(self):
                raise OSError("missing file")

        results = await AsyncJobRunner().run([Successful(), Failed(), Successful()])
        self.assertEqual(results[0], "done")
        self.assertIsInstance(results[1], OSError)
        self.assertEqual(results[2], "done")
