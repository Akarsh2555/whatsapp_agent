import os
from pinecone import Pinecone, ServerlessSpec
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from langchain_pinecone import PineconeVectorStore

# Load environment variables in main.py ideally, but handling safely here
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "riya-whatsapp-agent")

def get_pinecone_index():
    if not PINECONE_API_KEY:
        raise ValueError("PINECONE_API_KEY is not set")
    
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
    # Check if index exists, else create
    existing_indexes = [index_info["name"] for index_info in pc.list_indexes()]
    if PINECONE_INDEX_NAME not in existing_indexes:
        pc.create_index(
            name=PINECONE_INDEX_NAME,
            dimension=1536, # text-embedding-3-small
            metric="cosine",
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1"
            )
        )
    return pc.Index(PINECONE_INDEX_NAME)

def process_and_ingest_text(text: str, business_id: str) -> int:
    """
    Process text, split into chunks, embed, and ingest into Pinecone namespace matching business_id.
    """
    if not text.strip():
        return 0

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100,
        length_function=len,
        is_separator_regex=False,
    )
    docs = text_splitter.create_documents([text])
    
    # Generate embeddings and store in Pinecone
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small", api_key=OPENAI_API_KEY)
    
    # Pinecone Vector Store initialization
    vector_store = PineconeVectorStore(
        index_name=PINECONE_INDEX_NAME, 
        embedding=embeddings, 
        namespace=business_id,
        pinecone_api_key=PINECONE_API_KEY
    )
    
    # Add documents to pinecone
    vector_store.add_documents(docs)
    
    return len(docs)

def query_rag(query: str, business_id: str) -> str:
    """
    Query the knowledge base for a specific business.
    """
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small", api_key=OPENAI_API_KEY)
    
    vector_store = PineconeVectorStore(
        index_name=PINECONE_INDEX_NAME, 
        embedding=embeddings, 
        namespace=business_id,
        pinecone_api_key=PINECONE_API_KEY
    )
    
    retriever = vector_store.as_retriever(search_kwargs={"k": 5}) # Top 5 relevant chunks
    
    llm = ChatOpenAI(model="gpt-4o-mini", api_key=OPENAI_API_KEY)
    
    system_prompt = (
        "You are a helpful WhatsApp sales agent for a business. "
        "Use the following pieces of retrieved context to answer the user's question. "
        "If you don't know the answer, say that you do not know and will ask the business owner. "
        "Do NOT invent or hallucinate information such as prices, timings, or features. "
        "\n\nContext: {context}"
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])
    
    question_answer_chain = create_stuff_documents_chain(llm, prompt)
    rag_chain = create_retrieval_chain(retriever, question_answer_chain)
    
    results = rag_chain.invoke({"input": query})
    return results["answer"]
