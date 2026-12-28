"""Launch a loopback-only research API with user-provisioned team credentials."""
import argparse
import os

import uvicorn

from medcontrol.api import TeamGrant, create_app


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--retention",type=float,default=3600)
    args = parser.parse_args()
    variables = {"researcher":"MEDCONTROL_RESEARCHER_TOKEN",
                 "reviewer":"MEDCONTROL_REVIEWER_TOKEN","reader":"MEDCONTROL_READER_TOKEN"}
    credentials = {role:os.environ.get(name,"") for role,name in variables.items()}
    if any(not token.strip() for token in credentials.values()) or len(set(credentials.values()))!=3:
        raise SystemExit("Set three distinct nonempty MEDCONTROL_*_TOKEN environment variables.")
    grants = {token:TeamGrant(team_id="local",role=role) for role,token in credentials.items()}
    app = create_app(grants,audit=print,retention=args.retention)
    uvicorn.run(app,host="127.0.0.1",port=args.port,access_log=False)
