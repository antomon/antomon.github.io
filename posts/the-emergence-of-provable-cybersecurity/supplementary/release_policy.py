"""Illustrative Appendix C policy. Evidence authenticity is an external obligation."""
from enum import Enum

class EvidenceStatus(str, Enum):
    SATISFIED = 'satisfied'
    UNSATISFIED = 'unsatisfied'
    UNRESOLVED = 'unresolved'

MANDATORY_REQUIREMENTS = (
    'artifact_identity', 'specification_approval', 'proof_validation',
    'axiom_policy', 'implementation_correspondence',
    'assumption_applicability', 'conventional_security_checks',
)

def evaluate_release(evidence):
    blocking = {}
    for requirement in MANDATORY_REQUIREMENTS:
        status = evidence.get(requirement, EvidenceStatus.UNRESOLVED)
        if status != EvidenceStatus.SATISFIED:
            blocking[requirement] = status
    return {'authorized': not blocking, 'blocking_requirements': blocking}
