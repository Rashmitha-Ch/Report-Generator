import streamlit as st
import os
import io
from pypdf import PdfReader
from docx import Document
from google import genai
from google.genai.errors import APIError

# --- 1. CONFIGURATION ---
try:
    # Use the environment variable, or prompt the user if not set
    API_KEY = st.secrets.get("GEMINI_API_KEY")
    if API_KEY:
        st.session_state.client = genai.Client(api_key=API_KEY)
    else:
        st.session_state.client = None
except Exception as e:
    st.error(f"Error initializing Gemini client: {e}")
    st.session_state.client = None

# --- 2. DOCUMENT PROCESSING FUNCTIONS ---

def extract_text_from_file(uploaded_file):
    """Extracts text from PDF, DOCX, or TXT files."""
    file_extension = os.path.splitext(uploaded_file.name)[1].lower()
    text = ""
    
    if file_extension == '.pdf':
        try:
            reader = PdfReader(uploaded_file)
            for page in reader.pages:
                text += page.extract_text() or ""
        except Exception as e:
            st.warning(f"Could not read PDF {uploaded_file.name}: {e}")
    
    elif file_extension == '.docx':
        try:
            document = Document(uploaded_file)
            for para in document.paragraphs:
                text += para.text + '\n'
        except Exception as e:
            st.warning(f"Could not read DOCX {uploaded_file.name}: {e}")

    elif file_extension == '.txt':
        text = uploaded_file.getvalue().decode("utf-8")
        
    return text.strip()

def create_docx_report(markdown_content):
    """Converts the AI's markdown report into a downloadable DOCX file."""
    document = Document()
    document.add_heading('AI-Generated Consolidated Report', 0)
    
    # Simple markdown parsing logic for POC
    for line in markdown_content.split('\n'):
        line = line.strip()
        if not line:
            continue
        elif line.startswith('## '):
            document.add_heading(line.lstrip('## '), level=1)
        elif line.startswith('* ') or line.startswith('- '):
            document.add_paragraph(line.lstrip('* -'), style='List Bullet')
        else:
            document.add_paragraph(line)
            
    # Save document to a buffer
    doc_io = io.BytesIO()
    document.save(doc_io)
    doc_io.seek(0)
    return doc_io

# --- 3. LLM INTERACTION FUNCTION ---

def generate_consolidated_report(full_text, client):
    """Uses the LLM to generate a summary using a Map-Reduce style prompt."""
    
    # A single prompt that tells the model to synthesize the information.
    # The model can handle very large inputs, minimizing the need for complex chunking for a POC.
    prompt = f"""
    You are a helpful assistant who explains complex topics simply. Your task is to analyze the following collected text from multiple documents.
    
    Generate a **simple, easy-to-read summary report** in Markdown format. Use only clear, common, everyday words and short sentences. Avoid complex jargon.
    
    The report MUST have the following sections, using Markdown Level 1 Headings (`#`):
    1.  # Executive Summary (A brief, high-level overview).
    2.  # Key Findings (Bulleted list of the most important facts/metrics).
    3.  # Detailed Analysis (A paragraph for each major theme identified).
    4.  # Conclusion and Next Steps.

    --- DOCUMENTS TEXT ---
    {full_text}
    """
    
    # Use a powerful model for summarization
    model_name = "gemini-2.5-pro" 
    
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt
        )
        return response.text
    except APIError as e:
        return f"ERROR: The AI model failed. Please check your API key, model permissions, or if the input is too large. Details: {e}"
    except Exception as e:
        return f"An unexpected error occurred during AI generation: {e}"

# --- 4. STREAMLIT UI ---

def main():
    st.set_page_config(page_title="AI Report Generator POC", layout="wide")
    st.title("📄 AI Document Report Generator (POC)")
    st.markdown("---")
    
    if not st.session_state.client:
        st.error("⚠️ **GEMINI_API_KEY not found.** Please set the environment variable and refresh.")
        return

    # File Uploader
    uploaded_files = st.file_uploader(
        "**Upload Multiple Documents**",
        type=["pdf", "docx", "txt"],
        accept_multiple_files=True,
        help="Upload PDF, DOCX, or TXT files. All text will be consolidated for the report."
    )

    if uploaded_files:
        if st.button("🚀 Generate Consolidated Report"):
            with st.spinner("1. Reading Documents and Extracting Text..."):
                all_text = ""
                file_names = []
                for file in uploaded_files:
                    st.info(f"Processing: **{file.name}**")
                    file_names.append(file.name)
                    text = extract_text_from_file(file)
                    if text:
                        all_text += f"\n\n--- Start of {file.name} ---\n{text}\n--- End of {file.name} ---\n"
                
                if not all_text.strip():
                    st.error("No readable text could be extracted from the uploaded files.")
                    return

            with st.spinner("2. Sending to AI for Consolidation and Report Generation..."):
                final_markdown_report = generate_consolidated_report(all_text, st.session_state.client)

            if final_markdown_report.startswith("ERROR:"):
                st.error(final_markdown_report)
            else:
                st.success("✅ Report successfully generated!")
                
                # Display Report in UI
                st.subheader("Generated Report Preview")
                st.markdown(final_markdown_report)
                st.markdown("---")

                # Generate DOCX and Download Button
                docx_file = create_docx_report(final_markdown_report)
                
                st.download_button(
                    label="⬇️ Download Report (.docx)",
                    data=docx_file,
                    file_name="AI_Consolidated_Report.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    help="Click to download the generated report as a Word document."
                )

if __name__ == "__main__":
    main()