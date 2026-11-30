import asyncio
from collections.abc import Sequence

from iqana.modules.step.domain.contracts import Job, JobRunner


class AsyncJobRunner(JobRunner):
    async def run(self, jobs: Sequence[Job]) -> list[object | BaseException]:
        return list(await asyncio.gather(*(job.run() for job in jobs), return_exceptions=True))
