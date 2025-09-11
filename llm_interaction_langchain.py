# LangChain is a framework for developing applications powered by language models.
# It provides a standard interface for chains, lots of integrations with other tools,
# and end-to-end chains for common applications.

# First, ensure you have the required libraries installed:
# pip install langchain langchain_community

from langchain_community.llms import Ollama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# This script will interact with the locally running Mistral model using LangChain.

# --- 1. Connect to the Local LLM ---
# We are using the Ollama class to connect to our local model.
# Make sure your docker-compose is running and Ollama is serving the Mistral model.
# The model name 'mistral' should match what you have in your docker-compose.yml or what you pulled via Ollama.
try:
    llm = Ollama(model="mistral")
    print("Successfully connected to the Mistral model with Ollama.")
except Exception as e:
    print(f"Failed to connect to the Ollama model. Please ensure Ollama is running.")
    print(f"Error: {e}")
    exit()

# --- 2. Create a Prompt Template ---
# This template will guide the model's response. We are creating a simple
# question-answering prompt. The '{question}' part is where our input will go.
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant. Answer the user's question clearly and concisely."),
    ("user", "{question}")
])


# --- 3. Create a Simple Chain ---
# In LangChain, a "chain" is a sequence of calls to components.
# Here, we are chaining together the prompt, the model, and an output parser.
# The output parser simply converts the model's response into a string.
chain = prompt | llm | StrOutputParser()


# --- 4. Invoke the Chain and Get a Response ---
# Now we can ask a question. The chain will automatically handle
# formatting the prompt, sending it to the LLM, and parsing the output.
question_to_ask = "What are the main components of a Retrieval-Augmented Generation (RAG) system?"

print(f"\nSending the following question to the LLM: '{question_to_ask}'")

try:
    # The 'invoke' method runs the chain with the provided input.
    response = chain.invoke({"question": question_to_ask})

    print("\n--- LLM Response ---")
    print(response)
    print("----------------------\n")

except Exception as e:
    print(f"An error occurred while invoking the chain: {e}")
