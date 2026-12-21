#!/usr/bin/env python3
"""Job Tracker Standalone - Phase 1"""
import sys,os,json,argparse,tempfile,shutil,datetime
from pathlib import Path
try:import fcntl;HAS_FCNTL=True
except:HAS_FCNTL=False
try:import msvcrt;HAS_MSVCRT=True
except:HAS_MSVCRT=False
SV=1;BK=3;LIM={"company":150,"jobTitle":150,"description":50000,"resume":512,"coverLetter":512,"appLink":1024,"notes":5000}
def empty_data():return{"version":SV,"preferences":{"preferredLanguage":"en","timezone":"UTC"},"applications":[],"kanban":[],"timeline":[],"notifications":[],"_meta":{"nextApplicationId":1,"nextKanbanId":1,"nextTimelineId":1,"nextNotificationId":1}}
class Lock:
	def __init__(self,p):self.p=p;self.f=None
	def acq(self):
		try:
			self.f=open(self.p,'w')
			if HAS_FCNTL:fcntl.flock(self.f.fileno(),fcntl.LOCK_EX)
			elif HAS_MSVCRT:msvcrt.locking(self.f.fileno(),msvcrt.LK_NBLCK,1)
			else:raise RuntimeError("No locking")
		except Exception as e:
			if self.f:self.f.close();self.f=None
			raise
	def rel(self):
		if self.f:
			try:
				if HAS_FCNTL:fcntl.flock(self.f.fileno(),fcntl.LOCK_UN)
				elif HAS_MSVCRT:msvcrt.locking(self.f.fileno(),msvcrt.LK_UNLCK,1)
			except:pass
			finally:self.f.close();self.f=None
	def __enter__(self):self.acq();return self
	def __exit__(self,*a):self.rel()
def resolve_path(a,e):
	p=a or e
	if not p:print("Error: --data or JT_DATA_FILE required",file=sys.stderr);sys.exit(2)
	if p.startswith("~"):p=os.path.expanduser(p)
	if not os.path.isabs(p):print(f"Error: absolute path required: {p}",file=sys.stderr);sys.exit(2)
	if ".." in Path(p).parts:print(f"Error: .. not allowed: {p}",file=sys.stderr);sys.exit(2)
	return os.path.abspath(p)
def load_data(p):
	if not os.path.exists(p):print(f"Error: not found: {p}",file=sys.stderr);sys.exit(1)
	try:
		with open(p)as f:d=json.load(f)
	except Exception as e:print(f"Error: {e}",file=sys.stderr);sys.exit(1)
	if d.get("version")!=SV:print(f"Error: version {d.get('version')}",file=sys.stderr);sys.exit(2)
	return d
def save_data(p,d):
	try:
		dr=os.path.dirname(p)or'.'
		s=json.dumps(d,indent=2).encode()
		with tempfile.NamedTemporaryFile(mode='wb',dir=dr,delete=False,prefix='.jt-')as t:
			t.write(s);t.flush();os.fsync(t.fileno());tp=t.name
		os.replace(tp,p)
		try:df=os.open(dr,os.O_RDONLY);os.fsync(df);os.close(df)
		except:pass
	except Exception as e:print(f"Error save: {e}",file=sys.stderr);sys.exit(1)
def rotate_bak(p,mx=BK):
	dr=os.path.dirname(p)or'.'
	nm=os.path.basename(p)
	for i in range(mx,0,-1):
		o=os.path.join(dr,f"{nm}.bak.{i}")
		n=os.path.join(dr,f"{nm}.bak.{i+1}")
		if i==mx and os.path.exists(o):
			try:os.unlink(o)
			except:pass
		elif os.path.exists(o):
			try:os.replace(o,n)
			except:pass
	try:shutil.copy2(p,os.path.join(dr,f"{nm}.bak.1"));os.chmod(os.path.join(dr,f"{nm}.bak.1"),0o600)
	except:pass
def val_inp(co,jt,**kw):
	e=[]
	if not co or len(co)>LIM["company"]:e.append("company too long")
	if not jt or len(jt)>LIM["jobTitle"]:e.append("jobTitle too long")
	for k,mx in [("description","description"),("resume","resume"),("coverLetter","coverLetter"),("appLink","appLink")]:
		v=kw.get(k,"")
		if v and len(v)>LIM.get(mx,10000):e.append(f"{k} too long")
	if kw.get("appLink") and not kw["appLink"].startswith(("http://","https://")):e.append("appLink must http(s)")
	dt=kw.get("interviewDate","")
	if dt:
		try:datetime.datetime.strptime(dt,"%Y-%m-%d")
		except:e.append("date format YYYY-MM-DD")
	tm=kw.get("interviewTime","")
	if tm:
		try:datetime.datetime.strptime(tm,"%H:%M")
		except:e.append("time format HH:MM")
	return e
