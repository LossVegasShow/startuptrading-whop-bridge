"""Talk to the agent control room in the activation app (/admin/agents).

Two jobs, both optional and both best-effort:
- before a run, fetch the lessons learned from past approvals and rejections,
  so they go into every agent's instructions;
- after a run, post what each agent produced, so it waits in the review queue.

Needs AGENTS_URL (e.g. https://activate.startuptrading.com) and AGENTS_TOKEN.
Without them, or if the app is down, the run carries on and still writes its
files. Standard library only.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT = 20


def _cfg():
    url = os.environ.get('AGENTS_URL', '').rstrip('/')
    tok = os.environ.get('AGENTS_TOKEN', '')
    return (url, tok) if url and tok else (None, None)


def configured():
    return _cfg()[0] is not None


def _call(method, path, payload=None, opener=urllib.request.urlopen):
    url, tok = _cfg()
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url + path, data=data, method=method,
                                 headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json',
                                          'User-Agent': 'startuptrading-agents/1'})
    with opener(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode())


def api(method, path, payload=None, opener=urllib.request.urlopen):
    """Call the control room API. Raises urllib/OS errors; callers decide whether that's fatal."""
    if not configured():
        raise RuntimeError('AGENTS_URL and AGENTS_TOKEN are not set')
    return _call(method, path, payload, opener=opener)


def fetch_lessons(opener=urllib.request.urlopen, agent_id=''):
    """The lessons block for system prompts, or '' if unavailable."""
    if not configured():
        return ''
    try:
        q = f'?agent_id={urllib.parse.quote(agent_id)}' if agent_id else ''
        return _call('GET', '/api/agents/lessons' + q, opener=opener).get('prompt', '')
    except (urllib.error.URLError, OSError, ValueError):
        return ''


def post_run(agent_id, summary, items=(), status='done', opener=urllib.request.urlopen):
    """Post one run. Returns True if the control room accepted it."""
    if not configured():
        return False
    try:
        _call('POST', '/api/agents/runs', {'agent_id': agent_id, 'summary': summary, 'status': status,
                                           'items': list(items)[:200]}, opener=opener)
        return True
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _pack_body(i):
    p = i.get('pack') or {}
    b = i['brief']
    parts = [f"Status: {i['status']} · pillar: {b.get('pillar', '')} · CTA: {b.get('call_to_action', '')}",
             f"Record this: {b.get('record_this', '')}"]
    if i.get('issues'):
        parts.append('Compliance notes:\n' + '\n'.join(f'- {x}' for x in i['issues']))
    if p:
        parts += [f"YOUTUBE TITLE\n{p.get('youtube_title', '')}", f"YOUTUBE DESCRIPTION\n{p.get('youtube_description', '')}",
                  f"SHORT SCRIPT\n{p.get('shorts_script', '')}",
                  'X POSTS\n' + '\n\n'.join(p.get('x_posts', [])),
                  f"EMAIL\nSubject: {p.get('email_subject', '')}\n\n{p.get('email_body', '')}"]
    return '\n\n'.join(parts)


def report_weekly(result, opener=urllib.request.urlopen):
    """Post a weekly marketing run (pipeline.run's result). Returns how many posts were accepted."""
    if not configured():
        return 0
    ok = 0
    r = result.get('research') or {}
    ok += post_run('researcher', f"{len(r.get('competitor_moves', []))} competitor moves, "
                                 f"{len(r.get('audience_questions', []))} audience questions", opener=opener)
    ok += post_run('strategist', f"Week of {result['date']}: {result['theme']}", opener=opener)
    items = result.get('items', [])
    ok += post_run('copywriter', f"{len(items)} content packs written", [
        {'kind': 'content-pack', 'title': i['brief']['title'], 'body': _pack_body(i)} for i in items], opener=opener)
    flagged = sum(i['status'] != 'ready_for_review' for i in items)
    ok += post_run('compliance', f'Reviewed {len(items)} packs, {flagged} need changes', opener=opener)
    if result.get('kpis'):
        ok += post_run('analyst', result['kpis'].get('summary', '')[:500], opener=opener)
    if result.get('outreach'):
        ok += post_run('outreach', f"{len(result['outreach'])} outreach items", [
            {'kind': 'pitch', 'title': str(o.get('name') or o.get('prospect', {}).get('name') or 'Outreach pitch'),
             'body': o} for o in result['outreach'] if o.get('status') != 'failed'], opener=opener)
    if result.get('clips'):
        ok += post_run('clip-desk', f"{len(result['clips'])} clip picks", [
            {'kind': 'clip', 'title': str(c.get('title') or c.get('name') or 'Clip'), 'body': c}
            for c in result['clips'] if c.get('status') != 'failed'], opener=opener)
    return ok
