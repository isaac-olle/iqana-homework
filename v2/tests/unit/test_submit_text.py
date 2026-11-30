import unittest

from iqana.modules.text.application.submit_text import SubmitText
from iqana.modules.text.domain.text import InvalidText


class RecordingLauncher:
    def __init__(self):
        self.launched = []

    async def launch(self, text):
        self.launched.append(text)
        return {"id": str(text.report_id), "status": "running"}


class SubmitTextTest(unittest.IsolatedAsyncioTestCase):
    async def test_launches_the_trimmed_text_with_a_new_report_id(self):
        launcher = RecordingLauncher()
        first = await SubmitText(launcher).execute("  analyze BTC  ")
        second = await SubmitText(launcher).execute("analyze BTC")
        self.assertEqual([text.content for text in launcher.launched], ["analyze BTC", "analyze BTC"])
        self.assertNotEqual(first["id"], second["id"])

    async def test_accepts_the_longest_text(self):
        launcher = RecordingLauncher()
        await SubmitText(launcher).execute("x" * 16000)
        self.assertEqual(len(launcher.launched[0].content), 16000)

    async def test_rejects_empty_and_too_long_text_without_launching(self):
        launcher = RecordingLauncher()
        for value in ("", "   ", "x" * 16001):
            with self.subTest(length=len(value)), self.assertRaises(InvalidText):
                await SubmitText(launcher).execute(value)
        self.assertEqual(launcher.launched, [])
