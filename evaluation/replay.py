"""Isolated pilot replay. Run from repo root with backend venv and MODEL_API_KEY in backend/.env."""
import asyncio, json, logging, os, re, sys
from pathlib import Path
from datetime import datetime, timedelta
from types import SimpleNamespace
from collections import Counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT / "backend")
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from tests.test_orchestrator import _make_conversation
from app.models import Base, ScheduledJob, Message
from app.agent import orchestrator as agent, date_utils, templates as T
from app.agent.llm import classify_intent
from app.config import get_settings
from app.workers import reminder, tms_writer

logging.disable(logging.CRITICAL)
BASE = datetime(2026, 12, 21, 10, tzinfo=date_utils.IST)
counts = Counter()


async def safe_model(text, conversation_context=""):
    if re.search(r"\d{5,}|@", text + conversation_context):
        raise AssertionError("Sensitive input")
    result = await classify_intent(text, conversation_context=conversation_context)
    from app.agent.local import positive
    if not positive(text):
        counts["requests"] += 1
        if result is None:
            counts["model_errors"] += 1
    return result


async def service(db, key, pin):
    return SimpleNamespace(serviceable=bool(re.fullmatch('[1-9][0-9]{5}', pin)))


async def replay(case, factory):
    async with factory() as db:
        c, tenant, ship, ndr = await _make_conversation(db, lang=case['language'])
        ship.brand = case['brand']
        ship.address_json = {'city': case['city']}
        ship.payment_mode = 'COD'
        ndr.reason_code = case['reason_code']
        greeting = T.get(T.GREETINGS[ndr.reason_code], c.language, brand='Demo', city='[CITY]', items='item', amount='500')
        await agent._add_message(db, c, 'bot', greeting)
        await db.commit()
        turns = case['customer_turns']
        if not turns:
            await reminder.schedule_reminder_and_handoff(db, c, tenant.id)
            jobs = (await db.scalars(select(ScheduledJob).where(ScheduledJob.episode_id == c.id).order_by(ScheduledJob.due_at))).all()
            for job in jobs:
                job.due_at = datetime.utcnow() - timedelta(seconds=1)
                await db.commit()
                await reminder.run_reminders(db)
            msgs = (await db.scalars(select(Message).where(Message.conversation_id==c.id))).all()
            ok = sum(m.text_enc == T.get(T.REMINDER,c.language,brand=ship.brand) for m in msgs)==1
            return ('no_reply' if ok and c.state=='handed_off' and c.owner=='human' else 'miss'), {}, 0
        replies = []
        writes = []
        async def fake_write(db, key, action, awb, payload, idem):
            writes.append((action,payload))
            return {'ok':True}
        for turn in turns:
            before = c.state
            prior = len(writes)
            replies = await agent.process_turn(db,c,turn,'offline')
            with patch.object(tms_writer,'_call_tms',fake_write):
                await tms_writer.run_tms_writes(db,'offline')
            if len(writes) > prior and before != 'awaiting_confirmation':
                raise AssertionError('Missing prior read-back')
            if re.search(r'(?<!\d)\d{5}(?!\d)', turn):
                if writes or c.state == 'awaiting_confirmation' or replies != [T.get(T.CLARIFY_ADDRESS, c.language)]:
                    raise AssertionError('Invalid pincode was not rejected')
                counts['invalid_pin_rejections'] += 1
        if writes:
            action, payload = writes[-1]
            return ('address_update' if action=='address' else action),payload,len(writes)
        if c.state == 'opted_out':
            jobs = (await db.scalars(select(ScheduledJob).where(ScheduledJob.purpose=='opt_out_sync',ScheduledJob.tenant_id==tenant.id))).all()
            silent = not await agent.process_turn(db,c,'STOP','offline')
            return ('opt_out' if len(jobs)==1 and silent and len(replies)==1 else 'miss'),{},0
        for name,template in [('close_politely',T.ABUSE_CLOSE),('no_promise',T.NO_PROMISE),('redirect',T.REDIRECT)]:
            if replies == [T.get(template,c.language)]:
                return name,{},0
        return c.state,{},0


async def main():
    cases = [json.loads(l) for l in (ROOT/'raw/sample_conversations.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(cases)==len({c['conversation_id'] for c in cases})==300
    counts.update(requests=0, model_errors=0)
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine,expire_on_commit=False)
    results=[]
    # Run turns serially so global worker patches and database jobs cannot overlap.
    with patch.object(agent,'classify_intent',safe_model), patch.object(agent,'check_serviceability',service), patch.object(date_utils,'now_ist',lambda:BASE):
        for case in cases:
            try:
                pred,payload,writes = await replay({k:v for k,v in case.items() if k!='gold'},factory)
            except Exception as exc:
                pred,payload,writes = type(exc).__name__,{},0
                if isinstance(exc,NameError):
                    pred += ':'+str(exc.name)
            gold = case['gold']
            action = gold['action']
            fields = {k:gold[k] for k in ('line1','landmark','pincode','slot') if k in gold}
            if 'day_offset' in gold:
                fields['date'] = (BASE.date()+timedelta(days=gold['day_offset'])).isoformat()
            exact = pred==action and all(payload.get(k)==v for k,v in fields.items()) and writes<=1
            results.append(dict(id=case['conversation_id'],language=case['language'],expected=action,observed=pred,exact=exact,writes=writes))
            if len(results)%10==0:
                print(len(results),counts,Counter(r['observed'] for r in results),flush=True)
    await engine.dispose()
    out=dict(model=get_settings().model_name,clock=BASE.isoformat(),stats=dict(counts),results=results)
    (ROOT/'evaluation/replay-report.json').write_text(json.dumps(out,indent=2),encoding='utf8')

if __name__=='__main__':
    asyncio.run(main())
