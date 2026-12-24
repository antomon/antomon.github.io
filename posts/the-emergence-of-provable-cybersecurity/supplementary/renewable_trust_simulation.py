from enum import Enum

class Status(str, Enum):
    YES = 'satisfied'
    NO = 'unsatisfied'
    OPEN = 'unresolved'

Y, N, U = Status.YES, Status.NO, Status.OPEN

def all_of(*xs):
    return N if N in xs else U if U in xs else Y

def any_of(*xs):
    return Y if Y in xs else U if U in xs else N

# Each node is either an external evidence input or an AND/OR gate.
G = {
    'primary_path': ('AND', ('primary_assumption', 'primary_binding')),
    'alternate_path': ('AND', ('alternate_assumption', 'alternate_binding')),
    'recovery_A': ('AND', ('independent_root', 'migration_A')),
    'recovery_C': ('AND', ('primary_assumption', 'migration_C')),
    'A': ('AND', ('proof_A', 'environment_A', 'trust_A')),
    'B': ('AND', ('proof_B', 'environment_B', 'trust_B')),
    'C': ('AND', ('proof_C', 'environment_C', 'trust_C')),
    'D': ('AND', ('proof_D', 'environment_D', 'alternate_path')),
    'trust_A': ('OR', ('primary_path', 'recovery_A')),
    'trust_B': ('OR', ('primary_path', 'alternate_path')),
    'trust_C': ('OR', ('primary_path', 'recovery_C')),
}

def evaluate(node, inputs, stack=()):
    if node in stack:
        raise ValueError(f'Cycle at {node}')
    if node not in G:
        return inputs.get(node, U)
    op, deps = G[node]
    values = [evaluate(d, inputs, stack + (node,)) for d in deps]
    return {'AND': all_of, 'OR': any_of}[op](*values)

systems = ('A', 'B', 'C', 'D')
baseline = {k: Y for k in (
    'primary_assumption', 'primary_binding', 'alternate_assumption',
    'alternate_binding', 'independent_root',
    *(f'proof_{s}' for s in systems),
    *(f'environment_{s}' for s in systems),
)}
baseline.update(migration_A=N, migration_C=N)
uncertain = dict(baseline, primary_assumption=U)
failed = dict(uncertain, primary_assumption=N)
restored = dict(failed, migration_A=Y, migration_C=Y)
stages = {'Baseline': baseline, 'Under review': uncertain,
          'Assumption rejected': failed, 'Migration evaluated': restored}
results = {stage: [evaluate(s, inputs) for s in systems]
           for stage, inputs in stages.items()}
assert list(results.values()) == [[Y,Y,Y,Y], [U,Y,U,Y], [N,Y,N,Y], [Y,Y,N,Y]]
assert all(inputs[f'proof_{s}'] == Y for inputs in stages.values() for s in systems)
if __name__ == '__main__':
    for stage, values in results.items():
        print(stage, *(v.value for v in values), sep=' | ')
