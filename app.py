"""StartUpTrading integration: one member activation experience, separate secure licensing engine.
Works with a Whop link and verified buyer email; embedded Whop SSO adapter is NOT claimed.
"""
import asyncio,hashlib,hmac,json,os,secrets, smtplib,ssl,time,base64
import datetime as dt
import re
from urllib.parse import urlencode
import httpx
from email.message import EmailMessage
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlsplit
from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import FileResponse,HTMLResponse,RedirectResponse,JSONResponse,Response
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from config import Config,INDICATORS,EVENTS,PLANS
from store import connect,customer,audit,request_crm_sync
from engine import Engine
from clients import membership_entitlement,IntegrationError
from diagnostics import run_checks
from member_lookup import resolve_member, verified_subscription_by_member
from customer_communications import process_pending
import lifecycle
import returning_member
import attention
import alerts
import lifecycle_emails
import agent_control
from purchaser_intake import handle_queued_event, import_membership, failed_event_state
from security import verify_webhook,hash_token,require_admin
import customer_errors
import email_templates
import controls
import acquisition
import product_files
import ga4_data
import overlay
import discord_ops

cfg=Config(); engine=Engine(cfg)
ROOT=Path(__file__).parent

CODES_PER_DAY=10

def purge_expired(db):
    """Delete expired sign-in state, sessions and invites (anyone can create OAuth state rows)."""
    now=int(time.time())
    for table in ('oauth_states','admin_test_oauth_states','sessions','admin_test_sessions'):
        db.execute(f'DELETE FROM {table} WHERE expires_at<?',(now,))
    db.execute('DELETE FROM invites WHERE expires_at<?',(now-86400*30,))

def issue_code(db,cid,purpose,email):
    now=int(time.time()); old=db.execute('SELECT requested_at FROM codes WHERE customer_id=? AND purpose=?',(cid,purpose)).fetchone()
    if old and now-old['requested_at']<60: raise HTTPException(429,'Wait a minute before requesting another code')
    # Daily cap: with 5 guesses per code, unlimited codes would still allow slow
    # guessing, and would let a member send code emails to any inbox repeatedly.
    sent=db.execute("SELECT COUNT(*) AS n FROM audit WHERE customer_id=? AND action='code_requested' AND details=? AND at>?",
                    (cid,purpose,now-86400)).fetchone()['n']
    if sent>=CODES_PER_DAY: raise HTTPException(429,'Too many codes requested today; try again tomorrow or contact support')
    code=f'{secrets.randbelow(1000000):06}'
    digest=hmac.new(cfg.admin_password.encode(),f'{cid}:{purpose}:{code}'.encode(),hashlib.sha256).hexdigest()
    db.execute('INSERT OR REPLACE INTO codes(customer_id,purpose,code_hash,target_email,expires_at,attempts,requested_at) VALUES(?,?,?,?,?,0,?)',
               (cid,purpose,digest,email,now+600,now))
    audit(db,cid,'code_requested',purpose)
    return code

def verify_code(db,cid,purpose,code):
    row=db.execute('SELECT * FROM codes WHERE customer_id=? AND purpose=?',(cid,purpose)).fetchone()
    if not row or row['expires_at']<time.time() or row['attempts']>=5: return False
    db.execute('UPDATE codes SET attempts=attempts+1 WHERE customer_id=? AND purpose=?',(cid,purpose))
    expected=hmac.new(cfg.admin_password.encode(),f'{cid}:{purpose}:{code}'.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,row['code_hash']): return False
    db.execute('DELETE FROM codes WHERE customer_id=? AND purpose=?',(cid,purpose))
    audit(db,cid,'code_verified',purpose)
    return True

