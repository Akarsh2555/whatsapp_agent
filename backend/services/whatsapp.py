import os
import requests
import urllib.parse
from typing import Dict, Any

GUPSHUP_API_KEY = os.getenv("GUPSHUP_API_KEY")
GUPSHUP_SRC_NAME = os.getenv("GUPSHUP_SRC_NAME", "riya-whatsapp-agent") # The registered Gupshup app name

def parse_gupshup_payload(payload: Dict[Any, Any]) -> dict:
    """
    Parses incoming Gupshup webhook payload.
    """
    # Sample Gupshup formatting is highly nested.
    try:
        payload_body = payload.get("payload", {})
        if payload.get("type") == "message":
            sender_phone = payload_body.get("sender", {}).get("phone")
            sender_name = payload_body.get("sender", {}).get("name")
            text = payload_body.get("payload", {}).get("text")
            return {
                "phone": sender_phone,
                "name": sender_name,
                "text": text,
                "is_valid": True
            }
        return {"is_valid": False}
    except Exception:
        return {"is_valid": False}

def send_whatsapp_message(destination_phone: str, text: str) -> bool:
    """
    Sends an outbound WhatsApp text message via Gupshup Partner API.
    """
    if not GUPSHUP_API_KEY:
        print(f"[Simulated WhatsApp Send to {destination_phone}]: {text}")
        return True
        
    url = "https://api.gupshup.io/sm/api/v1/msg"
    headers = {
        "Cache-Control": "no-cache",
        "Content-Type": "application/x-www-form-urlencoded",
        "apikey": GUPSHUP_API_KEY,
    }
    
    # Needs channel, source, destination, message
    # AppName usually replaces src.name for Enterprise API.
    payload = urllib.parse.urlencode({
        "channel": "whatsapp",
        "source": os.getenv("GUPSHUP_PHONE_NUMBER", "91XXXXXXXXXX"),
        "destination": destination_phone,
        "message": text,
        "src.name": GUPSHUP_SRC_NAME
    })
    
    try:
        response = requests.post(url, headers=headers, data=payload)
        response.raise_for_status()
        return True
    except Exception as e:
        print(f"Failed to send Gupshup message: {e}")
        return False
