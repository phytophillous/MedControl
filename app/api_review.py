"""Connect the review workspace to an explicitly configured loopback API."""
import json
import re
from time import monotonic

import httpx
import streamlit as st

from medcontrol.review import Feedback
from app.review_display import show_case


def render_api_review():
    st.caption("Connect to a local team review session. A researcher creates the queue through the MedControl API.")
    port = st.number_input("Local API port",1,65535,8000)
    review_id = st.text_input("Review session ID",max_chars=32,key=f"api_id_{port}")
    token = st.text_input("Team bearer credential",type="password",max_chars=1024,
                          key=f"api_token_{port}")
    if not review_id or not token:
        return
    if re.fullmatch(r"[0-9a-f]{32}",review_id) is None:
        st.warning("Use the opaque review session ID returned by the API.")
        return
    root = "/reviews/"+review_id
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}",timeout=5,
                          trust_env=False,follow_redirects=False,
                          headers={"Authorization":"Bearer "+token}) as client:
            response = client.get(root+"/next")
            response.raise_for_status()
            state = response.json()
            revision,item = state["revision"],state["item"]
            if item is not None:
                # The timer and UI state follow the authorized queue revision,
                # not the original case identifier or credential.
                timer_key = (port,review_id,revision)
                if st.session_state.get("api_review_timer_key") != timer_key:
                    st.session_state.api_review_timer_key = timer_key
                    st.session_state.api_review_start = monotonic()
                show_case(item)
                widget = str(port)+review_id+str(revision)
                action = st.radio("Research decision",["accept","correct","reject"],
                                  horizontal=True,key="api_action"+widget)
                correction = (st.number_input("Replacement class",0,state["n_classes"]-1,
                                              key="api_correction"+widget)
                              if action=="correct" else None)
                reason = st.text_input("Reason code (no identifiers)",max_chars=100,key="api_reason"+widget)
                if st.button("Record team feedback",key="api_feedback"+widget):
                    try:
                        feedback = Feedback(key=item["key"],action=action,correction=correction,
                                            reason=reason or None,duration_s=monotonic()-st.session_state.api_review_start)
                    except ValueError:
                        st.error("Check the correction and reason.")
                    else:
                        posted = client.post(root+"/feedback",json={"revision":revision,
                                                                   "decision":feedback.model_dump(mode="json")})
                        if posted.status_code==409:
                            st.session_state.api_review_notice = "The item changed in another client. The queue has been refreshed."
                            st.rerun()
                        elif posted.is_success:
                            st.rerun()
                        else:
                            st.error("Feedback was not accepted. Check the decision and your review access.")
            else:
                st.success("Queue complete")
            if notice := st.session_state.pop("api_review_notice",None):
                st.warning(notice)
            response = client.get(root+"/history")
            response.raise_for_status()
            history = response.json()
            st.subheader("Team review history")
            st.dataframe(history["feedback"],hide_index=True)
            st.download_button("Export team feedback",json.dumps(history,indent=2,allow_nan=False),
                               "team_feedback.json",mime="application/json")
    except (httpx.HTTPError,ValueError,TypeError,KeyError):
        st.error("Cannot access this review session. Verify the local API, credential and session ID.")
