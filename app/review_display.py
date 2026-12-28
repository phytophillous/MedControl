"""Shared display for local and team review items."""
import streamlit as st


def show_case(item):
    st.text("Case "+str(item["key"]))
    columns = st.columns(3)
    columns[0].metric("Draft class",item["prediction"])
    columns[1].metric("Monitor class",item["monitor"])
    columns[2].metric("Uncertainty score",f'{item["uncertainty"]:.2f}')
    if item["prediction"] != item["monitor"]:
        st.warning("Model disagreement")
    else:
        st.caption("Model predictions agree.")
    if "priority" in item:
        with st.expander("Priority and review inputs"):
            st.metric("Priority score",f'{item["priority"]:.3f}')
            st.dataframe([item.get("components",{})],hide_index=True)
