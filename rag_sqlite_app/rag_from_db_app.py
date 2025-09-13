import os
import sqlite3
from langchain_community.llms import Ollama
from langchain.docstore.document import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain
from langchain_core.prompts import ChatPromptTemplate

ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
# --- 1. SETUP THE LLM ---
# Initialize the Ollama LLM with the 'mistral' model.
try:
    llm = Ollama(model="mistral", base_url=ollama_host)
    print("Successfully connected to the Mistral model with Ollama.")
except Exception as e:
    print("Failed to connect to the Ollama model. Please ensure Ollama is running.")
    print(f"Error: {e}")
    exit()

# --- 2. LOAD DATA FROM THE RELATIONAL DATABASE ---
DB_FILE = os.getenv('DB_PATH', '/app/data/maritime_data.db')
if not os.path.exists(DB_FILE):
    print(f"Error: Database file '{DB_FILE}' not found.")
    print("Please run the 'setup_database.py' script first to create it.")
    exit()

try:
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT content, source, report_type FROM reports")
    rows = cursor.fetchall()
    conn.close()
    print(f"Successfully loaded {len(rows)} records from the database.")
except Exception as e:
    print(f"Failed to load data from the database. Error: {e}")
    exit()

# Convert database rows into LangChain 'Document' objects
# This format is required for the rest of the RAG process.
documents = []
for row in rows:
    # We combine the content and metadata into a single Document object.
    doc = Document(
        page_content=row[0], # The main text content
        metadata={ # Additional info
            'source': row[1],
            'report_type': row[2]
        }
    )
    documents.append(doc)


# --- 3. SPLIT DOCUMENTS INTO CHUNKS (if needed) ---
# For this small example, splitting isn't strictly necessary, but it's good practice.
text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
docs = text_splitter.split_documents(documents)
print(f"Processed the data into {len(docs)} chunks for the vector store.")

# --- 4. CREATE EMBEDDINGS AND VECTOR STORE ---
print("Creating embeddings and building the vector store...")
embeddings = OllamaEmbeddings(model="mistral", base_url=ollama_host)
try:
    vector = FAISS.from_documents(docs, embeddings)
    print("Vector store created successfully.")
except Exception as e:
    print(f"An error occurred while creating the vector store: {e}")
    exit()

# --- 5. DEFINE THE PROMPT TEMPLATE ---
prompt = ChatPromptTemplate.from_template("""
Answer the following question based only on the provided context.
Think step by step. Be concise.
If you don't know the answer, just say that you don't know.
<context>
{context}
</context>

Question: {input}
""")

# --- 6. CREATE THE RAG CHAIN ---
document_chain = create_stuff_documents_chain(llm, prompt)
retriever = vector.as_retriever()
retrieval_chain = create_retrieval_chain(retriever, document_chain)
print("RAG chain created successfully.")

# --- 7. INVOKE THE CHAIN AND GET A RESPONSE ---
#question = "What should I know about pirate activity?"
question = "What should I know about car activity?"
#question="What is my name?"
#question="What are some risks near Somalia?"
print(f"\nSending the following question to the RAG chain: '{question}'")

try:
    response = retrieval_chain.invoke({"input": question})
    print("\n--- RAG Response ---")
    print(response["answer"])
    print("--------------------\n")

except Exception as e:
    print(f"An error occurred while invoking the RAG chain: {e}")

