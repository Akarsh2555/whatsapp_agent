from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
import os

def classify_intent(message: str) -> str:
    """
    Zero-shot classifies the incoming WhatsApp message to determine the processing tier per the MVP PRD.
    Returns: 'RAG', 'HUMAN_FALLBACK', or 'GREETING'
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "RAG" # Default if not configured
        
    llm = ChatOpenAI(model="gpt-4o-mini", api_key=api_key, temperature=0)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a specialized intent router for an AI WhatsApp agent. Classify the user's message into EXACTLY one of three categories:\n"
                   "1. 'GREETING' - Simple hellos, hi, good morning, thanks.\n"
                   "2. 'HUMAN_FALLBACK' - The user is angry, frustrated, explicitly asking for a human/owner, or raising complex complaints/refunds.\n"
                   "3. 'RAG' - The user is asking about pricing, timings, location, services, memberships, or trial classes.\n"
                   "Return ONLY the category string."),
        ("human", "{message}")
    ])
    
    try:
        chain = prompt | llm
        response = chain.invoke({"message": message})
        intent = response.content.strip().upper()
        if intent not in ["GREETING", "HUMAN_FALLBACK", "RAG"]:
            return "RAG"
        return intent
    except Exception as e:
        print(f"Failed to classify intent: {e}")
        return "RAG"
