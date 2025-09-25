import os
import pandas as pd
from langchain_community.llms import Ollama
from langchain.docstore.document import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain
from langchain_core.prompts import ChatPromptTemplate

# --- 1. SETUP THE LLM ---
# Get the Ollama host from environment variables, defaulting to localhost
ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')

# Initialize the Ollama LLM with the 'mistral' model.
try:
    llm = Ollama(model="mistral", base_url=ollama_host)
    print("Successfully connected to the Mistral model with Ollama.")
except Exception as e:
    print("Failed to connect to the Ollama model. Please ensure Ollama is running.")
    print(f"Error: {e}")
    exit()

# --- 2. LOAD DATA FROM THE CSV FILE ---
try:
    # Get the absolute path of the directory where the script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    # Join this directory path with the filename to create a full path
    CSV_FILE = os.path.join(script_dir, 'sampledata.csv')
except NameError:
    # Fallback for interactive environments where __file__ might not be defined
    CSV_FILE = 'sampledata.csv'

if not os.path.exists(CSV_FILE):
    print(f"Error: CSV file 'sampledata.csv' not found.")
    print(f"Looked for it at: {CSV_FILE}")
    print("Please make sure the 'sampledata.csv' file is in the same directory as the script.")
    exit()

try:
    # Use pandas to read the CSV data
    df = pd.read_csv(CSV_FILE)
    print(f"Successfully loaded {len(df)} records from the CSV file.")
except Exception as e:
    print(f"Failed to load data from the CSV file. Error: {e}")
    exit()

# Convert CSV rows into LangChain 'Document' objects
# This format is required for the rest of the RAG process.
documents = []
for index, row in df.iterrows():
    # Create a descriptive text from the row's data for the 'page_content'
    # This text is what the LLM will primarily use to answer questions.
    content = (
        f"On {row['DateFull']} in {row['StationCity']}, {row['StationState']} (Station Code: {row['StationCode']}), "
        f"the average temperature was {row['AvgTemp']}°F, with a maximum of {row['MaxTemp']}°F and a minimum of {row['MinTemp']}°F. "
        f"The wind speed was {row['WindSpeed']} mph from a direction of {row['WindDirection']} degrees. "
        f"The total precipitation was {row['DataPrecipitation']} inches."
    )
    
    # We use the other columns as metadata for potential filtering or context.
    doc = Document(
        page_content=content,
        metadata={
            'source': os.path.basename(CSV_FILE),
            'row_index': index,
            'date': row['DateFull'],
            'city': row['StationCity'],
            'state': row['StationState'],
            'year': row['DateYear']
        }
    )
    documents.append(doc)

# --- 3. SPLIT DOCUMENTS INTO CHUNKS ---
# This step is good practice, especially for larger text content.
# For this dataset, each document is small, but we'll keep the step for scalability.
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
Provide a concise answer and include the date and location from the context.
If you don't know the answer, just say that you don't know based on the provided information.

<context>
{context}
</context>

Question: {input}
""")

# --- 6. CREATE THE RAG CHAIN ---
document_chain = create_stuff_documents_chain(llm, prompt)
retriever = vector.as_retriever(search_kwargs={"k":8})
retrieval_chain = create_retrieval_chain(retriever, document_chain)
print("RAG chain created successfully.")

# --- 7. INVOKE THE CHAIN AND GET A RESPONSE ---
# Example question relevant to the new dataset.
#question = "What was the wind speed in Mobile, Alabama on January 3, 2016?"
#question = "What were the weather conditions in Anchorage, Alaska on January 3, 2016?"
#question = "What was the max temperature in Phoenix, AZ?"
#question="What are some risks near Somalia?"
question = "Tell me about the weather in Anchorage"


print(f"\nSending the following question to the RAG chain: '{question}'")

# === START DEBUGGING CODE ===
# print what the retriever finds on its own
retrieved_docs = retriever.invoke(question)
print("\n--- Documents Found by Retriever ---")
for i, doc in enumerate(retrieved_docs):
    print(f"DOC {i+1}: {doc.page_content}")
    print(f"METADATA: {doc.metadata}\n")
print("----------------------------------\n")
# === END DEBUGGING CODE ===

try:
    response = retrieval_chain.invoke({"input": question})
    print("\n--- RAG Response ---")
    print(response["answer"])
    print("--------------------\n")

except Exception as e:
    print(f"An error occurred while invoking the RAG chain: {e}")



