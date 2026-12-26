import logging
import os
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from caseflow.ingestion import discover_documents
from caseflow.llm import OpenAIProcessor
from caseflow.workflow import process_batch

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
st.set_page_config(page_title=" AI Customer Complaint & Case Processing System", page_icon="📄", layout="wide")
st.title(" AI Customer Complaint & Case Processing System")

with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("OpenAI API key", value=os.getenv("OPENAI_API_KEY", ""), type="password")
    model = st.text_input("Model", value=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    st.caption("Use a model that supports OpenAI structured outputs.")
    st.divider()

st.subheader("1. Add your documents")
st.write("Place TXT, text-based PDF, or DOCX files in the project's `data` folder. Refresh this page to update the list.")
try:
    documents = discover_documents(DATA_DIR)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

if documents:
    st.write(f"**{len(documents)} document(s) ready**")
    st.dataframe([{"Document": path.name, "Format": path.suffix.upper()[1:]} for path in documents],
                 hide_index=True, use_container_width=True)
else:
    st.info("No supported documents found in the data folder.")

st.subheader("2. Process batch")
st.caption("Each document is extracted first, then an email (for confirmed complaints) and a management summary are generated.")
if st.button("Process documents", type="primary", disabled=not documents):
    if not api_key.strip() or not model.strip():
        st.error("Enter an OpenAI API key and a model name.")
    else:
        st.session_state.pop("results", None)
        st.session_state.pop("report", None)
        with st.spinner("Processing documents. This can take several minutes..."):
            try:
                results = process_batch(DATA_DIR, OUTPUT_DIR, OpenAIProcessor(api_key.strip(), model.strip()))
            except (OSError, ValueError) as exc:
                st.error(f"Batch could not be completed: {exc}")
            else:
                st.session_state["results"] = results
                st.session_state["report"] = (OUTPUT_DIR / "final_report.csv").read_bytes()

results = st.session_state.get("results")
if results is not None:
    st.subheader("3. Results")
    successful = sum(row["processing_status"] == "success" for row in results)
    col1, col2, col3 = st.columns(3)
    col1.metric("Processed", len(results))
    col2.metric("Succeeded", successful)
    col3.metric("Failed", len(results) - successful)
    display_results = [
        {key: "" if value is None else str(value) for key, value in row.items()}
        for row in results
    ]
    st.dataframe(display_results, hide_index=True, use_container_width=True)
    st.download_button("Download report CSV", st.session_state["report"],
                       file_name="final_report.csv", mime="text/csv")
    st.caption("Individual JSON and email files are saved in the output folder. Emails are drafts and are never sent automatically.")
