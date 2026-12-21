"""Local MOCK-mode runner for thecorporatebean.com (Flask app in ./deploy).
- Replaces Google Sheets / Cloudinary / Facebook+Instagram Graph API / Gmail with in-memory fakes.
- Adds /demo (auto-login) and /admin (local admin panel). app.py is NOT modified.
Admin login: admin / admin123 (override with ADMIN_USER / ADMIN_PASS env vars)."""
import os, sys, time, base64, datetime
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deploy")
os.chdir(HERE); sys.path.insert(0, HERE)
os.environ.setdefault("FLASK_SECRET_KEY", "local-dev-secret")

import gspread, requests, cloudinary.uploader
from google.oauth2 import service_account
from werkzeug.security import generate_password_hash
service_account.Credentials.from_service_account_file = classmethod(lambda cls, *a, **k: object())

USER_HEAD = ["user_id","name","email","password","facebook_access_token","facebook_page_id","instagram_user_id","instagram_access_token"]
MEDIA_HEAD = ["media_url","media_type","caption","posted","cloudinary_url"]
DEMO_ID = "demo-user"
LOG = []   # mock publish / email log

class WS:
    def __init__(s, head): s.rows=[list(head)]
    def get_all_records(s): return [dict(zip(s.rows[0], r + [""]*(len(s.rows[0])-len(r)))) for r in s.rows[1:]]
    def col_values(s, c): return [r[c-1] if len(r)>=c else "" for r in s.rows]
    def append_row(s, v, *a, **k): s.rows.append(list(v))
    def update_cell(s, r, c, v):
        row=s.rows[r-1]; row += [""]*(c-len(row)); row[c-1]=v
    def row_values(s, r): return s.rows[r-1]

def svg(label, color):
    x=f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="640"><rect width="640" height="640" fill="{color}"/><text x="320" y="340" font-size="48" fill="white" text-anchor="middle" font-family="Arial">{label}</text></svg>'
    return "data:image/svg+xml;base64,"+base64.b64encode(x.encode()).decode()
VIDEO="https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"
def sample_media():
    ms = WS(MEDIA_HEAD)
    for i,(l,c) in enumerate([("Summer Sale","#2563eb"),("New Arrival","#db2777"),("Weekend Deal","#16a34a")],1):
        u=svg(l,c); ms.rows.append([u,"image",f"{l} - demo caption #{i}","No",u])
    ms.rows.append([VIDEO,"video","Demo video reel","No",VIDEO])
    return ms

class SS:
    def __init__(s): s.reset()
    def reset(s):
        s.w={"Users": WS(USER_HEAD)}
        s.w["Users"].rows.append([DEMO_ID,"Demo User","demo@demo.com",generate_password_hash("demo1234"),"demo-fb-token","demo-page-id","demo-ig-id","demo-ig-token"])
        s.w[DEMO_ID]=sample_media()
    def worksheet(s, n):
        if n not in s.w:
            if n in s.w["Users"].col_values(1):   # new signup: auto-create sample media sheet
                s.w[n]=sample_media()
            else: raise gspread.exceptions.WorksheetNotFound(n)
        return s.w[n]
class Client:
    ss=SS()
    def open(s, n): return s.ss
gspread.authorize = lambda c: Client()

import app as site

# ---- mock external services ----
class FakeResp:
    ok=True; status_code=200
    def __init__(s,j): s._j=j
    def json(s): return s._j
_rp, _rg = requests.post, requests.get
def fake_post(url,*a,**k):
    if "graph.facebook.com" in url:
        LOG.append((datetime.datetime.now().strftime("%H:%M:%S"), "graph-api", url.replace("https://graph.facebook.com/",""), str((k.get("data") or {}).get("caption",""))[:60]))
        return FakeResp({"id":"mock-"+str(int(time.time()))})
    return _rp(url,*a,**k)
def fake_get(url,*a,**k):
    if "graph.facebook.com" in url: return FakeResp({"status_code":"FINISHED"})
    return _rg(url,*a,**k)
requests.post, requests.get = fake_post, fake_get
cloudinary.uploader.upload = lambda url,**k: {"secure_url":url}
site.time.sleep = lambda s: None
def fake_mail(to, code):
    LOG.append((datetime.datetime.now().strftime("%H:%M:%S"),"email",to,f"reset code {code}"))
    print(f"[MOCK] reset code for {to}: {code}", flush=True); return True
site.send_reset_code_email = fake_mail
# make /test-cloudinary report ok
cloudinary.config(cloud_name="mock", api_key="mock", api_secret="mock")

