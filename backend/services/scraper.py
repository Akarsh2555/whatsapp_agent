import requests
from bs4 import BeautifulSoup

def scrape_url(url: str) -> str:
    """
    Scrapes a URL and extracts readable text while ignoring noise like scripts and styles.
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Remove noisy elements
        for script in soup(["script", "style", "noscript", "nav", "footer", "iframe"]):
            script.decompose()
            
        text = soup.get_text(separator=' ', strip=True)
        # Clean up excessive whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        cleaned_text = '\n'.join(chunk for chunk in chunks if chunk)
        
        return cleaned_text
    except Exception as e:
        print(f"Error scraping {url}: {e}")
        return ""
