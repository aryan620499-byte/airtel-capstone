import streamlit as st
import json
import pandas as pd
from guards import guard
from rag import get_chunks, rank_chunks, SYSTEM_PROMPT, FALLBACK, REFUSAL
from mock_llm import mock_answer

st.title("Airtel Care Assistant")

if 'history' not in st.session_state:
    st.session_state.history = []

@st.cache_resource
def load_config_and_chunks():
    with open('outputs/rag_choice.json', 'r') as f:
        config = json.load(f)
    chunks = get_chunks(config['strategy'])
    return config, chunks

config, chunks = load_config_and_chunks()

question = st.text_input("Ask the care desk", key="question")
if st.button("Ask", key="ask"):
    if question:
        dec = guard(question)
        if dec != 'allow':
            st.warning(f"Blocked: {dec}")
            st.session_state.history.append({'q': question, 'a': f"Blocked: {dec}"})
        else:
            top, max_sim = rank_chunks(question, chunks, config['k'])
            if max_sim < config['threshold']:
                ans = FALLBACK
            else:
                facts = "\n".join([c['text'] for c in top])
                prompt = f"{SYSTEM_PROMPT}\nFACTS:\n{facts}\nQUESTION: {question}"
                ans = mock_answer(prompt)
                
            if ans in (FALLBACK, REFUSAL):
                st.error(ans)
            else:
                st.success(ans)
            st.session_state.history.append({'q': question, 'a': ans})

st.sidebar.markdown("### History")
st.sidebar.divider()
for h in st.session_state.history:
    st.sidebar.markdown(f"**Q:** {h['q']}\n\n**A:** {h['a']}")