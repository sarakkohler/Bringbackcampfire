"""Small WSGI site with private SQLite signup storage and organizer tools."""
import base64, csv, hashlib, hmac, html, io, json, os, re, sqlite3, time, urllib.request
from pathlib import Path
from urllib.parse import parse_qs
from datetime import datetime, timezone
from wsgiref.simple_server import make_server

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('DATABASE_PATH', ROOT / 'data' / 'signups.sqlite3'))
RECIPIENT = os.environ.get('DIGEST_TO', 'sarakkohler@gmail.com')
EMAIL_RE = re.compile(r'^[^\s@<>;,]+@[^\s@<>;,]+\.[^\s@<>;,]+$')

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS signups (email TEXT PRIMARY KEY COLLATE NOCASE, created_at TEXT NOT NULL)')
    return db

def addresses():
    with connect() as db:
        return db.execute('SELECT email, created_at FROM signups ORDER BY created_at, email').fetchall()

def csv_bytes(rows):
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(['email','signed_up_utc'])
    for email, created in rows:
        # Guard spreadsheet users against formula injection.
        if email[0] in '=+-@\t\r': email = "'" + email
        writer.writerow([email, created])
    return out.getvalue().encode('utf-8-sig')

def send_digest(rows):
    key = os.environ.get('RESEND_API_KEY')
    sender = os.environ.get('DIGEST_FROM')
    if not key or not sender:
        raise RuntimeError('Email delivery is not configured. Set RESEND_API_KEY and DIGEST_FROM, or download the CSV.')
    payload = {'from':sender,'to':[RECIPIENT], 'subject':f'Crampfire signup list — {len(rows)} addresses',
               'text':f'Attached is the complete list of {len(rows)} email addresses collected by Bring back Crampfire. Keep this list private and use it only for this initiative.',
               'attachments':[{'filename':'crampfire-signups.csv','content':base64.b64encode(csv_bytes(rows)).decode()}]}
    request = urllib.request.Request('https://api.resend.com/emails', data=json.dumps(payload).encode(), headers={'Authorization':'Bearer '+key,'Content-Type':'application/json','User-Agent':'BringBackCrampfire/1.0'}, method='POST')
    with urllib.request.urlopen(request,timeout=20) as response:
        if not 200 <= response.status < 300: raise RuntimeError('Mail provider did not accept the message.')
        return json.load(response)

