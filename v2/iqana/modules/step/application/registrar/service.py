from ...domain.contracts import StepPublisher, StepRepository
from ...domain.step import Step
from .command import RegisterStepCommand


class RegisterStep:
    """Store a finished step and announce it to the rest of the workflow."""

    def __init__(self, repository: StepRepository, publisher: StepPublisher):
        self.repository = repository
        self.publisher = publisher

    async def execute(self, command: RegisterStepCommand) -> None:
        step = Step.create(step_id=command.step_id, report_id=command.report_id,
                           result=command.result)
        self.repository.save(step)
        await self.publisher.publish(step)
