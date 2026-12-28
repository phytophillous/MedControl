"""Optional real-browser smoke check using an installed Chromium browser.

Run in a test environment with playwright and requests. The application Python
must have the MedControl app extra. All servers bind only to loopback.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time

import requests
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def _port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]


def _wait(session, url, process, headers=None):
    deadline = time.monotonic()+40
    while time.monotonic()<deadline:
        if process.poll() is not None:
            raise RuntimeError("local application exited before readiness")
        try:
            if session.get(url,headers=headers,timeout=1).status_code==200:
                return
        except requests.RequestException:
            pass
        time.sleep(.2)
    raise TimeoutError("local application did not become ready")


def _stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def _fill(page,label,value):
    field = page.get_by_label(label,exact=True)
    field.fill(str(value))
    field.press("Enter")


def _connect_review(page, web, api_port, review_id, reviewer):
    page.goto(web,wait_until="domcontentloaded")
    page.get_by_role("tab",name="Review Workspace").click()
    page.get_by_text("Team API session",exact=True).click()
    _fill(page,"Local API port",api_port)
    # Port-scoped widgets are recreated after the Streamlit rerun. Wait for
    # the new key before entering a credential or queue ID.
    review_field = page.locator(f".st-key-api_id_{api_port}").get_by_label("Review session ID",exact=True)
    token_field = page.locator(f".st-key-api_token_{api_port}").get_by_label("Team bearer credential",exact=True)
    review_field.fill(review_id,timeout=15000)
    review_field.press("Enter")
    token_field.fill(reviewer,timeout=15000)
    token_field.press("Enter")
    page.get_by_text("Team review history",exact=True).wait_for(timeout=30000)


def run(python: Path,browser_path: Path,artifacts: Path):
    artifacts.mkdir(parents=True,exist_ok=True)
    web_port,api_port = _port(),_port()
    while api_port==web_port:
        api_port = _port()
    web,api = f"http://127.0.0.1:{web_port}",f"http://127.0.0.1:{api_port}"
    researcher,reviewer = secrets.token_urlsafe(24),secrets.token_urlsafe(24)
    env = dict(os.environ,MEDCONTROL_BROWSER_WRITE=researcher,MEDCONTROL_BROWSER_REVIEW=reviewer,
               MEDCONTROL_BROWSER_PORT=str(api_port))
    api_code = (
        "import os,uvicorn;from medcontrol.api import create_app,TeamGrant;"
        "app=create_app({os.environ['MEDCONTROL_BROWSER_WRITE']:TeamGrant(team_id='smoke',role='researcher'),"
        "os.environ['MEDCONTROL_BROWSER_REVIEW']:TeamGrant(team_id='smoke',role='reviewer')},lambda event:None);"
        "uvicorn.run(app,host='127.0.0.1',port=int(os.environ['MEDCONTROL_BROWSER_PORT']),access_log=False,log_level='warning')"
    )
    flags = getattr(subprocess,"CREATE_NO_WINDOW",0)
    processes = []
    with (artifacts/"streamlit.log").open("wb") as streamlit_log, (artifacts/"api.log").open("wb") as api_log:
        try:
            processes.append(subprocess.Popen(
                [str(python),"-m","streamlit","run","app/dashboard.py","--server.address","127.0.0.1",
                 "--server.port",str(web_port),"--server.headless","true","--browser.gatherUsageStats","false"],
                cwd=ROOT,stdout=streamlit_log,stderr=subprocess.STDOUT,creationflags=flags))
            processes.append(subprocess.Popen([str(python),"-c",api_code],cwd=ROOT,env=env,
                                               stdout=api_log,stderr=subprocess.STDOUT,creationflags=flags))
            with requests.Session() as session:
                session.trust_env = False
                _wait(session,web+"/_stcore/health",processes[0])
                write = {"Authorization":"Bearer "+researcher}
                read = {"Authorization":"Bearer "+reviewer}
                _wait(session,api+"/openapi.json",processes[1],write)
                with (ROOT/"examples/predictions.csv").open(newline="",encoding="utf-8") as file:
                    rows = [dict(r,prediction=int(r["prediction"]),reference_label=int(r["reference_label"]),
                                 probability=float(r["probability"])) for r in csv.DictReader(file)]
                response = session.post(api+"/datasets",headers=write,json={"source":"synthetic-browser","rows":rows},timeout=5)
                response.raise_for_status()
                response = session.post(api+"/reviews",headers=write,json=dict(dataset_id=response.json()["id"],
                                        label="target",agent="a",monitor="b",budget=2),timeout=5)
                response.raise_for_status()
                review_id = response.json()["id"]
                errors = []
                with sync_playwright() as p:
                    browser = p.chromium.launch(executable_path=str(browser_path),headless=True)
                    page = browser.new_page(viewport={"width":1440,"height":960})
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(web,wait_until="domcontentloaded")
                    page.get_by_text("Participating sites",exact=True).wait_for(timeout=30000)
                    page.wait_for_timeout(750)
                    page.screenshot(path=str(artifacts/"research_lab.png"),full_page=True)
                    page.get_by_role("tab",name="Model Reliability").click()
                    page.get_by_text("Paired failures",exact=True).wait_for()
                    page.wait_for_timeout(750)
                    page.screenshot(path=str(artifacts/"model_reliability.png"),full_page=True)
                    page.get_by_role("tab",name="Review Workspace").click()
                    page.get_by_role("button",name="Record feedback",exact=True).click()
                    page.get_by_text("Session history",exact=True).wait_for()
                    page.wait_for_timeout(750)
                    page.screenshot(path=str(artifacts/"review_workspace.png"),full_page=True)
                    _connect_review(page,web,api_port,review_id,reviewer)
                    page.get_by_role("button",name="Record team feedback",exact=True).click()
                    deadline = time.monotonic()+15
                    while time.monotonic()<deadline:
                        feedback = session.get(api+f"/reviews/{review_id}/history",headers=read,timeout=5).json()
                        if feedback["revision"]==1:
                            break
                        time.sleep(.2)
                    else:
                        raise RuntimeError("team feedback was not recorded")
                    second = browser.new_page(viewport={"width":1440,"height":960})
                    second.on("pageerror",lambda e:errors.append(str(e)))
                    _connect_review(second,web,api_port,review_id,reviewer)
                    assert session.get(api+f"/reviews/{review_id}/history",headers=read,timeout=5).json()["revision"]==1
                    mobile = browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                    mobile.on("pageerror",lambda e:errors.append(str(e)))
                    mobile.goto(web,wait_until="domcontentloaded")
                    mobile.get_by_text("Participating sites",exact=True).wait_for(timeout=30000)
                    mobile.wait_for_timeout(750)
                    mobile.screenshot(path=str(artifacts/"research_mobile.png"),full_page=True)
                    old = browser.new_page(viewport={"width":1440,"height":960})
                    old.on("pageerror",lambda e:errors.append(str(e)))
                    old.goto((ROOT/"dashboard/medcontrol_dashboard.html").as_uri())
                    assert old.title()=="MedControl dashboard"
                    old.screenshot(path=str(artifacts/"legacy_dashboard.png"))
                    browser.close()
                if errors:
                    raise RuntimeError(f"browser reported {len(errors)} page errors")
                return dict(three_workspaces=True,team_feedback_across_clients=True,
                            mobile_research_view=True,legacy_dashboard=True,page_errors=0)
        finally:
            for process in reversed(processes):
                _stop(process)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--python",type=Path,required=True)
    parser.add_argument("--browser",type=Path,required=True)
    parser.add_argument("--artifacts",type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.python.resolve(),args.browser.resolve(),args.artifacts.resolve())))
