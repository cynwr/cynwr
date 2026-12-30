"""Reference execution kernel. No network, model, database or scheduler dependencies."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

class Kind(str, Enum):
    COMPANY = 'company'
    VACANCY = 'vacancy'
    DOSSIER = 'vacancy_dossier'
    PERSON = 'person'
    RECOMMENDATION = 'recommendation'

class Operation(str, Enum):
    DISCOVER_COMPANIES = 'discover_companies'
    DISCOVER_VACANCIES = 'discover_vacancies'
    INVESTIGATE = 'investigate'
    PEOPLE = 'discover_people'
    RECOMMEND = 'recommend'

@dataclass(frozen=True)
class Record:
    kind: Kind
    id: str
    source: str
    url: str
    facts: dict = field(default_factory=dict)

@dataclass(frozen=True)
class Contract:
    operation: Operation
    task_id: int | None
    input_kind: Kind | None
    output_kind: Kind
    count: int
    input_count: int | None = None
    required_fields: tuple[str, ...] = ()
    verified_only: bool = False
    preserve_ids: bool = False

@dataclass(frozen=True)
class Procedure:
    inputs: tuple[Kind | None, ...]
    output: Kind
    run: Callable[[tuple[Record, ...], Contract], tuple[Record, ...]]

@dataclass(frozen=True)
class Result:
    status: str
    records: tuple[Record, ...]
    trace: tuple[str, ...]
    reason: str = ''

class Engine:

    def __init__(self, registry, resolve, persist):
        self.registry, self.resolve, self.persist = (registry, resolve, persist)

    def execute(self, c: Contract) -> Result:
        trace = []
        records = ()

        def finish(status, reason=''):
            result = Result(status, records, tuple(trace), reason)
            try:
                self.persist(c, result)
            except Exception as e:
                return Result('failed', records, tuple(trace), f'persistence: {type(e).__name__}')
            return result
        try:
            trace.append('validate_contract')
            if not isinstance(c.operation, Operation) or not isinstance(c.output_kind, Kind) or type(c.count) is not int or (c.count < 1):
                raise ValueError('invalid contract')
            p = self.registry[c.operation]
            if c.input_kind not in p.inputs or c.output_kind != p.output:
                raise ValueError('incompatible procedure')
            trace.append('resolve_inputs')
            inputs = tuple(self.resolve(c.task_id)) if c.task_id is not None else ()
            if c.input_kind is not None and (not inputs or any((r.kind != c.input_kind for r in inputs))):
                raise ValueError('missing or incompatible referenced records')
            if c.input_kind is None and inputs:
                raise ValueError('unexpected input records')
            if c.input_count is not None and len(inputs) != c.input_count:
                raise ValueError('input count mismatch')
            if len({r.id for r in inputs}) != len(inputs):
                raise ValueError('duplicate input IDs')
            trace.append('execute_registered_procedure')
            candidates = tuple(p.run(inputs, c))
            trace.append('validate_output')
            accepted = []
            seen = set()
            for r in candidates:
                if r.kind != c.output_kind or not r.id or (not r.source) or (not r.url) or (r.id in seen):
                    continue
                if c.preserve_ids and r.id not in {x.id for x in inputs}:
                    continue
                if c.verified_only and (not (r.facts.get('active') is True and r.facts.get('last_verified_active') and r.facts.get('board_key'))):
                    continue
                if any((k not in r.facts for k in c.required_fields)):
                    continue
                if c.operation == Operation.INVESTIGATE and (not r.facts.get('description_evidence')):
                    continue
                seen.add(r.id)
                accepted.append(r)
            records = tuple(accepted[:c.count])
            trace.append('persist_result')
            return finish('complete' if len(records) == c.count else 'partial' if records else 'incomplete', '' if len(records) == c.count else f'{len(records)}/{c.count} validated records')
        except (ValueError, KeyError) as e:
            return finish('blocked', str(e))
        except Exception as e:
            return finish('failed', type(e).__name__)
