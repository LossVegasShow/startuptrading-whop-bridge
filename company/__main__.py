"""python -m company <command>

  list              every registered agent and what it needs
  run <agent> ...   run one or more agents now
  daily             the Chief of Staff's morning: desks in order, then the brief
  nightly           Data Plumber, Search Desk, Publisher checks, Ops Sentinel (and Sunday's Fact Keeper audit)

Without ANTHROPIC_API_KEY the model desks record a "skipped" run and the rest still work.
Without AGENTS_URL and AGENTS_TOKEN results are only written to company/runs/.
"""
import sys

from . import agents  # noqa: F401  (registers the agents)
from .agents.command import run_day, run_night
from .runtime import REGISTRY, Ctx, make_client, run_agent


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == 'list':
        for s in REGISTRY.values():
            print(f'{s.id:20} needs: {", ".join(s.needs) or "nothing"} · {s.schedule}')
        return 0
    ctx = Ctx(client=make_client())
    if cmd == 'run':
        unknown = [a for a in rest if a not in REGISTRY]
        if unknown or not rest:
            print('Unknown agent(s): ' + ', '.join(unknown or ['(none given)']), file=sys.stderr)
            return 2
        results = {a: run_agent(a, ctx) for a in rest}
    elif cmd == 'daily':
        results = run_day(ctx)
    elif cmd == 'nightly':
        results = run_night(ctx)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    for aid, r in results.items():
        print(f'{aid:20} {r.status:8} {r.summary}')
    # A failed desk shows up in the control room and the Ops Sentinel; the job itself stays green
    # unless everything failed, so one broken desk doesn't hide the others' results.
    return 1 if results and all(r.status == 'failed' for r in results.values()) else 0


if __name__ == '__main__':
    sys.exit(main())