def cmd_init(p,ov=False):
	if os.path.exists(p) and not ov:print(f"Error: exists {p}",file=sys.stderr);sys.exit(1)
	os.makedirs(os.path.dirname(p)or'.',exist_ok=True)
	with Lock(p+".lock"):save_data(p,empty_data())
	try:Path(p+".lock").touch(mode=0o600,exist_ok=True)
	except:pass
	print(f"Initialized: {p}")
def cmd_bak(p):
	with Lock(p+".lock"):
		if not os.path.exists(p):print(f"Error: {p}",file=sys.stderr);sys.exit(1)
		rotate_bak(p)
		print(f"Backup: {p}.bak.1")
def cmd_restore(p,bn=1):
	bp=f"{p}.bak.{bn}"
	if not os.path.exists(bp):print(f"Error: {bp}",file=sys.stderr);sys.exit(1)
	try:
		with open(bp,'rb')as f:bb=f.read()
	except Exception as e:print(f"Error: {e}",file=sys.stderr);sys.exit(1)
	with Lock(p+".lock"):
		if os.path.exists(p):rotate_bak(p)
		try:
			with open(p,'wb')as f:f.write(bb);f.flush();os.fsync(f.fileno())
		except Exception as e:print(f"Error: {e}",file=sys.stderr);sys.exit(1)
	print(f"Restored: {bp}")
def cmd_val(p):
	if not os.path.exists(p):print(f"Error: {p}",file=sys.stderr);sys.exit(1)
	try:
		with open(p)as f:d=json.load(f)
		if d.get("version")!=SV:raise ValueError("version")
	except Exception as e:print(f"Error: {e}",file=sys.stderr);sys.exit(2)
	print("OK: valid")
def cmd_create(p,co,jt,**kw):
	e=val_inp(co,jt,**kw)
	if e:
		for x in e:print(f"Error: {x}",file=sys.stderr)
		sys.exit(2)
	with Lock(p+".lock"):
		d=load_data(p);rotate_bak(p)
		aid=d["_meta"]["nextApplicationId"]
		now=datetime.datetime.now(datetime.timezone.utc).isoformat()
		app={"id":aid,"company":co,"jobTitle":jt,"description":kw.get("description",""),"resume":kw.get("resume",""),"coverLetter":kw.get("coverLetter",""),"appLink":kw.get("appLink",""),"interviewDate":kw.get("interviewDate",""),"interviewTime":kw.get("interviewTime",""),"notes":kw.get("notes",""),"status":kw.get("status","APPLIED"),"kanbanCardId":None,"createdAt":now,"updatedAt":now}
		d["applications"].append(app)
		d["_meta"]["nextApplicationId"]+=1
		eid=d["_meta"]["nextTimelineId"]
		d["timeline"].append({"id":eid,"applicationId":aid,"type":"APPLICATION_SUBMITTED","timestamp":now,"details":f"Submitted"})
		d["_meta"]["nextTimelineId"]+=1
		nid=d["_meta"]["nextNotificationId"]
		d["notifications"].append({"id":nid,"applicationId":aid,"type":"NEW_JOB","timestamp":now,"message":f"{jt} at {co}","read":False})
		d["_meta"]["nextNotificationId"]+=1
		if kw.get("create_kanban_card"):
			cid=d["_meta"]["nextKanbanId"]
			d["kanban"].append({"id":cid,"title":f"{jt} — {co}","status":app["status"],"applicationId":aid})
			d["_meta"]["nextKanbanId"]+=1
			app["kanbanCardId"]=cid
		save_data(p,d)
	print(f"Created #{aid}")
	if kw.get("json_output"):print(json.dumps(app,indent=2))
def cmd_get(p,aid,js=False):
	d=load_data(p)
	a=next((x for x in d["applications"] if x["id"]==aid),None)
	if not a:print(f"Error: #{aid}",file=sys.stderr);sys.exit(1)
	if js:print(json.dumps(a,indent=2))
	else:print(f"#{a['id']}: {a['jobTitle']} - {a['company']} ({a['status']})")
def cmd_list(p,js=False):
	d=load_data(p)
	if js:print(json.dumps(d["applications"],indent=2))
	else:
		if not d["applications"]:print("No applications")
		else:
			for a in d["applications"]:print(f"#{a['id']}: {a['jobTitle']} - {a['company']} ({a['status']})")
