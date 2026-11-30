from iqana.shared.ports.agent_results import Findings


def validate_synthesis(synthesis: Findings, evidence: list[dict]) -> str:
    available = {
        (str(row["file"]), str(row["column"]), str(row["operation"]), str(row["window"]))
        for row in evidence
    }
    if not synthesis.findings and not synthesis.missing_information:
        return "Return at least one cross-source finding or explain why none can be produced."
    for finding in synthesis.findings:
        for reference in finding.evidence:
            key = (reference.file, reference.column, reference.operation, reference.window)
            if key not in available:
                return f"Evidence reference {key!r} does not match any Asker measurement."
    return ""

