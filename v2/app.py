from iqana.api import create_app
from iqana.bootstrap import (ROOT, build_data_library, build_monitoring_repository,
                             build_report_queries, build_submit_text)

app = create_app(build_submit_text, ROOT / "report.html", build_data_library(),
                 build_report_queries(), build_monitoring_repository())