def deliver_code(email,code):
    if cfg.debug_otp and cfg.public_base_url.startswith('http://127.0.0.1:'):
        print(f'LOCAL TEST OTP for {email}: {code}',flush=True)
        return
    if cfg.resend_api_key:
        if not cfg.resend_from:
            raise HTTPException(503,'Resend sender not configured. Please contact support.')
        # Render's free tier blocks common SMTP ports; HTTPS email delivery
        # works without opening network ports. The sender must be verified.
        payload={'from':cfg.resend_from,'to':[email],
                 'subject':f'{code} is your StartUpTrading activation code',
                 'text':f'Your StartUpTrading activation code is {code}. It expires in 10 minutes. If you did not request it, ignore this email.',
                 'html':email_templates.code_email(code,cfg.support_email)}
        email_templates.with_reply_to(payload,cfg)
        try:
            with httpx.Client(timeout=12) as client:
                response=client.post('https://api.resend.com/emails',json=payload,
                    headers={'Authorization':'Bearer '+cfg.resend_api_key})
            if response.status_code not in (200,201,202):
                raise HTTPException(503,'Email delivery is temporarily unavailable')
        except httpx.RequestError:
            raise HTTPException(503,'Email delivery is temporarily unavailable')
        return
    if not all([cfg.smtp_host,cfg.smtp_from]): raise HTTPException(503,'Email service not configured. Please contact support.')
    msg=EmailMessage();msg['Subject']=f'{code} is your StartUpTrading activation code';msg['From']=cfg.smtp_from;msg['To']=email
    msg.set_content(f'Your StartUpTrading activation code is {code}. It expires in 10 minutes. If you did not request it, ignore this email.')
    msg.add_alternative(email_templates.code_email(code,cfg.support_email),subtype='html')
    try:
        if cfg.smtp_port==465:
            with smtplib.SMTP_SSL(cfg.smtp_host,cfg.smtp_port,timeout=12) as server:
                if cfg.smtp_username: server.login(cfg.smtp_username,cfg.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(cfg.smtp_host,cfg.smtp_port,timeout=12) as server:
                server.starttls(context=ssl.create_default_context())
                if cfg.smtp_username: server.login(cfg.smtp_username,cfg.smtp_password)
                server.send_message(msg)
    except (OSError,smtplib.SMTPException): raise HTTPException(503,'Email delivery is temporarily unavailable')

def session_customer(request):
    token=request.cookies.get('sut_session','')
    if len(token)<30: raise HTTPException(403,'Use your private activation invitation')
    with connect(cfg) as db:
        row=db.execute('SELECT customer_id FROM sessions WHERE token_hash=? AND expires_at>?',(hash_token(token),int(time.time()))).fetchone()
        if not row: raise HTTPException(403,'Activation session has expired')
        c=customer(db,row['customer_id'])
    return c,token

def csrf(token): return hashlib.sha256(('csrf:'+token).encode()).hexdigest()
def check_csrf(request,token,provided):
    if not hmac.compare_digest(csrf(token),provided): raise HTTPException(403,'Invalid form security token')

def site_links():
    return {'support_email':cfg.support_email,'discord_url':cfg.discord_url,'checkout_url':cfg.checkout_url,
            'whop_hub_url':cfg.whop_hub_url,'setup_url':cfg.indicator_setup_url,
            'welcome_video_url':getattr(cfg,'welcome_video_url',''),
            'affiliate':cfg.affiliate_url or 'https://ninjatrader.com/'}

def page(request,template,status_code=200,**kw):
    # GTM only on customer-facing pages: never on admin pages.
    gtm=cfg.gtm_container_id if re.fullmatch(r'GTM-[A-Z0-9]{4,12}',cfg.gtm_container_id or '') and \
        not request.url.path.startswith('/admin') else ''
    return templates.TemplateResponse(request,template,{'site':site_links(),'analytics_gtm':gtm,**kw},status_code=status_code)

def render_error(request,key,status):
    title,body,action=customer_errors.MESSAGES[key]
    return page(request,'error.html',status_code=status,status=status,key=key,title=title,body=body,action=action)

async def event_worker():
    # One worker process only (Render Docker default is one Uvicorn worker).
    # Durable queued events and periodic reconciliation recover from missed webhooks.
    # First pass a minute after startup, not a full interval later: a free Render
    # instance can spin down before 15 idle minutes pass, so the work would never run.
    first=True
    while True:
        await asyncio.sleep(60 if first else max(30,cfg.poll_seconds))
        first=False
        try:
            with connect(cfg) as db:
                queue=[dict(r) for r in db.execute("SELECT * FROM webhook_events WHERE state IN ('queued','retry') ORDER BY received_at LIMIT 50")]
            for event in queue:
                try:
                    state=await handle_queued_event(cfg,engine.whop,engine,event)
                    with connect(cfg) as db:
                        db.execute('UPDATE webhook_events SET state=?,last_error=NULL WHERE webhook_id=?',
                                   (state,event['webhook_id']))
                except Exception as exc:
                    failed=failed_event_state(cfg,event,exc)
                    with connect(cfg) as db:
                        db.execute('UPDATE webhook_events SET state=?,last_error=? WHERE webhook_id=?',
                                   (failed,str(exc)[:130],event['webhook_id']))
            with connect(cfg) as db:
                ids=[r['id'] for r in db.execute('SELECT id FROM customers ORDER BY updated_at ASC LIMIT 100').fetchall()]
            for cid in ids:
                try:await engine.reconcile(cid)
                except Exception as exc:
                    with connect(cfg) as db:audit(db,cid,'reconcile_retry_needed',str(exc)[:140])
            with connect(cfg) as db:
                purge_expired(db)
                lifecycle_emails.schedule_reminders(db)
            await process_pending(cfg)
            try:await acquisition.refresh_payments(cfg,connect)
            except Exception:pass
            try:await acquisition.ga_sync(cfg,connect)
            except Exception:pass
            with connect(cfg) as db:issues=attention.find_issues(db,cfg)
            await alerts.notify(cfg,lambda:connect(cfg),issues)
        except Exception: pass

async def agent_clock():
    """Starts the agent company's GitHub workflows on time (see scheduler.py). Checks every minute."""
    import scheduler
    while True:
        await asyncio.sleep(60)
        if not cfg.github_dispatch_token:continue
        try:await asyncio.to_thread(scheduler.tick,lambda:connect(cfg),cfg.github_repo,cfg.github_dispatch_token)
        except Exception:pass

async def discord_clock():
    """Publishes approved Discord posts when due and takes the daily head count. Needs DISCORD_BOT_TOKEN."""
    while True:
        await asyncio.sleep(60)
        if not cfg.discord_bot_token:continue
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                await discord_ops.publish_due(cfg,connect,client)
                await discord_ops.live_numbers(cfg,connect,client,max_age=6*3600)
        except Exception:pass

@asynccontextmanager
async def lifespan(app):
    with connect(cfg):pass
    task=asyncio.create_task(event_worker()) if cfg.run_reconciler else None
    clock=asyncio.create_task(agent_clock())
    discord_task=asyncio.create_task(discord_clock())
    yield
    if task:task.cancel()
    clock.cancel();discord_task.cancel()

app=FastAPI(title='StartUpTrading Licensing Bridge',docs_url=None,redoc_url=None,lifespan=lifespan)
app.mount('/static',StaticFiles(directory=str(ROOT/'static')),name='static')
templates=Jinja2Templates(directory=str(ROOT/'templates'))
templates.env.filters['utc']=lambda ts:time.strftime('%Y-%m-%d %H:%M',time.gmtime(int(ts))) if ts else '—'
customer_errors.install(app,lambda request,key,status:render_error(request,key,status))

# Paths that must keep answering on every hostname: Whop webhooks and the OAuth
# callback (Whop may still deliver to the old address during the switch), and
# health checks.
CANONICAL_EXEMPT=('/webhooks','/health','/oauth/callback')

def canonical_target(request):
    """URL on PUBLIC_BASE_URL to redirect to, or None to serve the request here."""
    base=cfg.public_base_url
    if not (cfg.canonical_redirect and base.startswith('https://')):return None
    if request.method not in ('GET','HEAD') or request.url.path.startswith(CANONICAL_EXEMPT):return None
    want=urlsplit(base).netloc.lower()
    host=request.headers.get('host','').lower()
    if not host or host==want:return None
    query=('?'+request.url.query) if request.url.query else ''
    return base+request.url.path+query

@app.middleware('http')
async def canonical_host(request,call_next):
    target=canonical_target(request)
    # 302, not 301: a permanent redirect would be cached by browsers and hard
    # to undo if the setting is ever changed.
    if target:return RedirectResponse(target,status_code=302)
    return await call_next(request)

@app.middleware('http')
async def secure_headers(request,call_next):
    resp=await call_next(request)
    resp.headers['Cache-Control']='public, max-age=86400' if request.url.path.startswith('/static/brand/') else 'no-store';resp.headers['Referrer-Policy']='same-origin'
    resp.headers['X-Content-Type-Options']='nosniff'
    # The live overlay may be framed by our own control room (its preview); nothing else is framable.
    framable=request.url.path=='/static/overlay/live.html'
    resp.headers['X-Frame-Options']='SAMEORIGIN' if framable else 'DENY'
    # Google Tag Manager / GA4 hosts are allowed only when a container is configured.
    g=bool(cfg.gtm_container_id) and not request.url.path.startswith('/admin')
    gs=' https://www.googletagmanager.com' if g else ''
    gc=' https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com' if g else ''
    resp.headers['Content-Security-Policy']=(f"default-src 'self'; img-src 'self' data:{gs}{' https://*.google-analytics.com' if g else ''}; "
        f"style-src 'self'; script-src 'self'{gs}; connect-src 'self'{gc}; frame-ancestors {"'self'" if framable else "'none'"}; base-uri 'self'; form-action 'self'")
    resp.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=(), payment=()'
    if cfg.public_base_url.startswith('https://'):
        # Tell browsers to only ever use HTTPS for this host (not subdomains).
        resp.headers['Strict-Transport-Security']='max-age=31536000'
    return resp

# Members-only product downloads (files stored privately in the database; see product_files.py).
@app.get('/downloads/{filename}')
def download(request:Request,filename:str):
    if not product_files.registered(filename):raise HTTPException(404,'Not found')
    token=request.cookies.get('sut_session','')
    c=None
    if len(token)>=30:
        with connect(cfg) as db:
            row=db.execute('SELECT customer_id FROM sessions WHERE token_hash=? AND expires_at>?',(hash_token(token),int(time.time()))).fetchone()
            c=customer(db,row['customer_id']) if row else None
    if not c:
        # Sign in with Whop first, then come straight back to this download.
        resp=RedirectResponse('/oauth/login',303)
        resp.set_cookie(product_files.NEXT_COOKIE,'/downloads/'+filename,max_age=900,httponly=True,
                        secure=cfg.public_base_url.startswith('https://'),samesite='lax')
        return resp
    if c['status']!='eligible':
        # Only an active paid membership downloads the tools (never the free community).
        return render_error(request,'no_membership',403)
    with connect(cfg) as db:
        content=product_files.fetch(db,filename)
        if content is not None:audit(db,c['id'],'product_download',filename)
    if content is None:raise HTTPException(503,'This download is being prepared. Please contact support.')
    return Response(content,media_type='application/zip',headers={
        'Content-Disposition':f'attachment; filename="{filename}"','Cache-Control':'private, no-store'})

@app.get('/admin/products',response_class=HTMLResponse)
def admin_products(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:files=product_files.status(db)
    return page(request,'admin_products.html',files=files,base=cfg.public_base_url,message='')

@app.post('/admin/products',response_class=HTMLResponse)
async def admin_products_upload(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    messages=[]
    for key in form:
        f=form[key]
        if hasattr(f,'read') and getattr(f,'filename',''):
            data=await f.read(product_files.MAX_BYTES+1)
            with connect(cfg) as db:
                ok,msg=product_files.store(db,f.filename.rsplit('/',1)[-1].rsplit('\\',1)[-1],data)
                if ok:audit(db,None,'product_file_uploaded',msg[:200])
            messages.append(('OK: ' if ok else 'Refused: ')+msg)
    with connect(cfg) as db:files=product_files.status(db)
    return page(request,'admin_products.html',files=files,base=cfg.public_base_url,message=' · '.join(messages) or 'No file selected')

@app.get('/health')
def health():
    with connect(cfg) as db:paused=bool(controls.breaker(db))
    return {'status':'ok','mode':{'off':'observe_only','allowlist':'allowlist_only','all_members':'all_members'}[controls.mode(cfg)],
            'circuit_breaker':'tripped' if paused else 'ok',
            'whop_configured':bool(cfg.whop_api_key),'webhook_configured':bool(cfg.whop_webhook_secret),
            'ninjatrader_configured':bool(cfg.nt_cid and cfg.nt_sec), 'reconciler_enabled':cfg.run_reconciler,
            'public_host':urlsplit(cfg.public_base_url).netloc,'canonical_redirect':cfg.canonical_redirect}

@app.get('/',response_class=HTMLResponse)
def index(request:Request):
    resp=page(request,'index.html',indicators=INDICATORS,affiliate=cfg.affiliate_url,admin_preview_enabled=cfg.admin_test_enabled and preview_allowlist_configured())
    # Anonymous acquisition data handed over by links from startuptrading.com
    # (tracking.js sutHandoff). Kept through Whop sign-in, stored once per membership.
    handoff=acquisition.parse_handoff(request.query_params)
    if handoff:
        resp.set_cookie(acquisition.ATTR_COOKIE,acquisition.cookie_value(handoff),max_age=2*86400,httponly=True,
                        secure=cfg.public_base_url.startswith('https://'),samesite='lax')
    return resp


def preview_allowlist_configured():
    return cfg.admin_test_user_id.startswith('user_') or ('@' in cfg.admin_test_email and len(cfg.admin_test_email)<255)

def preview_identity_matches(userid,email,email_verified):
    id_ok=cfg.admin_test_user_id.startswith('user_') and hmac.compare_digest(userid,cfg.admin_test_user_id)
    email_ok=bool('@' in cfg.admin_test_email and email_verified is True and
                  hmac.compare_digest(email,cfg.admin_test_email))
    return id_ok or email_ok

def admin_test_authorized(request:Request):
    # This independent preview session cannot be used as a paying customer session.
    if not cfg.admin_test_enabled or not preview_allowlist_configured():
        raise HTTPException(404, 'Admin preview disabled')
    token=request.cookies.get('sut_admin_preview','')
    if len(token)<30:
        raise HTTPException(403, 'Admin preview requires Whop sign-in')
    with connect(cfg) as db:
        row=db.execute('SELECT whop_user_id,verified_email FROM admin_test_sessions WHERE token_hash=? AND expires_at>?',
                       (hash_token(token),int(time.time()))).fetchone()
    if not row or not preview_identity_matches(row['whop_user_id'],row['verified_email'] or '',bool(row['verified_email'])):
        raise HTTPException(403, 'Admin preview session invalid')
    return token

@app.get('/admin-test/login')
def admin_test_login():
    if not (cfg.admin_test_enabled and preview_allowlist_configured()):
        raise HTTPException(404, 'Admin preview disabled')
    if not (cfg.whop_client_id and cfg.whop_client_secret):
        raise HTTPException(503, 'Whop OAuth not configured')
    state=secrets.token_urlsafe(32); verifier=secrets.token_urlsafe(40); nonce=secrets.token_urlsafe(32)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    with connect(cfg) as db:
        db.execute('INSERT INTO admin_test_oauth_states(state_hash,verifier,nonce,expires_at) VALUES(?,?,?,?)',
                   (hash_token(state),verifier,nonce,int(time.time())+600))
    url='https://api.whop.com/oauth/authorize?'+urlencode({
        'response_type':'code','client_id':cfg.whop_client_id,
        'redirect_uri':cfg.public_base_url+'/oauth/callback',
        'scope':'openid profile email','state':state,'nonce':nonce,
        'code_challenge':challenge,'code_challenge_method':'S256'})
    return RedirectResponse(url,302)

@app.get('/admin-test/diagnostics')
async def admin_test_diagnostics(request:Request):
    # Allowlisted, OAuth-verified admin only. Read-only by construction.
    admin_test_authorized(request)
    results=await run_checks(cfg)
    return JSONResponse(results,headers={'Cache-Control':'no-store'})

@app.get('/admin-test/member-lookup')
async def admin_member_lookup(request:Request,member_id:str='',expected_user_id:str=''):
    # Read-only diagnostic for operator; do not return customer emails or secrets.
    admin_test_authorized(request)
    if not member_id:
        raise HTTPException(400,'Supply ?member_id=mber_...')
    try:
        matches=await resolve_member(cfg,member_id,expected_user_id)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    except (IntegrationError,httpx.RequestError,ValueError):
        raise HTTPException(502,'Whop membership lookup unavailable; inspect private logs')
    with connect(cfg) as db:
        for row in matches:
            if not row['membership_id']:continue
            customer_row=db.execute('SELECT id,whop_user_id,verified,status FROM customers WHERE membership_id=?',
                                   (row['membership_id'],)).fetchone()
            row['customer_record_exists']=customer_row is not None
            row['account_link_verified']=bool(customer_row['verified']) if customer_row else False
            row['stored_whop_user_matches']=bool(customer_row and customer_row['whop_user_id']==expected_user_id) if expected_user_id else None
    return JSONResponse({'mode':'READ_ONLY','member_id':member_id,'results':matches,
        'note':'No customer record, email or license has been modified. A missing customer record is expected before intake.'},
        headers={'Cache-Control':'no-store'})


async def admin_intake_target(membership_id,expected_user_id,member_id):
    """Verify a specific subscription using the same Whop list route as the proven lookup.

    Some real memberships have a valid list `variant_id` while their direct-detail
    request fails; switching endpoints here previously broke verified intake.
    """
    if not isinstance(membership_id,str) or not membership_id.startswith('mem_') or len(membership_id)>100:
        raise HTTPException(400,'Enter an actual Whop subscription ID (mem_...)')
    if not isinstance(expected_user_id,str) or not expected_user_id.startswith('user_') or len(expected_user_id)>100:
        raise HTTPException(400,'Enter the expected Whop user ID (user_...)')
    try:
        # Use the exact member_id-filtered route that successfully verified this
        # customer. Never substitute the admin's OAuth identity for the buyer.
        if member_id:
            m=await verified_subscription_by_member(cfg,member_id,membership_id,expected_user_id)
        else:
            # Legacy intake callers retain the prior strict lookup; operators
            # should supply mber_ to use the confirmed working API route.
            m=await engine.whop.find_subscription_for_user(membership_id,expected_user_id)
    except (IntegrationError,httpx.RequestError) as exc:
        raise HTTPException(502,'Whop subscription listing unavailable; check Render logs') from exc
    if m is None:
        raise HTTPException(409,'Subscription not found for expected Whop user')
    from clients import membership_entitlement
    if not membership_entitlement(m):
        raise HTTPException(409,'Membership is not eligible for the approved StartUpTrading product and plan')
    return m

@app.get('/admin-test/intake',response_class=HTMLResponse)
async def admin_intake_form(request:Request,membership_id:str='',expected_user_id:str='',member_id:str=''):
    token=admin_test_authorized(request)
    # No mutation on GET; render existing admin session + double-submit protection.
    from html import escape
    safe_id=escape(membership_id,quote=True)
    safe_uid=escape(expected_user_id,quote=True)
    safe_member=escape(member_id,quote=True)
    html=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Intake verification</title>
    <meta name="viewport" content="width=device-width,initial-scale=1"></head>
    <body style="font:16px system-ui;max-width:670px;margin:4rem auto;padding:1rem">
    <h1>StartUpTrading: purchaser intake verification</h1>
    <p>For a genuine approved Whop subscription only. This creates or checks the customer record in PostgreSQL.
    It never creates indicator licenses, verifies NinjaTrader identity, or sends an activation email.</p>
    <form method="post" action="/admin-test/intake">
      <label>Whop Member ID (mber_)<br><input name="member_id" required maxlength="100" value="{safe_member}" style="width:95%;padding:9px"></label><br><br>
      <label>Subscription ID (mem_)<br><input name="membership_id" required maxlength="100" value="{safe_id}" style="width:95%;padding:9px"></label><br><br>
      <label>Expected Whop user ID (user_)<br><input name="expected_user_id" required maxlength="100" value="{safe_uid}" style="width:95%;padding:9px"></label><br><br>
      <input type="hidden" name="csrf_token" value="{csrf(token)}">
      <button type="submit" style="padding:12px 18px;cursor:pointer">Verify membership and record intake</button>
    </form><p><a href="/admin-test">Back to admin preview</a></p></body></html>'''
    return HTMLResponse(html,headers={'Cache-Control':'no-store'})

@app.post('/admin-test/intake')
async def admin_intake_run(request:Request,csrf_token:str=Form(...),membership_id:str=Form(...),expected_user_id:str=Form(...),member_id:str=Form('')):
    token=admin_test_authorized(request)
    check_csrf(request,token,csrf_token)
    if cfg.license_writes:
        raise HTTPException(409,'Disable license writes before running purchaser intake verification')
    verified_membership=await admin_intake_target(membership_id,expected_user_id,member_id)
    try:
        # Real purchaser-intake path used by signed webhook processing. No license reconcile here.
        imported=await import_membership(cfg,engine.whop,membership_id,verified_membership=verified_membership)
    except (IntegrationError,httpx.RequestError) as exc:
        raise HTTPException(502,'Purchaser intake cannot complete: check Whop email access and server logs') from exc
    if imported.get('state') not in ('created','updated'):
        raise HTTPException(409,'Whop purchaser intake was not eligible to create a record')
    with connect(cfg) as db:
        row=db.execute('SELECT id,membership_id,whop_user_id,verified,buyer_email_verified,nt_email FROM customers WHERE membership_id=?',
                       (membership_id,)).fetchone()
        license_count=db.execute('SELECT COUNT(*) FROM licenses WHERE customer_id=?',(row['id'],)).fetchone()[0]
        crm=db.execute('SELECT status FROM crm_sync WHERE customer_id=?',(row['id'],)).fetchone()
    # Do not expose PII; this is a membership-data test, not customer account access.
    return JSONResponse({'mode':'INTAKE_ONLY','membership_id':membership_id,
        'result':imported['state'],'customer_record_exists':bool(row),
        'user_matches_expected':bool(row and row['whop_user_id']==expected_user_id),
        'ninjatrader_email_verified':bool(row and row['verified']),
        'buyer_email_verified':bool(row and row['buyer_email_verified']),
        'license_rows':license_count,'crm_outbox_status':crm['status'] if crm else None,
        'activation_email_sent_by_this_request':False,
        'notes':'Whop-eligible purchaser saved; customer must still complete authenticated onboarding and NinjaTrader email verification.'},
        headers={'Cache-Control':'no-store'})

@app.get('/admin-test',response_class=HTMLResponse)
def admin_test(request:Request):
    token=admin_test_authorized(request)
    return page(request,'admin_test.html',affiliate=cfg.affiliate_url,
                preview_email=cfg.allowed_test_email,csrf=csrf(token),
                email_test_ready=bool(cfg.resend_api_key and cfg.resend_from and cfg.admin_test_email and cfg.whop_client_secret),
                email_test_state=request.query_params.get('email_test',''))

@app.post('/admin-test/preview',response_class=HTMLResponse)
def admin_test_preview(request:Request,csrf_token:str=Form(...),path:str=Form(...),nt_email:str=Form('')):
    token=admin_test_authorized(request);check_csrf(request,token,csrf_token)
    if path not in ('existing','new'):raise HTTPException(400,'Unknown onboarding path')
    email=nt_email.strip().lower()
    if email and (len(email)>100 or '@' not in email or '.' not in email.rsplit('@',1)[-1]):
        raise HTTPException(400,'Invalid email')
    if cfg.allowed_test_email and email and not hmac.compare_digest(email,cfg.allowed_test_email):
        raise HTTPException(403,'Only the configured test email is permitted')
    return page(request,'admin_test.html',affiliate=cfg.affiliate_url,
                preview_email=cfg.allowed_test_email,csrf=csrf(token),path=path,
                email=email,preview_complete=True)


def admin_email_identity(request:Request):
    # Admin preview sessions are NOT customer sessions and grant no license access.
    admin_test_authorized(request)
    if not cfg.admin_test_email or not cfg.resend_api_key or not cfg.resend_from or not cfg.whop_client_secret:
        raise HTTPException(503,'Test email is not configured')
    token=request.cookies.get('sut_admin_preview','')
    with connect(cfg) as db:
        row=db.execute('SELECT whop_user_id,verified_email FROM admin_test_sessions WHERE token_hash=? AND expires_at>?',
                       (hash_token(token),int(time.time()))).fetchone()
    if not row or not row['verified_email'] or not hmac.compare_digest(row['verified_email'].lower(),cfg.admin_test_email):
        raise HTTPException(403,'Verified admin email is required for test delivery')
    return token,row['whop_user_id']

@app.post('/admin-test/email/send')
def admin_test_send_email(request:Request,csrf_token:str=Form(...)):
    token,userid=admin_email_identity(request);check_csrf(request,token,csrf_token)
    now=int(time.time())
    with connect(cfg) as db:
        old=db.execute('SELECT requested_at FROM admin_email_tests WHERE whop_user_id=?',(userid,)).fetchone()
        if old and now-int(old['requested_at'])<90:
            raise HTTPException(429,'Please wait 90 seconds before requesting another test code')
    code=f'{secrets.randbelow(1000000):06}'
    digest=hmac.new(cfg.whop_client_secret.encode(),f'admin-email-test:{userid}:{code}'.encode(),hashlib.sha256).hexdigest()
    # First attempt delivery; a delivery error cannot falsely record a sent test code.
    deliver_code(cfg.admin_test_email,code)
    with connect(cfg) as db:
        db.execute('INSERT INTO admin_email_tests(whop_user_id,code_hash,expires_at,attempts,requested_at,verified_at) VALUES(?,?,?,?,?,?) '
                   'ON CONFLICT(whop_user_id) DO UPDATE SET code_hash=excluded.code_hash,expires_at=excluded.expires_at,attempts=0,requested_at=excluded.requested_at,verified_at=NULL',
                   (userid,digest,now+600,0,now,None))
    return RedirectResponse('/admin-test?email_test=sent',303)

@app.post('/admin-test/email/verify')
def admin_test_verify_email(request:Request,csrf_token:str=Form(...),code:str=Form(...)):
    token,userid=admin_email_identity(request);check_csrf(request,token,csrf_token)
    now=int(time.time())
    if not (len(code)==6 and code.isdigit()):raise HTTPException(400,'Enter the six-digit verification code')
    with connect(cfg) as db:
        row=db.execute('SELECT code_hash,expires_at,attempts FROM admin_email_tests WHERE whop_user_id=?',(userid,)).fetchone()
        if not row or row['expires_at']<now or row['attempts']>=5:
            raise HTTPException(400,'Code expired or too many attempts')
        # Record the attempt, even when code does not match.
        db.execute('UPDATE admin_email_tests SET attempts=attempts+1 WHERE whop_user_id=?',(userid,))
        digest=hmac.new(cfg.whop_client_secret.encode(),f'admin-email-test:{userid}:{code}'.encode(),hashlib.sha256).hexdigest()
        valid=hmac.compare_digest(digest,row['code_hash'])
        if valid:
            db.execute('UPDATE admin_email_tests SET verified_at=?,code_hash=NULL WHERE whop_user_id=?',(now,userid))
    if not valid:raise HTTPException(400,'Incorrect verification code')
    return RedirectResponse('/admin-test?email_test=verified',303)

@app.post('/admin-test/logout')
def admin_test_logout(request:Request,csrf_token:str=Form(...)):
    token=admin_test_authorized(request);check_csrf(request,token,csrf_token)
    with connect(cfg) as db:
        db.execute('DELETE FROM admin_test_sessions WHERE token_hash=?',(hash_token(token),))
    response=RedirectResponse('/',303); response.delete_cookie('sut_admin_preview')
    return response

@app.get('/oauth/login')
def oauth_login():
    if not (cfg.whop_client_id and cfg.whop_client_secret):raise HTTPException(503,'Whop OAuth not configured')
    state=secrets.token_urlsafe(32);verifier=secrets.token_urlsafe(40);nonce=secrets.token_urlsafe(32)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    with connect(cfg) as db:
        purge_expired(db)
        db.execute('INSERT INTO oauth_states(state_hash,verifier,nonce,expires_at) VALUES(?,?,?,?)',
                   (hash_token(state),verifier,nonce,int(time.time())+600))
    url='https://api.whop.com/oauth/authorize?'+urlencode({
        'response_type':'code','client_id':cfg.whop_client_id,
        'redirect_uri':cfg.public_base_url+'/oauth/callback',
        'scope':'openid profile email','state':state,'nonce':nonce,
        'code_challenge':challenge,'code_challenge_method':'S256'})
    return RedirectResponse(url,302)

@app.get('/oauth/callback')
async def oauth_callback(request:Request,code:str='',state:str='',error:str=''):
    if error or not code or not state:raise HTTPException(400,'Whop sign-in declined or incomplete')
    with connect(cfg) as db:
        row=db.execute('SELECT verifier,nonce FROM oauth_states WHERE state_hash=? AND expires_at>?',(hash_token(state),int(time.time()))).fetchone()
        admin_preview=False
        if not row:
            row=db.execute('SELECT verifier,nonce FROM admin_test_oauth_states WHERE state_hash=? AND expires_at>?',
                           (hash_token(state),int(time.time()))).fetchone()
            admin_preview=bool(row)
        if not row:raise HTTPException(403,'Sign-in state expired')
        db.execute('DELETE FROM '+('admin_test_oauth_states' if admin_preview else 'oauth_states')+' WHERE state_hash=?',
                   (hash_token(state),))
        verifier,nonce=row['verifier'],row['nonce']
    async with httpx.AsyncClient(timeout=18) as client:
        r=await client.post('https://api.whop.com/oauth/token',json={
            'grant_type':'authorization_code','code':code,
            'redirect_uri':cfg.public_base_url+'/oauth/callback',
            'client_id':cfg.whop_client_id,'client_secret':cfg.whop_client_secret,
            'code_verifier':verifier})
        if r.status_code!=200:raise HTTPException(502,'Whop token exchange failed')
        tokens=r.json()
        if not tokens.get('access_token'):raise HTTPException(502,'Whop token missing')
        # Decode only the nonce claim for correlation; user identity comes from the authenticated userinfo endpoint.
        idtoken=tokens.get('id_token','')
        try:
            payload=idtoken.split('.')[1]
            claim=json.loads(base64.urlsafe_b64decode(payload+'='*(-len(payload)%4)))
            if not hmac.compare_digest(str(claim.get('nonce','')),nonce):raise ValueError('Nonce mismatch')
        except Exception:raise HTTPException(403,'Whop identity nonce verification failed')
        info=await client.get('https://api.whop.com/oauth/userinfo',headers={'Authorization':'Bearer '+tokens['access_token']})
    if info.status_code!=200:raise HTTPException(502,'Whop profile lookup failed')
    person=info.json();userid=person.get('sub','');email=str(person.get('email') or '').strip().lower()
    if not userid.startswith('user_') or '@' not in email:raise HTTPException(403,'Whop profile is missing required identity')
    if admin_preview:
        if not (cfg.admin_test_enabled and preview_identity_matches(userid,email,person.get('email_verified'))):
            raise HTTPException(403,'Whop account is not allowlisted for admin preview')
        token=secrets.token_urlsafe(36)
        with connect(cfg) as db:
            db.execute('INSERT INTO admin_test_sessions(token_hash,whop_user_id,verified_email,expires_at) VALUES(?,?,?,?)',
                       (hash_token(token),userid,email if person.get('email_verified') is True else None,int(time.time())+3600))
        response=RedirectResponse('/admin-test',303)
        response.set_cookie('sut_admin_preview',token,httponly=True,
             secure=not cfg.public_base_url.startswith('http://127.0.0.1:'),samesite='lax',max_age=3600)
        return response
    try: memberships=await engine.whop.memberships_for_user(userid)
    except IntegrationError:raise HTTPException(502,'Whop membership could not be checked')
    eligible=[membership_entitlement(m) for m in memberships]
    eligible=[m for m in eligible if m and m.get('user_id')==userid]
    if not eligible:raise HTTPException(403,'No eligible StartUpTrading membership found for this Whop user')
    ent=sorted(eligible,key=lambda x:x['paid_through'],reverse=True)[0]
    membership_id=ent['membership_id']
    with connect(cfg) as db:
        row=db.execute('SELECT * FROM customers WHERE membership_id=?',(membership_id,)).fetchone()
        if row and row['whop_user_id'] and row['whop_user_id']!=userid:raise HTTPException(409,'Membership identity conflict')
        if row:
            cid=row['id']
            db.execute('UPDATE customers SET whop_user_id=?,plan_id=?,paid_through=?,buyer_email_verified=CASE WHEN ? THEN 1 ELSE buyer_email_verified END,updated_at=? WHERE id=?',
                       (userid,ent['plan_id'],ent['paid_through'],person.get('email_verified') is True,int(time.time()),cid))
        else:
            cur=db.execute('INSERT INTO customers(membership_id,whop_user_id,buyer_email,buyer_email_verified,plan_id,paid_through,status,updated_at) VALUES(?,?,?,?,?,?,?,?)',
                           (membership_id,userid,email,1 if person.get('email_verified') is True else 0,ent['plan_id'],ent['paid_through'],
                            'buyer_verified' if person.get('email_verified') is True else 'invited',int(time.time())))
            cid=cur.lastrowid
        request_crm_sync(db,cid)
        # How this buyer found us, if the activation link carried it. Never overwrites.
        handoff=acquisition.read_cookie(request.cookies.get(acquisition.ATTR_COOKIE))
        if acquisition.record_attribution(db,membership_id,cid,handoff):
            audit(db,cid,'attribution_captured','activation link')
        # The buyer's GA4 client id, so verified server events join their GA4 journey.
        gcid=acquisition.ga_client_from_cookie(request.cookies.get('_ga')) or handoff.get('ga_client_id','')
        acquisition.record_ga_client(db,membership_id,gcid,'ga_cookie' if request.cookies.get('_ga') else 'handoff')
        # Whop states the email is verified; otherwise the existing buyer-email code remains required.
        if person.get('email_verified') is True and not row:
            audit(db,cid,'whop_verified_identity','OAuth userinfo and eligible membership')
        session=secrets.token_urlsafe(36)
        db.execute('INSERT INTO sessions(token_hash,customer_id,expires_at) VALUES(?,?,?)',
                   (hash_token(session),cid,int(time.time())+86400*14))
    # Back to the download that sent them to sign in, if any (validated path only).
    response=RedirectResponse(product_files.safe_next(request.cookies.get(product_files.NEXT_COOKIE)) or '/onboarding',303)
    response.delete_cookie(product_files.NEXT_COOKIE)
    response.delete_cookie(acquisition.ATTR_COOKIE)
    response.set_cookie('sut_session',session,httponly=True,
        secure=not cfg.public_base_url.startswith('http://127.0.0.1:'),samesite='lax',max_age=1209600)
    return response

def valid_invite(db,invite_token):
    return db.execute('SELECT customer_id FROM invites WHERE token_hash=? AND expires_at>? AND used_at IS NULL',
                      (hash_token(invite_token),int(time.time()))).fetchone()

@app.get('/activate/{invite_token}',response_class=HTMLResponse)
def invite_landing(request:Request,invite_token:str):
    # Opening the link must not use it up: email security scanners (Outlook Safe
    # Links, Gmail) fetch links automatically. The visitor confirms with a POST.
    with connect(cfg) as db:
        if not valid_invite(db,invite_token):raise HTTPException(404,'Invitation invalid or expired')
    return page(request,'invite_accept.html',token=invite_token)

@app.post('/activate/{invite_token}')
def accept_invite(request:Request,invite_token:str):
    with connect(cfg) as db:
        row=db.execute('SELECT customer_id FROM invites WHERE token_hash=? AND expires_at>? AND used_at IS NULL',(hash_token(invite_token),int(time.time()))).fetchone()
        if not row:raise HTTPException(404,'Invitation invalid or expired')
        db.execute('UPDATE invites SET used_at=? WHERE token_hash=?',(int(time.time()),hash_token(invite_token)))
        session=secrets.token_urlsafe(36)
        db.execute('INSERT INTO sessions(token_hash,customer_id,expires_at) VALUES(?,?,?)',(hash_token(session),row['customer_id'],int(time.time())+86400*14))
    resp=RedirectResponse('/onboarding',status_code=303)
    resp.set_cookie('sut_session',session,httponly=True,secure=not cfg.public_base_url.startswith('http://127.0.0.1:'),samesite='lax',max_age=1209600)
    return resp

@app.get('/onboarding',response_class=HTMLResponse)
def onboarding(request:Request):
    c,token=session_customer(request)
    with connect(cfg) as db:
        licenses=[dict(r) for r in db.execute('SELECT * FROM licenses WHERE customer_id=? ORDER BY product_id',(c['id'],))]
    error=customer_errors.message_for(request.query_params.get('error',''))
    message=request.query_params.get('message','')
    return page(request,'onboarding.html',c=c,csrf=csrf(token),indicators=INDICATORS,licenses=licenses,
                affiliate=cfg.affiliate_url,error=error,message=message,view=onboarding_view(c,licenses))

ACTIVE_STATES={'created','renewed','unchanged'}
LICENSE_LABELS={'created':'Active','renewed':'Active','unchanged':'Active','expired':'Expired',
                'already_expired':'Expired','absent':'Not active','error':'Needs attention'}

def onboarding_view(c,licenses):
    """Work out which step the member is on and how to describe their indicators."""
    by_pid={int(l['product_id']):l for l in licenses}
    items=[]
    for pid,name in INDICATORS.items():
        row=by_pid.get(pid)
        state=row['state'] if row else None
        if state in ACTIVE_STATES: tone='ok'
        elif state=='error': tone='warn'
        elif state in ('expired','already_expired','absent'): tone='off'
        else: tone='wait'
        label=LICENSE_LABELS.get(state,'Activating' if c['verified'] else 'Waiting for step 2')
        items.append({'pid':pid,'name':name,'label':label,'tone':tone})
    if not c['buyer_email_verified']: step=1
    elif not c['verified'] and not c['nt_email']: step=2
    elif not c['verified']: step=3
    else: step=4
    all_active=all(i['tone']=='ok' for i in items)
    visual={1:1,2:2,3:2,4:3}[step]
    stepper=[]
    for n,label in enumerate(['Membership','NinjaTrader email','Indicators'],1):
        if n<visual or (n==3 and all_active and step==4):stepper.append((label,'done'))
        elif n==visual:stepper.append((label,'current'))
        else:stepper.append((label,''))
    return {'step':step,'visual_step':visual,'stepper':stepper,'indicators':items,'all_active':all_active,
            'ineligible':c['status']=='ineligible','code_pending':bool(c['nt_email'] and not c['verified'])}

@app.post('/onboarding/buyer-code')
def buyer_code(request:Request,csrf_token:str=Form(...)):
    c,token=session_customer(request);check_csrf(request,token,csrf_token)
    with connect(cfg) as db: code=issue_code(db,c['id'],'buyer',c['buyer_email'])
    deliver_code(c['buyer_email'],code)
    return RedirectResponse('/onboarding?message=buyer_sent',303)

@app.post('/onboarding/buyer-verify')
def buyer_verify(request:Request,csrf_token:str=Form(...),code:str=Form(...)):
    c,token=session_customer(request);check_csrf(request,token,csrf_token)
    with connect(cfg) as db:
        ok=verify_code(db,c['id'],'buyer',code)
        if ok:
            db.execute('UPDATE customers SET buyer_email_verified=1,status=?,updated_at=? WHERE id=?',('buyer_verified',int(time.time()),c['id']))
    # Raise only after the transaction commits, so the failed attempt is counted.
    if not ok:raise HTTPException(400,'Invalid or expired verification code')
    return RedirectResponse('/onboarding?message=buyer_verified',303)

@app.post('/onboarding/nt-code')
def nt_code(request:Request,csrf_token:str=Form(...),nt_email:str=Form(...),path:str=Form(...)):
    c,token=session_customer(request);check_csrf(request,token,csrf_token)
    if not c['buyer_email_verified']:
        raise HTTPException(403,'Verify your Whop purchasing email first')
    email=nt_email.strip().lower()
    if len(email)>64 or '@' not in email or '.' not in email.rsplit('@',1)[-1]:raise HTTPException(400,'Valid NinjaTrader email required')
    if path not in ('existing','new'):raise HTTPException(400,'Invalid onboarding path')
    with connect(cfg) as db:
        # Once linked, self-service cannot silently detach licenses or switch accounts.
        # Support must first reconcile/revoke owned licenses through a reviewed process.
        if c['verified']:
            raise HTTPException(409,'NinjaTrader account already linked; contact support to change it')
        prior=db.execute('SELECT 1 FROM licenses WHERE customer_id=? LIMIT 1',(c['id'],)).fetchone()
        if prior:
            raise HTTPException(409,'Existing indicator licenses require support review before relinking')
        holder=returning_member.holder_of(db,email,c['id'])
        # A returning member (same Whop user, earlier membership) may reclaim their
        # own NinjaTrader link; the transfer itself is checked again at verify time.
        if holder and not returning_member.same_whop_user(holder,c):
            raise HTTPException(409,'That NinjaTrader email is linked to another account; contact support')
        db.execute('UPDATE customers SET nt_email=?,verified=0,onboarding_path=?,updated_at=? WHERE id=?',(email,path,int(time.time()),c['id']))
        code=issue_code(db,c['id'],'nt',email)
    deliver_code(email,code)
    return RedirectResponse('/onboarding?message=nt_sent',303)

@app.post('/onboarding/nt-verify')
async def nt_verify(request:Request,csrf_token:str=Form(...),code:str=Form(...)):
    c,token=session_customer(request);check_csrf(request,token,csrf_token)
    # Returning member: if the email is held by this same Whop user's earlier
    # membership, confirm with Whop that it has ended BEFORE using up the code.
    with connect(cfg) as db:
        pending=db.execute('SELECT nt_email FROM customers WHERE id=?',(c['id'],)).fetchone()
        holder=returning_member.holder_of(db,pending['nt_email'],c['id']) if pending and pending['nt_email'] else None
    if holder:
        if not returning_member.same_whop_user(holder,c):
            raise HTTPException(409,'That NinjaTrader email is already linked')
        try:await returning_member.confirm_holder_ended(engine,holder)
        except returning_member.StillActiveElsewhere:
            raise HTTPException(409,'That NinjaTrader account is still active on another membership; contact support')
        except IntegrationError:
            raise HTTPException(502,'Whop membership could not be checked')
    if holder:
        # Hold the old record's sync lease so its reconcile can't run mid-transfer.
        try:
            with returning_member.HolderLease(engine,holder['id']):
                _nt_verify_link(c,code,holder)
        except returning_member.TransferBusy:
            raise HTTPException(409,'Wait a minute and try again: a license sync is in progress')
    else:
        _nt_verify_link(c,code,None)
    try:await engine.reconcile(c['id'])
    except IntegrationError as exc:
        with connect(cfg) as db:audit(db,c['id'],'reconcile_retry_needed',str(exc)[:140])
    return RedirectResponse('/onboarding?message=nt_verified',303)

def _nt_verify_link(c,code,expected_holder):
    with connect(cfg) as db:
        if not c['buyer_email_verified']:
            raise HTTPException(403,'Membership email must be verified first')
        current=db.execute('SELECT nt_email,verified FROM customers WHERE id=?',(c['id'],)).fetchone()
        if not current or not current['nt_email'] or current['verified']:
            raise HTTPException(409,'Account linking is not pending')
        holder=returning_member.holder_of(db,current['nt_email'],c['id'])
        # The holder must be exactly the one confirmed with Whop above (or none).
        if holder and (not expected_holder or holder['id']!=expected_holder['id']):
            raise HTTPException(409,'That NinjaTrader email is already linked')
        prior=db.execute('SELECT 1 FROM licenses WHERE customer_id=? LIMIT 1',(c['id'],)).fetchone()
        if prior:raise HTTPException(409,'Existing licenses require support review')
        code_row=db.execute('SELECT target_email FROM codes WHERE customer_id=? AND purpose=?',(c['id'],'nt')).fetchone()
        if not code_row or code_row['target_email']!=current['nt_email']:
            raise HTTPException(409,'Verification request does not match linked email')
        ok=verify_code(db,c['id'],'nt',code)
        if ok and holder:
            try:returning_member.transfer(db,holder['id'],c['id'],current['nt_email'])
            except IntegrationError as exc:raise HTTPException(409,str(exc))
        elif ok:
            db.execute('UPDATE customers SET verified=1,status=?,updated_at=? WHERE id=?',('pending',int(time.time()),c['id']))
            request_crm_sync(db,c['id'])
    # Raise only after the transaction commits, so the failed attempt is counted
    # (raising inside it rolled the attempt counter back, defeating the 5-try limit).
    if not ok:raise HTTPException(400,'Invalid or expired verification code')

@app.post('/onboarding/refresh')
async def customer_refresh(request:Request,csrf_token:str=Form(...)):
    c,token=session_customer(request);check_csrf(request,token,csrf_token)
    try:await engine.reconcile(c['id'])
    except IntegrationError:pass
    return RedirectResponse('/onboarding?message=refreshed',303)

@app.get('/admin',response_class=HTMLResponse)
def admin(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:
        customers=[dict(r) for r in db.execute('SELECT * FROM customers ORDER BY updated_at DESC LIMIT 250')]
        events=[dict(r) for r in db.execute('SELECT * FROM webhook_events ORDER BY received_at DESC LIMIT 15')]
        audits=[dict(r) for r in db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 20')]
        licenses=[dict(r) for r in db.execute('SELECT * FROM licenses ORDER BY updated_at DESC LIMIT 60')]
        issues=attention.find_issues(db,cfg)
        control=controls.status(cfg,db)
        changes=controls.recent_changes(db)
    return page(request,'admin.html',customers=customers,events=events,audits=audits,licenses=licenses,control=control,changes=changes,
                attention_count=len(issues),attention_high=any(i['severity']=='high' for i in issues),
                writes=cfg.license_writes,allow_email=cfg.allowed_test_email,allow_mem=cfg.allowed_test_membership,
                whop=bool(cfg.whop_api_key),nt=bool(cfg.nt_sec and cfg.nt_cid),base=cfg.public_base_url)

@app.post('/admin/invite',response_class=HTMLResponse)
async def admin_invite(request:Request,membership_id:str=Form(...),buyer_email:str=Form(...)):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    membership_id=membership_id.strip();buyer_email=buyer_email.strip().lower()
    if len(buyer_email)>200 or '@' not in buyer_email:raise HTTPException(400,'Invalid email')
    m=await engine.whop.membership(membership_id)
    entitlement=membership_entitlement(m)
    if not entitlement:raise HTTPException(403,'Membership is not currently eligible; no invitation created')
    token=secrets.token_urlsafe(40)
    with connect(cfg) as db:
        row=db.execute('SELECT * FROM customers WHERE membership_id=?',(membership_id,)).fetchone()
        if row and row['buyer_email']!=buyer_email:raise HTTPException(409,'Buyer email differs from existing record; manual review required')
        if row:cid=row['id']
        else:
            cur=db.execute('INSERT INTO customers(membership_id,whop_user_id,buyer_email,buyer_email_verified,plan_id,paid_through,status,updated_at) VALUES(?,?,?,?,?,?,?,?)',
                          (membership_id,m.get('user_id'),buyer_email,0,entitlement['plan_id'],entitlement['paid_through'],'invited',int(time.time())))
            cid=cur.lastrowid
        request_crm_sync(db,cid)
        db.execute('INSERT INTO invites(token_hash,customer_id,expires_at) VALUES(?,?,?)',(hash_token(token),cid,int(time.time())+86400*3))
        audit(db,cid,'invitation_created','Admin invitation; buyer email must be verified')
    url=cfg.public_base_url+'/activate/'+quote(token)
    return page(request,'invite.html',url=url,recipient=buyer_email)

@app.post('/admin/breaker/reset',response_class=HTMLResponse)
def admin_breaker_reset(request:Request,confirm:str=Form('')):
    # Resuming writes is deliberate: the form needs the word RESUME typed in.
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    if confirm.strip().upper()!='RESUME':
        raise HTTPException(400,'Type RESUME to confirm resuming license writes')
    with connect(cfg) as db:
        previous=controls.reset(db)
    return page(request,'result.html',result={'circuit_breaker':'reset',
        'previous_reason':(previous or {}).get('reason','was not tripped'),
        'next':'Writes resume on the next sync (within RECONCILE_INTERVAL_SECONDS) or when you press Reconcile.'})

@app.get('/admin/reminders',response_class=HTMLResponse)
def admin_reminders(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:held=lifecycle_emails.held_reminders(db,cfg)
    return page(request,'admin_reminders.html',held=held,mode=controls.MODE_LABEL[controls.mode(cfg)],
                auto=cfg.activation_reminders_auto,now=int(time.time()))

@app.post('/admin/reminders/release',response_class=HTMLResponse)
async def admin_reminders_release(request:Request):
    # Explicit approval: the operator ticks recipients and types the exact count.
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    keys=set()
    for value in form.getlist('item'):
        cid,_,kind=str(value).partition(':')
        if cid.isdigit() and kind in lifecycle_emails.REMINDER_DELAYS:keys.add((int(cid),kind))
    if not keys:raise HTTPException(400,'Tick at least one reminder to release')
    if str(form.get('confirm','')).strip()!=f'SEND {len(keys)}':
        raise HTTPException(400,f'Type SEND {len(keys)} to confirm releasing {len(keys)} reminder(s)')
    batch=time.strftime('%Y%m%d-%H%M%S',time.gmtime())
    with connect(cfg) as db:n=lifecycle_emails.approve(db,cfg,keys,batch)
    return page(request,'result.html',result={'reminders_approved':n,'batch':batch,
        'when':'Each approved reminder sends at its scheduled time (already-due ones within RECONCILE_INTERVAL_SECONDS), '
               'and only while licensing is open for that member.'})

# --- Agent control room -------------------------------------------------------------------
def require_agents_token(request:Request):
    tok=cfg.agents_token
    if not tok:raise HTTPException(503,'Set AGENTS_TOKEN in Render first')
    auth=request.headers.get('authorization','')
    if not (auth.startswith('Bearer ') and hmac.compare_digest(auth[7:].encode(),tok.encode())):
        raise HTTPException(401,'Invalid agent token')

@app.get('/admin/agents',response_class=HTMLResponse)
def admin_agents(request:Request,agent:str=''):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:
        depts,totals=agent_control.roster_view(db)
        pending=agent_control.queue(db,'pending')
        recent=agent_control.feed(db)
        learned=agent_control.lessons(db,agent if agent_control.known(agent) else None)
        n=agent_control.counts(db)
        ready=agent_control.approved(db);recent_posts=agent_control.posts(db,limit=15)
        paused=agent_control.publishing_paused(db)
        scan=agent_control.get_upload(db,'morning-scan',_chicago_day())
        wave2=agent_control.wave2_enabled(db);tickets_open=len(agent_control.open_tickets(db,200))
        wave3=agent_control.wave3_enabled(db);ads_ok=agent_control.ads_cleared(db)
        import scheduler
        clock=scheduler.status(db,configured=bool(cfg.github_dispatch_token))
    for it in ready+pending:it['agent_name']=agent_control.BY_ID.get(it['agent_id'],{}).get('name',it['agent_id'])
    return page(request,'admin_agents.html',depts=depts,totals=totals,pending=pending,feed=recent,lessons=learned,
                counts=n,roster_size=len(agent_control.ROSTER),levels=agent_control.LEVELS,held=agent_control.HELD,ready=ready,recent_posts=recent_posts,paused=paused,
                scan_today=bool(scan),wave2=wave2,tickets_open=tickets_open,wave3=wave3,ads_ok=ads_ok,clock=clock,token_set=bool(cfg.agents_token),by_id=agent_control.BY_ID)

@app.get('/admin/agents/feed.json')
def admin_agents_feed(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:
        events=agent_control.feed(db,15);n=agent_control.counts(db)
    return JSONResponse({'counts':n,'feed':[{'at':e['at'],'agent':e['agent_name'],'type':e['type'],
        'status':e.get('status'),'text':e.get('title') or e.get('summary') or ''} for e in events]})

@app.post('/admin/agents/items/{item_id}')
async def admin_agents_decide(request:Request,item_id:int):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    verdict={'approve':'approved','reject':'rejected'}.get(str(form.get('verdict','')))
    if not verdict:raise HTTPException(400,'Choose approve or reject')
    try:
        with connect(cfg) as db:agent_control.decide(db,item_id,verdict,str(form.get('reason','')))
    except LookupError:raise HTTPException(404,'No such item')
    except ValueError as e:raise HTTPException(400,str(e))
    return RedirectResponse('/admin/agents#queue',303)

@app.post('/api/agents/runs')
async def api_agents_run(request:Request):
    """Agent runners post their output here; every item waits in the review queue."""
    require_agents_token(request)
    try:data=await request.json()
    except Exception:raise HTTPException(400,'Send JSON')
    items=data.get('items') or []
    if not isinstance(items,list) or len(items)>200:raise HTTPException(400,'items must be a list of up to 200')
    try:
        with connect(cfg) as db:
            run_id,n=agent_control.record_run(db,str(data.get('agent_id','')),data.get('summary',''),items,
                                              str(data.get('status','done')))
    except ValueError as e:raise HTTPException(400,str(e))
    return JSONResponse({'run_id':run_id,'items':n})

@app.get('/api/agents/lessons')
def api_agents_lessons(request:Request,agent_id:str=''):
    require_agents_token(request)
    with connect(cfg) as db:rows=agent_control.lessons(db,agent_id or None,60)
    return JSONResponse({'lessons':rows,'prompt':agent_control.lessons_prompt(rows)})

# --- Agent control room: wave 1 (publishing, stop switch, snapshots, uploads) -----------------------
def _chicago_day(ts=None):
    """Trading-day date in Chicago (UTC-6 standard; DST shifts by an hour, close enough for a daily key)."""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.fromtimestamp(ts or time.time(),ZoneInfo('America/Chicago')).date().isoformat()
    except Exception:
        return dt.datetime.utcfromtimestamp((ts or time.time())-6*3600).date().isoformat()

async def _small_body(request,limit):
    try:declared=int(request.headers.get('content-length','0'))
    except ValueError:raise HTTPException(400,'Invalid Content-Length')
    if declared>limit:raise HTTPException(413,'Too large')
    raw=await request.body()
    if len(raw)>limit:raise HTTPException(413,'Too large')
    return raw

@app.post('/admin/agents/items/{item_id}/posted')
async def admin_agents_posted(request:Request,item_id:int):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    try:
        with connect(cfg) as db:agent_control.mark_posted(db,item_id,str(form.get('url','')),str(form.get('channel','')))
    except LookupError:raise HTTPException(404,'No such item')
    except ValueError as e:raise HTTPException(400,str(e))
    return RedirectResponse('/admin/agents#approved',303)

@app.post('/admin/agents/pause')
async def admin_agents_pause(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    with connect(cfg) as db:agent_control.set_setting(db,'publishing_paused','1' if form.get('paused')=='1' else '0')
    return RedirectResponse('/admin/agents',303)

@app.post('/admin/agents/morning-scan')
async def admin_agents_morning_scan(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    f=form.get('image')
    if not f or not hasattr(f,'read'):raise HTTPException(400,'Choose the screenshot first')
    raw=await f.read()
    try:
        with connect(cfg) as db:agent_control.save_upload(db,'morning-scan',_chicago_day(),(f.content_type or '').lower(),raw)
    except ValueError as e:raise HTTPException(400,str(e))
    return RedirectResponse('/admin/agents#morning-scan',303)

@app.get('/api/agents/status')
def api_agents_status(request:Request):
    require_agents_token(request)
    with connect(cfg) as db:
        return JSONResponse({'publishing_paused':agent_control.publishing_paused(db),'counts':agent_control.counts(db),
                             'wave2_enabled':agent_control.wave2_enabled(db),'wave3_enabled':agent_control.wave3_enabled(db),
                             'ads_cleared':agent_control.ads_cleared(db),'day':_chicago_day()})

@app.get('/api/agents/items')
def api_agents_items(request:Request,status:str='approved',agent_id:str=''):
    require_agents_token(request)
    if status not in agent_control.STATUSES:raise HTTPException(400,'Unknown status')
    with connect(cfg) as db:
        rows=agent_control.approved(db,agent_id or None) if status=='approved' else agent_control.queue(db,status)
        if agent_id and status!='approved':rows=[r for r in rows if r['agent_id']==agent_id]
    return JSONResponse({'items':rows})

@app.post('/api/agents/items/{item_id}/posted')
async def api_agents_posted(request:Request,item_id:int):
    require_agents_token(request)
    try:data=json.loads(await _small_body(request,8192))
    except (ValueError,UnicodeDecodeError):raise HTTPException(400,'Send JSON')
    try:
        with connect(cfg) as db:
            if agent_control.publishing_paused(db):raise HTTPException(423,'Publishing is paused')
            agent_control.mark_posted(db,item_id,str(data.get('url','')),str(data.get('channel','')),'publisher')
    except LookupError:raise HTTPException(404,'No such item')
    except ValueError as e:raise HTTPException(400,str(e))
    return JSONResponse({'ok':True})

@app.get('/api/agents/posts')
def api_agents_posts(request:Request,unchecked:int=0):
    require_agents_token(request)
    with connect(cfg) as db:return JSONResponse({'posts':agent_control.posts(db,bool(unchecked))})

@app.post('/api/agents/posts/{item_id}/checked')
async def api_agents_post_checked(request:Request,item_id:int):
    require_agents_token(request)
    try:data=json.loads(await _small_body(request,1024))
    except (ValueError,UnicodeDecodeError):raise HTTPException(400,'Send JSON')
    with connect(cfg) as db:agent_control.mark_checked(db,item_id,bool(data.get('public')))
    return JSONResponse({'ok':True})

@app.get('/api/agents/latest')
def api_agents_latest(request:Request,agent_id:str,limit:int=30):
    require_agents_token(request)
    if not agent_control.known(agent_id):raise HTTPException(400,'Unknown agent')
    with connect(cfg) as db:return JSONResponse(agent_control.latest(db,agent_id,max(1,min(limit,500))))

@app.get('/api/agents/runs')
def api_agents_runs(request:Request,hours:int=24,status:str=''):
    require_agents_token(request)
    since=int(time.time())-max(1,min(hours,24*14))*3600
    with connect(cfg) as db:return JSONResponse({'runs':agent_control.runs_since(db,since,status or None)})

@app.post('/api/agents/snapshot')
async def api_agents_snapshot(request:Request):
    """Data Plumber: store today's aggregate totals (counts and sums only)."""
    require_agents_token(request)
    raw=await _small_body(request,8192)
    try:extras=(json.loads(raw) if raw else {}).get('extras') or {}
    except (ValueError,UnicodeDecodeError,AttributeError):raise HTTPException(400,'Send JSON')
    yt=extras.get('youtube') if isinstance(extras,dict) else None
    with connect(cfg) as db:
        data=agent_control.compute_totals(db);day=_chicago_day()
        if isinstance(yt,dict):data['youtube']={k:int(yt[k]) for k in ('subscriberCount','viewCount','videoCount') if isinstance(yt.get(k),int)}
        agent_control.store_snapshot(db,day,data)
    return JSONResponse({'day':day,'data':data})

@app.get('/api/agents/snapshots')
def api_agents_snapshots(request:Request,days:int=14):
    require_agents_token(request)
    with connect(cfg) as db:return JSONResponse({'snapshots':agent_control.snapshots(db,max(1,min(days,90)))})

VAULT_KEYS={'x_refresh_token'}  # rotating tokens the agents must keep between runs; never shown on a page

@app.get('/api/agents/vault/{key}')
def api_agents_vault_get(request:Request,key:str):
    require_agents_token(request)
    if key not in VAULT_KEYS:raise HTTPException(404,'Unknown key')
    with connect(cfg) as db:return JSONResponse({'value':agent_control.get_setting(db,'vault:'+key,'')})

@app.put('/api/agents/vault/{key}')
async def api_agents_vault_put(request:Request,key:str):
    require_agents_token(request)
    if key not in VAULT_KEYS:raise HTTPException(404,'Unknown key')
    try:value=str((json.loads(await _small_body(request,8192)) or {}).get('value',''))
    except (ValueError,AttributeError):raise HTTPException(400,'Send {"value": ...}')
    if not value or len(value)>2000:raise HTTPException(400,'Bad value')
    with connect(cfg) as db:agent_control.set_setting(db,'vault:'+key,value)
    return JSONResponse({'ok':True})

@app.get('/api/agents/uploads/{kind}')
def api_agents_upload_get(request:Request,kind:str,day:str=''):
    require_agents_token(request)
    with connect(cfg) as db:row=agent_control.get_upload(db,kind,day or _chicago_day())
    if not row:raise HTTPException(404,'Nothing uploaded for that day')
    return JSONResponse(row)

@app.post('/api/agents/uploads/{kind}')
async def api_agents_upload_post(request:Request,kind:str,day:str=''):
    """Raw image body with its Content-Type (a phone shortcut), or JSON {mime, data: base64} from an agent.
    ?day=YYYY-MM-DD files it under another day (a thumbnail for tomorrow's stream)."""
    require_agents_token(request)
    if day and not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day):raise HTTPException(400,'day must be YYYY-MM-DD')
    raw=await _small_body(request,agent_control.MAX_UPLOAD*4//3+1024)
    mime=request.headers.get('content-type','').split(';')[0].lower()
    if mime=='application/json':
        import base64,binascii
        try:j=json.loads(raw);mime=str(j.get('mime','')).lower();raw=base64.b64decode(j.get('data',''),validate=True)
        except (ValueError,binascii.Error,AttributeError):raise HTTPException(400,'Send {"mime":..., "data": base64}')
    try:
        with connect(cfg) as db:agent_control.save_upload(db,kind,day or _chicago_day(),mime,raw)
    except ValueError as e:raise HTTPException(400,str(e))
    return JSONResponse({'ok':True})

@app.get('/admin/agents/uploads/{kind}')
def admin_agents_upload_image(request:Request,kind:str,day:str=''):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    import base64
    with connect(cfg) as db:row=agent_control.get_upload(db,kind,day or _chicago_day())
    if not row:raise HTTPException(404,'Nothing for that day yet')
    return Response(base64.b64decode(row['data']),media_type=row['mime'],headers={'Cache-Control':'no-store'})

@app.post('/api/agents/tick')
async def api_agents_tick(request:Request):
    """Run the clock now (for an outside keep-alive pinger that can send a token)."""
    require_agents_token(request)
    if not cfg.github_dispatch_token:raise HTTPException(503,'Set GITHUB_DISPATCH_TOKEN first')
    import scheduler
    done=await asyncio.to_thread(scheduler.tick,lambda:connect(cfg),cfg.github_repo,cfg.github_dispatch_token)
    return JSONResponse({'started':[{'job':j,'slot':a.isoformat(),'outcome':o} for j,a,o in done]})

# --- Agent control room: wave 2 ------------------------------------------------------------------
@app.post('/admin/agents/wave2')
async def admin_agents_wave2(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    with connect(cfg) as db:agent_control.set_setting(db,'wave2_enabled','1' if form.get('enabled')=='1' else '0')
    return RedirectResponse('/admin/agents#wave2',303)

@app.post('/admin/agents/tickets')
async def admin_agents_ticket(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    try:
        source=str(form.get('source','') or 'support')
        with connect(cfg) as db:agent_control.add_ticket(db,str(form.get('text','')),source)
    except ValueError as e:raise HTTPException(400,str(e))
    if source=='support' and cfg.github_dispatch_token:  # draft it now, not at tomorrow's morning run
        import scheduler
        try:await asyncio.to_thread(scheduler.dispatch,cfg.github_repo,cfg.github_dispatch_token,'company-support.yml')
        except Exception:pass  # the weekday morning run picks it up anyway
    return RedirectResponse('/admin/agents#support',303)

@app.get('/api/agents/tickets')
def api_agents_tickets(request:Request):
    require_agents_token(request)
    source=request.query_params.get('source') or None
    if source and source not in agent_control.TICKET_SOURCES:raise HTTPException(400,'Unknown source')
    with connect(cfg) as db:return JSONResponse({'tickets':agent_control.open_tickets(db,source=source)})

@app.post('/api/agents/tickets/{ticket_id}/drafted')
def api_agents_ticket_drafted(request:Request,ticket_id:int):
    require_agents_token(request)
    with connect(cfg) as db:agent_control.close_ticket(db,ticket_id)
    return JSONResponse({'ok':True})

@app.post('/admin/agents/wave3')
async def admin_agents_wave3(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    key={'wave3':'wave3_enabled','ads':'ads_attorney_cleared'}.get(str(form.get('setting','')))
    if not key:raise HTTPException(400,'Unknown setting')
    with connect(cfg) as db:agent_control.set_setting(db,key,'1' if form.get('enabled')=='1' else '0')
    return RedirectResponse('/admin/agents#wave3',303)

@app.get('/api/agents/affiliates')
def api_agents_affiliates(request:Request,days:int=30):
    require_agents_token(request)
    with connect(cfg) as db:return JSONResponse({'affiliates':agent_control.affiliate_report(db,days=max(1,min(days,92)))})

@app.get('/api/agents/churn-candidates')
def api_agents_churn(request:Request):
    require_agents_token(request)
    with connect(cfg) as db:return JSONResponse({'candidates':agent_control.churn_candidates(db)})

@app.get('/api/agents/cohort')
def api_agents_cohort(request:Request):
    require_agents_token(request)
    with connect(cfg) as db:return JSONResponse(agent_control.onboarding_cohort(db))

# Discord slash commands (/size, /faq) over Discord's HTTP interactions: no bot process needed.
def _discord_verified(request,raw):
    key=cfg.discord_public_key
    if not key:return False
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        sig=bytes.fromhex(request.headers.get('x-signature-ed25519',''))
        ts=request.headers.get('x-signature-timestamp','')
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(sig,ts.encode()+raw)
        return True
    except Exception:
        return False

def _discord_reply(text):
    return JSONResponse({'type':4,'data':{'content':text[:1900],'flags':64,'allowed_mentions':{'parse':[]}}})

@app.post('/discord/interactions')
async def discord_interactions(request:Request):
    if not cfg.discord_public_key:raise HTTPException(503,'Set DISCORD_PUBLIC_KEY first')
    raw=await _small_body(request,64*1024)
    if not _discord_verified(request,raw):raise HTTPException(401,'Invalid request signature')
    try:body=json.loads(raw)
    except (ValueError,UnicodeDecodeError):raise HTTPException(400,'Invalid JSON')
    if body.get('type')==1:return JSONResponse({'type':1})
    from company import faq as _faq, sizing as _sizing
    data=body.get('data') or {};opts={o.get('name'):o.get('value') for o in data.get('options') or []}
    name=data.get('name')
    if body.get('type')==4:
        # Autocomplete for /faq: suggest matching questions as the member types. No visible message.
        typed=str(opts.get('question') or '')
        return JSONResponse({'type':8,'data':{'choices':_faq.suggest(typed) if name=='faq' else []}})
    if body.get('type')!=2:raise HTTPException(400,'Unsupported interaction')
    if name in ('size','faq','golive','notify'):
        try:
            with connect(cfg) as db:discord_ops.record_use(db,name)
        except Exception:pass
    # Every reply is ephemeral (only the member who asked sees it), so trading channels stay clean.
    if name=='size':
        # Current options: stop + unit (ticks|points). The old stop_ticks / stop_points are still read,
        # so the command keeps working while Discord clients refresh after re-registration.
        stop=opts.get('stop');unit=str(opts.get('unit') or 'ticks').lower()
        ticks=opts.get('stop_ticks') if stop is None else (stop if unit!='points' else None)
        points=opts.get('stop_points') if stop is None else (stop if unit=='points' else None)
        try:
            r=_sizing.size(opts.get('symbol'),opts.get('risk'),stop_ticks=ticks,stop_points=points)
            return _discord_reply(_sizing.explain(r,opts.get('risk')))
        except (ValueError,TypeError) as e:return _discord_reply(str(e))
    if name=='golive':
        from company import discord_server as _srv
        if not _srv.can_go_live(body.get('member')):return _discord_reply('Only server admins can use /golive.')
        # Public, pings only the opt-in role; cooldown and duplicate check (discord_ops.PINGS).
        try:
            msg=_srv.golive_message(opts.get('note'))
            with connect(cfg) as db:
                discord_ops.ping_check(db,'squawk',opts.get('note'))
                discord_ops.ping_record(db,'squawk',opts.get('note'),'/golive')
            return JSONResponse({'type':4,'data':msg})
        except ValueError as e:return _discord_reply(str(e))
    if name=='notify':
        from company import discord_server as _srv
        if not _srv.can_go_live(body.get('member')):return _discord_reply('Only server admins can use /notify.')
        kind=str(opts.get('kind') or '')
        try:
            msg=discord_ops.notify_message(kind,opts.get('message'))
            with connect(cfg) as db:
                discord_ops.ping_check(db,kind,opts.get('message'))
                discord_ops.ping_record(db,kind,opts.get('message'),'/notify')
            return JSONResponse({'type':4,'data':msg})
        except ValueError as e:return _discord_reply(str(e))
    if name=='faq':
        q=str(opts.get('question') or '')
        if _faq.is_money(q):return _discord_reply(_faq.MONEY_REPLY)
        if _faq.best(q) is None:
            try:
                with connect(cfg) as db:discord_ops.record_use(db,'faq_unanswered')
            except Exception:pass
        return _discord_reply(_faq.answer(q))
    return _discord_reply('Unknown command.')

def _day(v,default=None):
    try:return int(dt.datetime.strptime(v,'%Y-%m-%d').replace(tzinfo=dt.timezone.utc).timestamp()) if v else default
    except ValueError:return default

GA4_EARLIEST='2015-08-14'   # the Data API's first allowed date: "since GA4 tracking began"

def _window(start,end,period,today):
    """The one date window every number on the marketing page covers, Whop and GA4 alike, so rates that divide
    one by the other compare the same days. No dates: the last 30 days. period=7/30/90: that many days to today.
    period=all: all time (start/end empty)."""
    if period=='all':return '','',None,None
    if period in ('7','30','90'):start=end=''
    days=int(period) if period in ('7','90') else 30
    if _day(end) is None:end=today.isoformat()
    if _day(start) is None:start=(dt.date.fromisoformat(end)-dt.timedelta(days=days-1)).isoformat()
    return start,end,_day(start),_day(end)

@app.get('/admin/marketing',response_class=HTMLResponse)
async def admin_marketing(request:Request,start:str='',end:str='',basis:str='first',channel:str='',campaign:str='',
                    landing:str='',affiliate:str='',traffic:str='',period:str=''):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    basis='last' if basis=='last' else 'first'
    all_time=period=='all'
    start,end,s0,e0=_window(start,end,period,dt.datetime.now(dt.timezone.utc).date())
    with connect(cfg) as db:
        data=acquisition.report(cfg,db,start=s0,end=(e0+86400 if e0 else None),basis=basis,
                              channel=channel if channel in acquisition.CHANNELS else '',campaign=campaign[:120],
                              landing=landing[:120],affiliate=affiliate[:64],traffic=traffic if traffic in ('paid','organic') else '')
        community=acquisition.community_report(db,start=s0,end=(e0+86400 if e0 else None))
    # GA4 (visitors, leads, funnel): only when connected, cached; never estimated.
    ga=None;ga_error=ga4_data.NOT_CONFIGURED
    if ga4_data.configured(cfg):
        try:ga=await ga4_data.cached(cfg,connect,GA4_EARLIEST if all_time else start,'today' if all_time else end);ga_error=''
        except ga4_data.GA4Unavailable as exc:ga_error=str(exc)[:900]
        except Exception as exc:ga_error='GA4 request failed: '+type(exc).__name__
    return page(request,'admin_marketing.html',data=data,community=community,channels=acquisition.CHANNELS,ga=ga,ga_error=ga_error,
                f={'start':start,'end':end,'basis':basis,'channel':channel,'campaign':campaign,'landing':landing,
                   'affiliate':affiliate,'traffic':traffic},all_time=all_time,ga4=cfg.ga4_property_url,
                ga_mp=bool(cfg.ga4_measurement_id and cfg.ga4_api_secret))

@app.get('/admin/campaign-links',response_class=HTMLResponse)
def admin_campaign_links(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    return page(request,'admin_links.html',channels=acquisition.CHANNELS)

@app.get('/admin/attention',response_class=HTMLResponse)
def admin_attention(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:issues=attention.find_issues(db,cfg)
    return page(request,'admin_attention.html',issues=issues,
                alerts_on=alerts.valid_url(cfg.alert_webhook_url),worker_on=cfg.run_reconciler)

@app.get('/admin/lifecycle/{cid}')
async def admin_lifecycle(request:Request,cid:int):
    # Read-only: Whop membership GET + NinjaTrader license-list GET, no writes.
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    try:snap=await lifecycle.snapshot(cfg,engine,cid)
    except IntegrationError as exc:raise HTTPException(404,str(exc))
    if request.query_params.get('format')=='json':return JSONResponse(snap)
    return page(request,'admin_lifecycle.html',s=snap)

@app.post('/admin/reconcile/{cid}')
async def admin_reconcile(request:Request,cid:int):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    try:result=await engine.reconcile(cid)
    except IntegrationError as exc:result={'error':str(exc)}
    return page(request,'result.html',result=result)

@app.post('/webhooks/whop')
async def webhook(request:Request):
    if not cfg.whop_webhook_secret:raise HTTPException(503,'Webhook secret not configured')
    try:declared=int(request.headers.get('content-length','0'))
    except ValueError:raise HTTPException(400,'Invalid Content-Length')
    if declared>256*1024:raise HTTPException(413,'Oversized webhook')
    raw=await request.body()
    if len(raw)>256*1024:raise HTTPException(413,'Oversized webhook')
    if not verify_webhook(request.headers,raw,cfg.whop_webhook_secret):raise HTTPException(401,'Invalid webhook signature')
    try:event=json.loads(raw)
    except (ValueError,UnicodeDecodeError):raise HTTPException(400,'Invalid JSON')
    if not isinstance(event,dict) or not isinstance(event.get('type'),str):raise HTTPException(400,'Invalid webhook event')
    event_type=event['type'];mid=request.headers['webhook-id'];obj=event.get('data') or {}
    objid=(obj.get('membership_id') or ((obj.get('membership') or {}).get('id') if isinstance(obj.get('membership'),dict) else '') or (obj.get('id','') if event_type.startswith('membership.') else '')) if isinstance(obj,dict) else ''
    with connect(cfg) as db:
        cur=db.execute('INSERT OR IGNORE INTO webhook_events(webhook_id,event_type,object_id,received_at,state) VALUES(?,?,?,?,?)',
                       (mid,event_type[:120],str(objid)[:130],int(time.time()),'queued' if event_type in EVENTS else 'ignored'))
        duplicate=cur.rowcount==0
        # Revenue: the signed payment event itself is the source of truth (non-personal fields only).
        if event_type.startswith('payment.') and isinstance(obj,dict):
            acquisition.record_payment(db,obj,'webhook:'+event_type)
    # Durable event storage is immediate; reconciliation uses up-to-date Whop membership, not payload assumptions.
    return {'received':True,'duplicate':duplicate}

@app.post('/admin/handle-events')
async def handle_events(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:
        items=[dict(r) for r in db.execute("SELECT * FROM webhook_events WHERE state='queued' ORDER BY received_at LIMIT 50")]
    outcomes=[]
    for item in items:
        try:
            state=await handle_queued_event(cfg,engine.whop,engine,item)
            with connect(cfg) as db:
                db.execute('UPDATE webhook_events SET state=?,last_error=NULL WHERE webhook_id=?',
                           (state,item['webhook_id']))
        except Exception as exc:
            failed=failed_event_state(cfg,item,exc)
            with connect(cfg) as db:
                db.execute('UPDATE webhook_events SET state=?,last_error=? WHERE webhook_id=?',
                           (failed,str(exc)[:130],item['webhook_id']))
        outcomes.append(item['webhook_id'])
    return page(request,'result.html',result={'processed_events':len(outcomes),'unmapped_payment_events':'Review webhook events if object IDs do not match membership IDs'})


# ---- Live-stream overlay (OBS browser source) ------------------------------------------------
# /overlay/live is the 1920x1080 transparent page OBS loads; it polls /overlay/state.json.
# /admin/overlay is the control room. See youtube/LIVE_OVERLAY.md.
LIVE_LINK=('https://startuptrading.com/free-tools?utm_source=youtube&utm_medium=social'
           '&utm_campaign=live_stream&utm_content=overlay')

@app.get('/overlay/live')
def overlay_page(request:Request):
    # The page lives with its CSS, JS and fonts so it also works opened as a local file.
    q=request.url.query
    return RedirectResponse('/static/overlay/live.html'+('?'+q if q else ''),status_code=302)

@app.get('/overlay/state.json')
def overlay_state():
    with connect(cfg) as db:state=overlay.load(db)
    return JSONResponse(overlay.public(state),headers={'Access-Control-Allow-Origin':'*'})

@app.get('/admin/overlay',response_class=HTMLResponse)
def admin_overlay(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:state=overlay.load(db)
    return page(request,'admin_overlay.html',state_json=json.dumps(state),live_link=LIVE_LINK)

@app.post('/admin/overlay')
async def admin_overlay_save(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    try:raw=await request.json()
    except Exception:raise HTTPException(400,'Send the overlay state as JSON')
    try:state=overlay.clean(raw)
    except overlay.OverlayError as exc:return JSONResponse({'ok':False,'error':str(exc)},status_code=400)
    with connect(cfg) as db:overlay.save(db,state)
    return {'ok':True,'state':state}

@app.get('/live')
def live_link():
    # Backup for the startuptrading.com/live redirect (set up in GoHighLevel): same destination.
    return RedirectResponse(LIVE_LINK,status_code=302)


# ---- Discord: metrics, post queue with review, controlled pings ------------------------------
# /admin/discord shows acquisition, conversion, activation and retention numbers for the server and
# the post queue. Posts publish only after approval, and only when DISCORD_BOT_TOKEN is set.

def _discord_form(form):
    return {k:str(form.get(k) or '') for k in ('title','channel','text','ping','kind','at')}

@app.get('/admin/discord',response_class=HTMLResponse)
async def admin_discord(request:Request,msg:str='',err:str=''):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    from company import discord_server as _srv
    live=None;live_error=''
    if cfg.discord_bot_token:
        try:
            async with httpx.AsyncClient(timeout=10) as client:live=await discord_ops.live_numbers(cfg,connect,client)
        except Exception as exc:live_error='Discord request failed: '+type(exc).__name__
    with connect(cfg) as db:
        stats=discord_ops.summary(db);items=sorted(discord_ops.posts(db),key=lambda p:p['at'],reverse=True)
        community=acquisition.community_report(db)
    return page(request,'admin_discord.html',live=live,live_error=live_error,stats=stats,posts=items,community=community,
                channels=_srv.CHANNELS,pings=discord_ops.PINGS,invites=_srv.INVITES,token=bool(cfg.discord_bot_token),
                fmt=discord_ops.fmt_et,fmt_input=discord_ops.fmt_input,build=discord_ops.build_text,msg=msg[:200],err=err[:300])

def _back(msg='',err=''):
    return RedirectResponse('/admin/discord?'+urlencode({'msg':msg} if msg else {'err':err})+'#queue',status_code=303)

@app.post('/admin/discord/posts')
async def admin_discord_new(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form()
    try:
        with connect(cfg) as db:discord_ops.save_post(db,_discord_form(form))
        return _back('Draft saved. Review it, then approve it.')
    except discord_ops.OpsError as exc:return _back(err=str(exc))

@app.post('/admin/discord/posts/{post_id}')
async def admin_discord_post(request:Request,post_id:int):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    form=await request.form();action=form.get('action')
    try:
        with connect(cfg) as db:
            if action=='approve':discord_ops.approve(db,post_id);done='Approved. It publishes at its scheduled time.'
            elif action=='cancel':discord_ops.cancel(db,post_id);done='Cancelled.'
            elif action=='edit':discord_ops.save_post(db,_discord_form(form),post_id=post_id);done='Saved as a draft.'
            else:raise discord_ops.OpsError('Unknown action.')
        return _back(done)
    except discord_ops.OpsError as exc:return _back(err=str(exc))

@app.post('/admin/discord/sync-pins')
async def admin_discord_sync_pins(request:Request):
    """Has the concierge bot edit its pinned posts to match company/discord_content and post new ones."""
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    try:
        async with httpx.AsyncClient(timeout=15) as client:report=await discord_ops.sync_pins(cfg,connect,client)
    except discord_ops.OpsError as exc:return _back(err=str(exc))
    changed=[f'{f} in #{c}: {o}' for f,c,o in report if o!='unchanged']
    problems=[x for x in changed if 'error' in x or 'failed' in x or 'skipped' in x]
    text=('Pinned posts: '+('; '.join(changed) if changed else 'all already up to date')+'.')
    return _back(err=text) if problems else _back(text)

@app.post('/admin/discord/weekly')
async def admin_discord_weekly(request:Request):
    require_admin(request,cfg.admin_password,cfg.public_base_url)
    with connect(cfg) as db:made=discord_ops.add_weekly(db)
    return _back('Drafts added: '+', '.join(made) if made else 'Next week\'s drafts already exist.')

@app.get('/discord/stats')
async def discord_stats():
    """Public server size for the website's free Discord line: {"members": n, "online": n}, cached 10 minutes.
    An empty object when Discord can't be reached, so the page keeps its static text."""
    try:
        async with httpx.AsyncClient(timeout=8) as client:n=await discord_ops.public_counts(cfg,connect,client)
    except Exception:n=None
    body={'members':n['members'],'online':n['online']} if n else {}
    return JSONResponse(body,headers={'Access-Control-Allow-Origin':'*'})

@app.get('/discord/join/{source}')
def discord_join(source:str):
    """Tracked Discord invite: counts the click (no personal data), then goes to that source's invite."""
    from company import discord_server as _srv
    code=_srv.INVITES.get(source)
    if not code:return RedirectResponse('https://startuptrading.com/join?utm_source=discord&utm_medium=social',status_code=302)
    try:
        with connect(cfg) as db:discord_ops.record_use(db,'click_'+source)
    except Exception:pass
    return RedirectResponse(f'https://discord.gg/{code}',status_code=302)
