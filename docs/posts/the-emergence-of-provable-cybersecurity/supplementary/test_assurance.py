"""Reproducibility checks for Appendices C and D; no real cryptographic proofs."""
import itertools
import unittest
import renewable_trust_simulation as sim
from release_policy import evaluate_release, MANDATORY_REQUIREMENTS

Y, N, U = sim.Y, sim.N, sim.U

class AssuranceTests(unittest.TestCase):
    def test_strong_kleene_tables(self):
        states = (Y, U, N)
        expected_and = ((Y,U,N),(U,U,N),(N,N,N))
        expected_or = ((Y,Y,Y),(Y,U,U),(Y,U,N))
        for i,j in itertools.product(range(3), repeat=2):
            with self.subTest(i=i,j=j):
                self.assertEqual(sim.all_of(states[i],states[j]), expected_and[i][j])
                self.assertEqual(sim.any_of(states[i],states[j]), expected_or[i][j])

    def test_four_stage_reproduction(self):
        self.assertEqual(list(sim.results.values()), [[Y,Y,Y,Y],[U,Y,U,Y],[N,Y,N,Y],[Y,Y,N,Y]])

    def test_common_mode_exhaustive(self):
        for binding, migration in itertools.product((Y,U,N),repeat=2):
            inputs = dict(sim.baseline, primary_assumption=N, primary_binding=binding, migration_C=migration)
            self.assertEqual(sim.evaluate('trust_C', inputs), N)

    def test_independent_recovery(self):
        self.assertEqual(sim.evaluate('A',sim.restored),Y)
        self.assertEqual(sim.evaluate('A',dict(sim.restored,independent_root=N)),N)
        self.assertEqual(sim.evaluate('A',dict(sim.restored,independent_root=U)),U)

    def test_alternative_path(self):
        self.assertEqual(sim.evaluate('B',sim.failed),Y)
        self.assertEqual(sim.evaluate('B',dict(sim.failed,alternate_assumption=N)),N)
        self.assertEqual(sim.evaluate('B',dict(sim.failed,alternate_binding=U)),U)

    def test_missing_evidence(self):
        inputs = dict(sim.baseline)
        del inputs['proof_A']
        self.assertEqual(sim.evaluate('A',inputs),U)

    def test_proof_validity_not_sufficient(self):
        self.assertEqual(sim.failed['proof_C'],Y)
        self.assertEqual(sim.evaluate('C',sim.failed),N)

    def test_cycle_rejected(self):
        sim.G['test_cycle'] = ('AND',('test_cycle',))
        try:
            with self.assertRaises(ValueError):
                sim.evaluate('test_cycle',{})
        finally:
            del sim.G['test_cycle']

    def test_release_policy_exhaustive(self):
        for states in itertools.product(('satisfied','unresolved','unsatisfied'),repeat=len(MANDATORY_REQUIREMENTS)):
            evidence = dict(zip(MANDATORY_REQUIREMENTS,states))
            self.assertEqual(evaluate_release(evidence)['authorized'], all(s=='satisfied' for s in states))

    def test_release_missing_and_unknown(self):
        for requirement in MANDATORY_REQUIREMENTS:
            evidence = dict.fromkeys(MANDATORY_REQUIREMENTS,'satisfied')
            del evidence[requirement]
            self.assertFalse(evaluate_release(evidence)['authorized'])
            evidence[requirement] = 'unexpected'
            self.assertFalse(evaluate_release(evidence)['authorized'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
