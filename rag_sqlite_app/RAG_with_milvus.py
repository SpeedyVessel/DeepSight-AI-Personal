import os
import pandas as pd
import pika
from langchain_community.llms import Ollama
from langchain.docstore.document import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Milvus
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import Optional


def publish_HW():
    connection = pika.BlockingConnection(pika.ConnectionParameters(os.getenv('RMQ_HOST')))
    channel = connection.channel()

    channel.queue_declare(queue='hw_q')
    message_body ="Hello world"

    channel.basic_publish(exchange='', routing_key='hw_q', body=message_body, properties=pika.BasicProperties(content_type='application/json'))

    print("XXXX")
    connection.close()

publish_HW()
# --- 1. SETUP THE LLM ---
ollama_host = os.getenv('OLLAMA_HOST', 'http://localhost:11434')
try:
    llm = Ollama(model="mistral", base_url=ollama_host)
    print("Successfully connected to the Mistral model with Ollama.")
except Exception as e:
    print("Failed to connect to the Ollama model. Please ensure Ollama is running.")
    print(f"Error: {e}")
    exit()

# --- 2. LOAD DATA FROM THE CSV FILE ---
try:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    CSV_FILE = os.path.join(script_dir, 'sampledata.csv')
except NameError:
    CSV_FILE = 'sampledata.csv'

if not os.path.exists(CSV_FILE):
    print(f"Error: CSV file 'sampledata.csv' not found.")
    print(f"Looked for it at: {CSV_FILE}")
    print("Please make sure the 'sampledata.csv' file is in the same directory as the script.")
    exit()

try:
    df = pd.read_csv(CSV_FILE)
    print(f"Successfully loaded {len(df)} records from the CSV file.")
except Exception as e:
    print(f"Failed to load data from the CSV file. Error: {e}")
    exit()

documents = []
for index, row in df.iterrows():
    content = (
        f"On {row['DateFull']} in {row['StationCity']}, {row['StationState']} (Station Code: {row['StationCode']}), "
        f"the average temperature was {row['AvgTemp']}°F, with a maximum of {row['MaxTemp']}°F and a minimum of {row['MinTemp']}°F. "
        f"The wind speed was {row['WindSpeed']} mph from a direction of {row['WindDirection']} degrees. "
        f"The total precipitation was {row['DataPrecipitation']} inches."
    )
    doc = Document(
        page_content=content,
        metadata={
            'source': os.path.basename(CSV_FILE),
            'row_index': index,
            'date': row['DateFull'],
            # Normalize city and state to lowercase for consistent filtering
            'city': row['StationCity'].lower(),
            'state': row['StationState'].lower(),
            'year': row['DateYear']
        }
    )
    documents.append(doc)

# --- 3. SPLIT DOCUMENTS INTO CHUNKS ---
text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
docs = text_splitter.split_documents(documents)
print(f"Processed the data into {len(docs)} chunks for the vector store.")

# --- 4. CREATE EMBEDDINGS AND VECTOR STORE (USING Milvus) ---
print("Creating embeddings and building the vector store...")
embeddings = OllamaEmbeddings(model="mistral", base_url=ollama_host)
try:
    milvus_connection_args = {
        "host": "standalone",
        "port": "19530"
    }
    vector = Milvus.from_documents(
        docs,
        embeddings,
        collection_name="weather_data",
        connection_args=milvus_connection_args
    )
    print("Vector store created successfully using Milvus.")
except Exception as e:
    print(f"An error occurred while creating the Milvus vector store: {e}")
    exit()

# --- 5. DEFINE ENTITY EXTRACTION PROMPT & CHAIN (WITH PydanticOutputParser) ---
class Location(BaseModel):
    city: Optional[str] = Field(description="The name of a city mentioned in the question.")
    state: Optional[str] = Field(description="The two-letter abbreviation for a state mentioned in the question.")

# Use PydanticOutputParser for more robust parsing
parser = PydanticOutputParser(pydantic_object=Location)

extraction_prompt = ChatPromptTemplate.from_messages([
    ("system",
     """You are a helpful assistant that extracts a city and state from a user's question.
     Please only return a JSON object, and do not include any other text.
     If a value is not mentioned, return null.

     Here are some examples:
     Question: "What was the weather in Phoenix, AZ?"
     Response: {{"city": "Phoenix", "state": "AZ"}}
     
     Question: "How much did it rain in Atlanta, Georgia?"
     Response: {{"city": "Atlanta", "state": "Georgia"}}

     Question: "Tell me about Anchorage"
     Response: {{"city": "Anchorage", "state": null}}
     
     {format_instructions}
     """),
    ("user", "{input}")
])
extraction_chain = extraction_prompt | llm | parser

# --- 6. DEFINE THE RAG PROMPT TEMPLATE (AS A STRING) ---
rag_prompt_template_string = """
Answer the following question based only on the provided context.
Provide a concise answer and include the date and location from the context.
If you don't know the answer, just say that you don't know based on the provided information.

<context>
{context}
</context>

Question: {input}
"""

# --- 7. INVOKE THE CHAIN WITH MANUAL, EXPLICIT STEPS ---
#question = "What was the wind speed in Harrison, Arkansas?"
#question = "What was the wind speed in Mobile, Alabama on January 3, 2016?"
#question = "What were the weather conditions in Anchorage, Alaska on January 3, 2016?"
#question = "What was the max temperature in Phoenix, AZ?"
#question = "What was the max temperature in Phoenix, Arizona?"
#question="What are some risks near Somalia?"
#question = "Tell me about the weather in Anchorage"
#question="Tell me about weather in Bakersfield, California"
#question="Tell me about weather in Sandberg, California"
#question="Tell me about weather Augusta, Georgia"
question = "What was the max temperature in Kaunakakai, Hawai?"

print(f"\nSending the following question to the RAG chain: '{question}'")


try:
    # Step 1: Use the LLM to extract the city and state from the question
    location = extraction_chain.invoke({"input": question, "format_instructions": parser.get_format_instructions()})
    print(f"Extracted location from question: {location}")

    # Step 2: Manually build the filter and get the documents from the retriever
    search_kwargs = {"k":8}
    
    # Build the filter expression dynamically
    filter_parts = []
    if location.city:
        filter_parts.append(f"city == '{location.city.lower()}'")
    if location.state:
        filter_parts.append(f"state == '{location.state.lower()}'")
    
    if filter_parts:
        search_kwargs['expr'] = " and ".join(filter_parts)
    
    retriever = vector.as_retriever(search_kwargs=search_kwargs)
    retrieved_docs = retriever.invoke(question)
    
    # Step 3: Manually format the prompt using Python's string formatting
    formatted_prompt = rag_prompt_template_string.format(
        input=question,
        context='\n\n'.join([doc.page_content for doc in retrieved_docs])
    )
    
    # Step 4: Invoke the LLM directly with the formatted prompt string
    response = llm.invoke(formatted_prompt)
    
    print("\n--- RAG Response ---")
    print(response)
    print("--------------------\n")
    publish_HW()
  

except Exception as e:
    print(f"An error occurred while invoking the RAG chain: {e}")