from flask import session, redirect, request, render_template_string, url_for
app = site.app
users_ws = lambda: Client.ss.w["Users"]

@app.route("/demo")
def demo_login():
    session["user_id"]=DEMO_ID; return redirect("/dashboard")

# ---- admin panel ----
ADMIN_USER=os.getenv("ADMIN_USER","admin"); ADMIN_PASS=os.getenv("ADMIN_PASS","admin123")
LAYOUT = """<!doctype html><meta charset=utf-8><title>Admin</title><style>
body{margin:0;font-family:Arial;background:#111827;color:#fff}nav{background:#1f2937;padding:14px 30px;display:flex;gap:20px;align-items:center}
nav a{color:#93c5fd;text-decoration:none}nav b{margin-right:auto}main{padding:30px;max-width:1100px;margin:auto}
table{width:100%;border-collapse:collapse;background:#1f2937;border-radius:8px}td,th{padding:10px;border-bottom:1px solid #374151;text-align:left;font-size:14px}
button,.b{background:#2563eb;color:#fff;border:0;padding:7px 12px;border-radius:6px;cursor:pointer;text-decoration:none;font-size:13px}.r{background:#dc2626}.g{background:#16a34a}
input,select{padding:8px;border-radius:6px;border:0;margin:3px}.card{background:#1f2937;padding:18px;border-radius:10px;margin:0 12px 12px 0;display:inline-block;min-width:150px}
.card h2{margin:0;font-size:30px}form.i{display:inline}.ok{color:#4ade80}.no{color:#f87171}img{height:36px;border-radius:4px}</style>
<nav><b>⚙ Admin (MOCK MODE)</b><a href=/admin>Dashboard</a><a href=/admin/users>Users</a><a href=/admin/log>Activity log</a><a href=/demo>Demo login</a><a href=/>Site</a><a href=/admin/logout>Logout</a></nav>
<main>{{body|safe}}</main>"""
def page(body): return render_template_string(LAYOUT, body=body)
def guard():
    return None if session.get("admin") else redirect("/admin/login")

@app.route("/admin/login", methods=["GET","POST"])
def admin_login():
    msg=""
    if request.method=="POST":
        if request.form["u"]==ADMIN_USER and request.form["p"]==ADMIN_PASS:
            session["admin"]=True; return redirect("/admin")
        msg="<p class=no>Wrong credentials</p>"
    return page(f"<h2>Admin login</h2>{msg}<form method=post><input name=u placeholder=username><input name=p type=password placeholder=password><button>Login</button></form><p>Default: admin / admin123</p>")
@app.route("/admin/logout")
def admin_logout(): session.pop("admin",None); return redirect("/admin/login")

@app.route("/admin")
def admin_home():
    g=guard()
    if g: return g
    recs=users_ws().get_all_records()
    fb=sum(1 for u in recs if u["facebook_access_token"] and u["facebook_page_id"])
    ig=sum(1 for u in recs if u["instagram_user_id"] and u["instagram_access_token"])
    posted=pending=0
    for k,w in Client.ss.w.items():
        if k=="Users": continue
        for r in w.get_all_records():
            if str(r["posted"]).lower()=="yes": posted+=1
            else: pending+=1
    cards="".join(f"<div class=card><h2>{n}</h2>{l}</div>" for n,l in [(len(recs),"Users"),(fb,"Facebook connected"),(ig,"Instagram connected"),(posted,"Posts published"),(pending,"Posts pending"),(len(LOG),"Mock API/email events")])
    return page(f"<h1>Dashboard</h1>{cards}<form method=post action=/admin/reset onsubmit=\"return confirm('Reset all mock data?')\"><button class=r>Reset all mock data</button></form>")

@app.route("/admin/reset", methods=["POST"])
def admin_reset():
    g=guard()
    if g: return g
    Client.ss.reset(); LOG.clear(); return redirect("/admin")

@app.route("/admin/users")
def admin_users():
    g=guard()
    if g: return g
    rows=""
    for i,u in enumerate(users_ws().get_all_records(),2):
        c=lambda x:"<span class=ok>✔</span>" if x else "<span class=no>✘</span>"
        uid=u["user_id"]
        rows+=f"""<tr><td>{u['name']}</td><td>{u['email']}</td><td>FB {c(u['facebook_access_token'] and u['facebook_page_id'])} IG {c(u['instagram_user_id'] and u['instagram_access_token'])}</td>
<td><a class=b href=/admin/user/{uid}>Media</a> <a class="b g" href=/admin/impersonate/{uid}>Login as</a>
<form class=i method=post action=/admin/user/{uid}/password><input name=pw placeholder="new password" size=12><button>Set pw</button></form>
<form class=i method=post action=/admin/user/{uid}/delete onsubmit="return confirm('Delete user?')"><button class=r>Delete</button></form></td></tr>"""
    add="<h3>Add user</h3><form method=post action=/admin/users/add><input name=name placeholder=name><input name=email placeholder=email><input name=pw placeholder=password><button>Add</button></form>"
    return page(f"<h1>Users</h1><table><tr><th>Name<th>Email<th>Connections<th>Actions</tr>{rows}</table>{add}")