def cmd_update(p,aid,**kw):
	with Lock(p+".lock"):
		d=load_data(p);ai=next((i for i,a in enumerate(d["applications"]) if a["id"]==aid),None)
		if ai is None:print(f"Error: #{aid}",file=sys.stderr);sys.exit(1)
		a=d["applications"][ai];os=a["status"];rotate_bak(p)
		for k in ["company","jobTitle","status","interviewDate","interviewTime"]:
			if k in kw and kw[k]:a[k]=kw[k]
		a["updatedAt"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
		if "status" in kw and kw["status"] and kw["status"]!=os:
			eid=d["_meta"]["nextTimelineId"]
			d["timeline"].append({"id":eid,"applicationId":aid,"type":"STATUS_CHANGED","timestamp":a["updatedAt"],"details":f"{os}→{kw['status']}"})
			d["_meta"]["nextTimelineId"]+=1
		save_data(p,d)
	print(f"Updated #{aid}")
def cmd_patch(p,aid,**kw):
	with Lock(p+".lock"):
		d=load_data(p);ai=next((i for i,a in enumerate(d["applications"]) if a["id"]==aid),None)
		if ai is None:print(f"Error: #{aid}",file=sys.stderr);sys.exit(1)
		a=d["applications"][ai];os=a["status"];rotate_bak(p)
		for k,v in kw.items():
			if v is not None:a[k]=v
		a["updatedAt"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
		if "status" in kw and kw["status"] and kw["status"]!=os:
			eid=d["_meta"]["nextTimelineId"]
			d["timeline"].append({"id":eid,"applicationId":aid,"type":"STATUS_CHANGED","timestamp":a["updatedAt"],"details":f"{os}→{kw['status']}"})
			d["_meta"]["nextTimelineId"]+=1
		save_data(p,d)
	print(f"Updated #{aid}")
def cmd_del(p,aid,yes=False):
	if not yes:print(f"Error: use --yes",file=sys.stderr);sys.exit(2)
	with Lock(p+".lock"):
		d=load_data(p);ai=next((i for i,a in enumerate(d["applications"]) if a["id"]==aid),None)
		if ai is None:print(f"Error: #{aid}",file=sys.stderr);sys.exit(1)
		rotate_bak(p)
		d["applications"][ai]["deletedApplication"]=True
		d["applications"][ai]["updatedAt"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
		for e in d["timeline"]:
			if e.get("applicationId")==aid:e["deletedApplication"]=True
		for n in d["notifications"]:
			if n.get("applicationId")==aid:n["deletedApplication"]=True
		save_data(p,d)
	print(f"Deleted #{aid}")
def main():
	p=argparse.ArgumentParser()
	p.add_argument("--data",default=None)
	p.add_argument("--json",action="store_true")
	sp=p.add_subparsers(dest="cmd")
	sp.add_parser("init").add_argument("--confirm-overwrite",action="store_true")
	sp.add_parser("backup")
	sp.add_parser("restore").add_argument("--backup-num",type=int,default=1)
	sp.add_parser("validate-data")
	cp=sp.add_parser("create-app")
	cp.add_argument("--company",required=True)
	cp.add_argument("--job-title",required=True)
	cp.add_argument("--description",default="")
	cp.add_argument("--resume",default="")
	cp.add_argument("--cover-letter",default="")
	cp.add_argument("--app-link",default="")
	cp.add_argument("--notes",default="")
	cp.add_argument("--status",default="APPLIED")
	cp.add_argument("--interview-date",default="")
	cp.add_argument("--interview-time",default="")
	cp.add_argument("--create-kanban-card",action="store_true")
	gp=sp.add_parser("get-app")
	gp.add_argument("app_id",type=int)
	sp.add_parser("list-apps")
	up=sp.add_parser("update-app")
	up.add_argument("app_id",type=int)
	up.add_argument("--company",default=None)
	up.add_argument("--job-title",default=None)
	up.add_argument("--status",default=None)
	up.add_argument("--interview-date",default=None)
	up.add_argument("--interview-time",default=None)
	pp=sp.add_parser("patch-app")
	pp.add_argument("app_id",type=int)
	pp.add_argument("--company",default=None)
	pp.add_argument("--status",default=None)
	dp=sp.add_parser("delete-app")
	dp.add_argument("app_id",type=int)
	dp.add_argument("--yes",action="store_true")
	a=p.parse_args()
	dp=resolve_path(a.data,os.environ.get("JT_DATA_FILE"))
	if a.cmd=="init":cmd_init(dp,a.confirm_overwrite)
	elif a.cmd=="backup":cmd_bak(dp)
	elif a.cmd=="restore":cmd_restore(dp,a.backup_num)
	elif a.cmd=="validate-data":cmd_val(dp)
	elif a.cmd=="create-app":cmd_create(dp,a.company,a.job_title,description=a.description,resume=a.resume,coverLetter=a.cover_letter,appLink=a.app_link,notes=a.notes,status=a.status,interviewDate=a.interview_date,interviewTime=a.interview_time,create_kanban_card=a.create_kanban_card,json_output=a.json)
	elif a.cmd=="get-app":cmd_get(dp,a.app_id,a.json)
	elif a.cmd=="list-apps":cmd_list(dp,a.json)
	elif a.cmd=="update-app":cmd_update(dp,a.app_id,company=a.company,jobTitle=a.job_title,status=a.status,interviewDate=a.interview_date,interviewTime=a.interview_time)
	elif a.cmd=="patch-app":cmd_patch(dp,a.app_id,company=a.company,status=a.status)
	elif a.cmd=="delete-app":cmd_del(dp,a.app_id,a.yes)
	else:p.print_help();sys.exit(1)
if __name__=="__main__":main()
