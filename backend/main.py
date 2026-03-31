from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, Dict, Any
from backend.services.scraper import scrape_url
from backend.services.rag import process_and_ingest_text, query_rag
from backend.services.intent import classify_intent
from backend.services.whatsapp import parse_gupshup_payload, send_whatsapp_message
import logging

app = FastAPI(title="Riya WhatsApp MVP API", version="1.0")

class IngestUrlRequest(BaseModel):
    business_id: str
    url: str
    instruction: Optional[str] = None

class ChatRequest(BaseModel):
    business_id: str
    query: str
    session_id: str

@app.get("/")
def read_root():
    return {"message": "Riya WhatsApp MVP API is running"}

@app.post("/ingest/url")
def ingest_url(request: IngestUrlRequest):
    try:
        text_content = scrape_url(request.url)
        if not text_content:
            raise HTTPException(status_code=400, detail="Could not extract text from URL")
        
        full_context = f"Business Instruction: {request.instruction}\n\n" + text_content if request.instruction else text_content
        chunk_count = process_and_ingest_text(full_context, request.business_id)
        
        return {"status": "success", "message": f"Ingested {chunk_count} chunks into Pinecone for {request.business_id}"}
    except Exception as e:
        logging.error(f"Error during ingestion: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat/simulate")
def chat_simulate(request: ChatRequest):
    try:
        intent = classify_intent(request.query)
        if intent == "HUMAN_FALLBACK":
            response = "I'm passing this over to a human agent, they will get back to you shortly!"
        elif intent == "GREETING":
            response = "Hello! How can I help you regarding our business?"
        else:
            response = query_rag(request.query, request.business_id)
        return {"response": response, "intent": intent}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/webhook/gupshup/{business_id}")
async def gupshup_webhook(business_id: str, request: Request, background_tasks: BackgroundTasks):
    """
    Webhook target for Gupshup settings. Must return 200 OK immediately for webhook platforms.
    """
    payload = await request.json()
    parsed = parse_gupshup_payload(payload)
    
    if parsed["is_valid"]:
        # Process message out-of-band to prevent Webhook timeout
        background_tasks.add_task(process_whatsapp_message, business_id, parsed["phone"], parsed["text"])
        
    return {"status": "received"}

def process_whatsapp_message(business_id: str, phone: str, text: str):
    """
    The orchestrator for the 3-Tier processing Model defined in the PRD.
    """
    try:
        # 1. Intent Detection
        intent = classify_intent(text)
        
        if intent == "GREETING":
            reply = "Hi there! Welcome to our business. How can I help you today?"
        elif intent == "HUMAN_FALLBACK":
            reply = "I'm not completely sure about that. Let me grab a human manager to assist you. They will reply here shortly."
            # Trigger SMS/Email to business owner here (Supabase logic)
        else:
            # RAG Query
            reply = query_rag(text, business_id)
            
        # 3. Dispatch to WhatsApp
        send_whatsapp_message(phone, reply)
    except Exception as e:
        logging.error(f"Error processing async message: {e}")

@app.get("/api/dashboard/stats")
def get_dashboard_stats(business_id: str):
    """
    Mock metrics endpoint for the Next.js frontend UI.
    """
    return {
        "total_messages": 1204,
        "leads_captured": 48,
        "human_fallback_rate": "8%",
        "hours_saved": 32
    }