def respond(start, status, body, kind='text/html; charset=utf-8', extra=()):
    if isinstance(body,str): body=body.encode()
    start(status,[('Content-Type',kind),('Content-Length',str(len(body))),('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),('Cache-Control','no-store'),('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")]+list(extra))
    return [body]

def result(start,status,message):
    return respond(start,status,json.dumps({'message':message}), 'application/json; charset=utf-8')

def read_form(env):
    try: size=int(env.get('CONTENT_LENGTH') or 0)
    except ValueError: raise ValueError('Invalid request')
    if not 0 < size <= 4096: raise ValueError('Invalid request size')
    return parse_qs(env['wsgi.input'].read(size).decode('utf-8'),keep_blank_values=True,max_num_fields=10)

def authenticated(env):
    password=os.environ.get('ADMIN_PASSWORD','')
    if len(password)<16: return False
    try:
        scheme, encoded=env.get('HTTP_AUTHORIZATION','').split(' ',1)
        if scheme.lower()!='basic': return False
        supplied=base64.b64decode(encoded,validate=True)
        expected=('organizer:'+password).encode()
        return hmac.compare_digest(supplied,expected)
    except Exception: return False

def csrf():
    return hmac.new(os.environ['ADMIN_PASSWORD'].encode(),b'crampfire-admin-v1',hashlib.sha256).hexdigest()

def admin_page(start,message='',status='200 OK'):
    rows=addresses()
    configured=bool(os.environ.get('RESEND_API_KEY') and os.environ.get('DIGEST_FROM'))
    msg=f'<p role="status">{html.escape(message)}</p>' if message else ''
    disabled='' if configured and rows else ' disabled'
    page=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Crampfire organizer</title><style>body{{font:17px/1.6 system-ui;background:#101a2c;color:#f1f4fa;max-width:650px;margin:65px auto;padding:0 22px}}a{{color:#d5e5ff}}button{{font:inherit;padding:10px 16px;border-radius:8px;border:0;background:#e1ebfc;color:#122039;cursor:pointer}}button:disabled{{opacity:.5;cursor:default}}form{{margin:20px 0}}.num{{font-size:3rem;margin:0;line-height:1.2}}small{{color:#c5d0e1}}input{{font:inherit;padding:8px;max-width:100%;margin-bottom:8px}}hr{{border:0;border-top:1px solid #526079;margin:28px 0}}</style><h1>Crampfire organizer</h1><p class="num">{len(rows)}</p><p>Unique email signups</p>{msg}<p><a href="/admin/export">Download complete email list (CSV)</a></p><form method="post" action="/admin/digest"><input type="hidden" name="csrf" value="{csrf()}"><button type="submit"{disabled}>Email complete list to organizer</button></form><small>Destination: {html.escape(RECIPIENT)}. {'Email service configured.' if configured else 'Email service not configured; CSV export is available.'} This sends one message to the organizer, not to subscribers.</small><hr><form method="post" action="/admin/remove"><input type="hidden" name="csrf" value="{csrf()}"><label for="remove">Remove an address on request</label><br><input type="email" name="email" id="remove" required maxlength="254" placeholder="Email address"><br><button type="submit">Remove address</button></form><p><a href="/">Return to homepage</a></p></html>'''
    return respond(start,status,page)

def application(env,start):
    path=env.get('PATH_INFO','/'); method=env.get('REQUEST_METHOD','GET')
    if path=='/' and method=='GET': return respond(start,'200 OK',(ROOT/'index.html').read_bytes())
    if path=='/health' and method=='GET': return respond(start,'200 OK','ok','text/plain')
    if path=='/api/signup' and method=='POST':
        try: form=read_form(env)
        except (ValueError,UnicodeError): return result(start,'400 Bad Request','Invalid submission. Please try again.')
        if form.get('website',[''])[0]: return result(start,'200 OK','Thank you for signing up.')
        email=form.get('email',[''])[0].strip()
        if len(email)>254 or not EMAIL_RE.fullmatch(email) or any(ord(c)<32 for c in email): return result(start,'400 Bad Request','Please enter a valid email address.')
        try:
            with connect() as db:
                db.execute('INSERT OR IGNORE INTO signups VALUES (?,?)',(email,datetime.now(timezone.utc).isoformat(timespec='seconds')))
        except sqlite3.Error: return result(start,'503 Service Unavailable','Unable to save your signup. Please try again later.')
        return result(start,'200 OK','Thank you! Your email address has been received. Please also send the commitment email described above.')
    if path=='/admin' or path.startswith('/admin/'):
        if not authenticated(env): return respond(start,'401 Unauthorized','Organizer login required.','text/plain', [('WWW-Authenticate','Basic realm="Crampfire organizer", charset="UTF-8"')])
        if path=='/admin' and method=='GET': return admin_page(start)
        if path=='/admin/export' and method=='GET': return respond(start,'200 OK',csv_bytes(addresses()),'text/csv; charset=utf-8',[('Content-Disposition','attachment; filename="crampfire-signups.csv"')])
        if path in ('/admin/digest','/admin/remove') and method=='POST':
            try: form=read_form(env)
            except (ValueError,UnicodeError): return admin_page(start,'Invalid request.','400 Bad Request')
            if not hmac.compare_digest(form.get('csrf',[''])[0],csrf()): return admin_page(start,'Invalid request.','403 Forbidden')
            if path=='/admin/remove':
                with connect() as db:
                    deleted=db.execute('DELETE FROM signups WHERE email=?',(form.get('email',[''])[0].strip(),)).rowcount
                return admin_page(start,'Address removed.' if deleted else 'No matching address found.')
            rows=addresses()
            if not rows: return admin_page(start,'No signups to send.')
            try: send_digest(rows)
            except RuntimeError as error: return admin_page(start,str(error),'503 Service Unavailable')
            except Exception: return admin_page(start,'Email provider did not confirm acceptance. Check the provider settings or use CSV export.','502 Bad Gateway')
            return admin_page(start,f'Email provider accepted the message with {len(rows)} addresses. Check your inbox for delivery.')
    return respond(start,'404 Not Found','Not found.','text/plain')

if __name__=='__main__':
    port=int(os.environ.get('PORT','8000'))
    print(f'Open http://localhost:{port}',flush=True)
    with make_server('0.0.0.0',port,application) as server: server.serve_forever()
