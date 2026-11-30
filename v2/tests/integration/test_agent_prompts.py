import unittest
from pathlib import Path

from iqana.modules.step.domain.inputs import ReportEvidence
from iqana.modules.step.infrastructure.agents.mixer_adapter import mixer_inputs
from tests.support import CONTEXT, file_analyzer

AGENTS = Path(__file__).resolve().parents[2] / "iqana" / "modules" / "step" / "infrastructure" / "agents" / "prompts"
SECTIONS = ["## Bottom line", "## Data at a glance", "## Reading the data", "## Hypotheses", "## Limits"]


class AgentPromptTest(unittest.TestCase):
    def test_mixer_and_reporter_receive_the_metric_dictionary(self):
        step = file_analyzer()
        evidence = ReportEvidence("p", CONTEXT, step.file_analyses, step.evidence, step.data_quality,
                                  step.missing_information, step.dictionary)
        self.assertEqual(mixer_inputs(evidence)["dictionary"], "metric definitions")

    def test_reporter_prompt_and_its_critic_agree_on_the_report_structure(self):
        reporter = (AGENTS / "reporter.md").read_text(encoding="utf-8")
        critic = (AGENTS / "critic" / "reporter.md").read_text(encoding="utf-8")
        for section in SECTIONS:
            self.assertIn(section, reporter)
            self.assertIn(section, critic)

    def test_prompts_keep_pipeline_internals_out_of_the_report_and_label_external_context(self):
        for name in ("mixer.md", "reporter.md", "critic/mixer.md", "critic/reporter.md"):
            text = (AGENTS / name).read_text(encoding="utf-8")
            self.assertIn("Insighter", text, name)
            self.assertIn("External context (not from the supplied data)", text, name) if "mixer" in name else None
        self.assertIn("`dictionary`", (AGENTS / "mixer.md").read_text(encoding="utf-8"))
        self.assertIn("`dictionary`", (AGENTS / "reporter.md").read_text(encoding="utf-8"))

    def test_prompts_limit_length_and_context_metrics_consistently(self):
        reporter = (AGENTS / "reporter.md").read_text(encoding="utf-8")
        mixer = (AGENTS / "mixer.md").read_text(encoding="utf-8")
        critic_reporter = (AGENTS / "critic" / "reporter.md").read_text(encoding="utf-8")
        critic_mixer = (AGENTS / "critic" / "mixer.md").read_text(encoding="utf-8")
        for text in (reporter, mixer, critic_reporter, critic_mixer):
            self.assertIn("`context.files`", text)
        self.assertIn("600 words", reporter)
        self.assertIn("800 words", critic_reporter)
        self.assertIn("more than three hypotheses", critic_reporter)
        self.assertIn("at most five findings", mixer)
        self.assertIn("more than five findings", critic_mixer)
