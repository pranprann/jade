
from flask import Flask, render_template, request
import json
import requests

app = Flask(__name__)

# Google Custom Search JSON API settings
api_key = "YOUR_API_KEY"
cse_id = "YOUR_CSE_ID"

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/search")
def search():
    query = request.args.get("q")
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": api_key,
        "cx": cse_id,
        "q": query
    }
    response = requests.get(url, params=params)
    data = json.loads(response.text)
    return render_template("search_results.html", data=data)

if __name__ == "__main__":
    app.run(debug=True)
    