@app.route("/admin/users/add", methods=["POST"])
def admin_add():
    g=guard()
    if g: return g
    import uuid
    users_ws().append_row([str(uuid.uuid4()),request.form["name"],request.form["email"].strip().lower(),generate_password_hash(request.form["pw"] or "password123")])
    return redirect("/admin/users")
def _row(uid):
    for i,u in enumerate(users_ws().get_all_records(),2):
        if u["user_id"]==uid: return i
@app.route("/admin/user/<uid>/delete", methods=["POST"])
def admin_del(uid):
    g=guard()
    if g: return g
    r=_row(uid)
    if r: users_ws().rows.pop(r-1)
    Client.ss.w.pop(uid,None); return redirect("/admin/users")
@app.route("/admin/user/<uid>/password", methods=["POST"])
def admin_pw(uid):
    g=guard()
    if g: return g
    r=_row(uid)
    if r and request.form["pw"]: users_ws().update_cell(r,4,generate_password_hash(request.form["pw"]))
    return redirect("/admin/users")
@app.route("/admin/impersonate/<uid>")
def admin_imp(uid):
    g=guard()
    if g: return g
    session["user_id"]=uid; return redirect("/dashboard")

@app.route("/admin/user/<uid>")
def admin_media(uid):
    g=guard()
    if g: return g
    try: w=Client.ss.worksheet(uid)
    except Exception: return page("<p>No such user.</p>")
    rows=""
    for i,m in enumerate(w.get_all_records(),2):
        done=str(m["posted"]).lower()=="yes"
        prev=f"<img src='{m['cloudinary_url']}'>" if m["media_type"]=="image" else "🎬"
        rows+=f"""<tr><td>{i}<td>{prev}<td>{m['media_type']}<td>{m['caption']}<td>{'<span class=ok>posted</span>' if done else 'pending'}
<td><form class=i method=post action=/admin/user/{uid}/toggle/{i}><button>{'Mark pending' if done else 'Mark posted'}</button></form>
<form class=i method=post action=/admin/user/{uid}/mdel/{i}><button class=r>Delete</button></form></td></tr>"""
    add=f"<h3>Add media</h3><form method=post action=/admin/user/{uid}/madd><input name=url placeholder='media url' size=40><select name=type><option>image<option>video</select><input name=caption placeholder=caption><button>Add</button></form>"
    return page(f"<h1>Media for {uid}</h1><table><tr><th>Row<th>Preview<th>Type<th>Caption<th>Status<th></tr>{rows}</table>{add}<p><a class=b href=/admin/users>← Users</a></p>")
@app.route("/admin/user/<uid>/toggle/<int:r>", methods=["POST"])
def admin_toggle(uid,r):
    g=guard()
    if g: return g
    w=Client.ss.worksheet(uid); w.update_cell(r,4,"No" if str(w.rows[r-1][3]).lower()=="yes" else "Yes"); return redirect(f"/admin/user/{uid}")
@app.route("/admin/user/<uid>/mdel/<int:r>", methods=["POST"])
def admin_mdel(uid,r):
    g=guard()
    if g: return g
    Client.ss.worksheet(uid).rows.pop(r-1); return redirect(f"/admin/user/{uid}")
@app.route("/admin/user/<uid>/madd", methods=["POST"])
def admin_madd(uid):
    g=guard()
    if g: return g
    u=request.form["url"]; Client.ss.worksheet(uid).append_row([u,request.form["type"],request.form["caption"],"No",u]); return redirect(f"/admin/user/{uid}")

@app.route("/admin/log")
def admin_log():
    g=guard()
    if g: return g
    rows="".join(f"<tr><td>{a}<td>{b}<td>{c}<td>{d}</tr>" for a,b,c,d in reversed(LOG)) or "<tr><td colspan=4>No events yet</tr>"
    return page(f"<h1>Mock activity log</h1><p>Every Facebook/Instagram Graph call and email the app would have made.</p><table><tr><th>Time<th>Type<th>Target<th>Detail</tr>{rows}</table>")

app.run(host="127.0.0.1", port=5000, debug=False)
