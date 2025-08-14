from flask import Flask, request, jsonify, redirect
from flask_cors import CORS
import pyshorteners
import json
import os
from urllib.parse import urlparse
import re

app = Flask(__name__)
CORS(app, origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5500", "http://127.0.0.1:5500", "*"])  # Allow multiple origins

# File to store custom URLs
CUSTOM_URLS_FILE = 'custom_urls.json'

def load_custom_urls():
    """Load custom URLs from file"""
    if os.path.exists(CUSTOM_URLS_FILE):
        try:
            with open(CUSTOM_URLS_FILE, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {}
    return {}

def save_custom_urls(custom_urls):
    """Save custom URLs to file"""
    try:
        with open(CUSTOM_URLS_FILE, 'w') as f:
            json.dump(custom_urls, f, indent=2)
    except Exception as e:
        print(f"Error saving custom URLs: {e}")

def is_valid_alias(alias):
    """Check if alias is valid (alphanumeric, hyphens, underscores)"""
    return re.match("^[a-zA-Z0-9_-]+$", alias) and len(alias) >= 3 and len(alias) <= 50

def shorten_url(url, custom_alias=None):
    """Shorten URL with optional custom alias"""
    try:
        if custom_alias:
            # Handle custom alias
            custom_urls = load_custom_urls()
            
            # Check if alias already exists
            if custom_alias in custom_urls:
                return None, "Alias already exists"
            
            # Validate alias
            if not is_valid_alias(custom_alias):
                return None, "Invalid alias. Use 3-50 characters (letters, numbers, hyphens, underscores only)"
            
            # Create custom short URL
            base_url = request.url_root.rstrip('/')
            custom_short_url = f"{base_url}/s/{custom_alias}"
            
            # Save to custom URLs
            custom_urls[custom_alias] = url
            save_custom_urls(custom_urls)
            
            return custom_short_url, None
        else:
            # Use TinyURL service
            s = pyshorteners.Shortener()
            shortened = s.tinyurl.short(url)
            return shortened, None
    except Exception as e:
        return None, str(e)

@app.route('/shorten', methods=['POST', 'OPTIONS'])
def shorten():
    if request.method == 'OPTIONS':
        # Handle preflight request
        response = jsonify({'status': 'ok'})
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type')
        response.headers.add('Access-Control-Allow-Methods', 'POST')
        return response
    
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
            
        url = data.get('url', '').strip()
        custom_alias = data.get('alias', '').strip()
        
        if not url:
            return jsonify({'error': 'URL is required'}), 400
        
        # Basic URL validation
        if not (url.startswith('http://') or url.startswith('https://')):
            url = 'https://' + url
        
        # Validate URL format
        try:
            result = urlparse(url)
            if not all([result.scheme, result.netloc]):
                return jsonify({'error': 'Invalid URL format'}), 400
        except Exception:
            return jsonify({'error': 'Invalid URL format'}), 400
        
        shortened_url, error = shorten_url(url, custom_alias if custom_alias else None)
        
        if shortened_url:
            return jsonify({
                'shortened_url': shortened_url, 
                'original_url': url,
                'is_custom': bool(custom_alias)
            })
        else:
            return jsonify({'error': error or 'Failed to shorten URL'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/s/<alias>')
def redirect_custom(alias):
    """Redirect custom shortened URLs"""
    custom_urls = load_custom_urls()
    if alias in custom_urls:
        return redirect(custom_urls[alias], code=302)
    else:
        return jsonify({'error': 'Short URL not found'}), 404

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        'message': 'URL Shortener API is running!',
        'endpoints': {
            'POST /shorten': 'Shorten a URL',
            'GET /s/<alias>': 'Redirect to original URL',
            'GET /stats': 'Get statistics'
        }
    })

@app.route('/stats', methods=['GET'])
def stats():
    """Get statistics about custom URLs"""
    custom_urls = load_custom_urls()
    return jsonify({
        'total_custom_urls': len(custom_urls),
        'custom_urls': list(custom_urls.keys())
    })

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'message': 'Server is running'})

if __name__ == '__main__':
    # Create custom_urls.json if it doesn't exist
    if not os.path.exists(CUSTOM_URLS_FILE):
        with open(CUSTOM_URLS_FILE, 'w') as f:
            json.dump({}, f)
    
    app.run(debug=True, host='0.0.0.0', port=5000)