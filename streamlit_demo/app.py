"""Streamlit edition of the seven-case lab. Only browser-session simulations."""
import os
import sys
from pathlib import Path
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from investigation import CASES, fixture, investigate, visible
from triage import benchmark

st.set_page_config(page_title="Resolve AI · Investigation lab", page_icon="🟠", layout="wide")
st.markdown("""<style>
.block-container{max-width:1150px;padding-top:3rem}
h1,h2,h3{letter-spacing:-.045em}
div[data-testid="stImage"] img{border-radius:18px}
.eyebrow{font: bold 12px monospace;letter-spacing:1.6px;color:#ba380c;margin-bottom:10px}
.outcome{border-radius:16px;background:#1b1b19;color:#fafaf4;padding:24px;margin:0 0 18px}
.outcome strong{display:block;font-size:29px;line-height:1.12;letter-spacing:-1px;margin:8px 0 12px}
.outcome small{color:#ff926a;font: bold 13px monospace}
</style>""",unsafe_allow_html=True)
st.image(str(ROOT / "docs/media/cover.png"),width="stretch")
st.caption("INTERACTIVE LAB   /   Synthetic deposits · Session-only credits · No external model calls")
if os.getenv("RESOLVE_API_KEY"):
    st.warning("Remove RESOLVE_API_KEY from this Streamlit environment to use the local-only demo.")
    st.stop()

AMOUNTS = [50000,8250,27500,14900,9600,36000,68000]
def money(n):
    return f"${n/100:,.2f}"

def make_cases():
    return {name:fixture(name,10482+i,AMOUNTS[i]) for i,name in enumerate(CASES)}

if "book" not in st.session_state:
    st.session_state.book = make_cases()
book = st.session_state.book
titles = {"P1":"The receipts disagree.","P2":"Already credited.","P3":"The provider is still checking.",
          "P4":"Waiting for a receipt.","P5":"The receipt never reached us in time.",
          "P6":"Ready for a human check."}
def record(case, label):
    case["audit"].append(f"{case['second']}s · {label}")

def advance(name):
    c=book[name]
    if c["second"]<180:
        c["second"]=130 if c["second"]==60 else 180
        record(c,"Checked for new messages")

def post(name,second):
    c=book[name]
    if c["second"]==second and not c["posted"] and investigate(c)["action"]=="Approval":
        c["posted"]=True
        record(c,"Approved simulated credit of "+money(c["cents"]))

def reset(name):
    book[name]=make_cases()[name]

@st.cache_data
def scores():
    return benchmark()[1]

view=st.radio("Workspace",["Investigate","Ledger","Model test"],horizontal=True,label_visibility="collapsed")
if view=="Investigate":
    st.markdown("### Where’s my money?")
    name=st.selectbox("Pick a payment",list(CASES), index=list(CASES).index("Late conflict"))
    c=book[name]
    r=investigate(c)
    events=visible(c)["events"]
    left,right=st.columns([1.15,1],gap="large")
    with left:
        st.markdown(f"""<div class="outcome"><small>CASE #{c['id']}  /  {c['second']} SECONDS</small>
        <strong>{titles[r['rule']]}</strong>{r['reason']}</div>""",unsafe_allow_html=True)
        if r["score"] is not None:
            st.metric("Estimated confirmation by 180s",f"{r['score']}%")
            st.caption("Illustrative provider checks. This estimate cannot release funds.")
        if name=="Late conflict":
            st.info("Try approving at 60s, then advance to 180s. Reset this case and wait until 180s before deciding. Compare the wallet balances.")
        if c["second"]<180:
            st.button("Advance to 130s" if c["second"]==60 else "Advance to 180s",
                      on_click=advance,args=(name,),width="stretch")
        if r["action"]=="Approval" and not c["posted"]:
            st.button("Approve simulated credit · "+money(c["cents"]),type="primary",
                      on_click=post,args=(name,c["second"]),width="stretch")
        st.button("Reset this case",on_click=reset,args=(name,))
    with right:
        a,b=st.columns(2)
        a.metric("Deposit",money(c["cents"]))
        b.metric("Wallet",money(c["cents"] if c["posted"] else 0))
        st.write("**Provider**",c["provider"].capitalize())
        st.write("**Evidence at this time**")
        for ev in events:
            st.text(f"{ev['second']:>3}s   {ev['state'].upper():<9}   {money(ev['cents'])}")
        if not events:
            st.caption("No messages in this time window.")
        if c["posted"] and r["rule"]=="P1":
            st.warning("A later conflict requires review. The existing credit remains recorded.")
        with st.expander("How did the agent decide?"):
            for n,x in enumerate(r["trace"],1):
                st.write(f"{n}. {x}")
            st.write(r["reason"])
        with st.expander("Session history"):
            st.text("\n".join(c["audit"]) or "No actions yet.")
elif view=="Ledger":
    st.subheader("Session ledger")
    posted=[x for x in book.values() if x["posted"]]
    a,b=st.columns(2)
    a.metric("Simulated credits",len(posted))
    b.metric("Amount credited",money(sum(x["cents"] for x in posted)))
    if not posted:
        st.info("Approve an eligible fictional deposit in Investigate to see its entries.")
    for c in posted:
        st.write(f"**#{c['id']} · {c['name']}**")
        st.text(f"Clearing   −{money(c['cents'])}    Wallet   +{money(c['cents'])}")
    st.caption("Illustrative entries derived from session state. Refreshing the browser starts a new session. Use the PostgreSQL lab for concurrency and persistence tests.")
else:
    st.subheader("Can a forecast beat a simple guess?")
    st.write("8,000 synthetic training cases · 2,000 held-out cases. Lower Brier scores mean smaller probability errors.")
    for label,v in scores().items():
        st.write(f"**{label}** · {v:.5f}")
        st.progress(float(v))
    st.write("Shuffling disconnects the provider checks from the outcomes. The model loses its advantage in this simulation.")
    st.caption("These results describe the two-feature forecast from this repository.")
st.divider()
st.caption("Manikanta Mommileti · NIT Warangal · Resolve AI")
