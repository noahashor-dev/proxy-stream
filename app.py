from flask import Flask, Response, request
import requests
import re
import json
import os

app = Flask(__name__)
BASE = "https://streamfree.app"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
    "Referer": BASE
}

def get_stream_url(category, stream_key, quality="1080p"):
    embed_url = f"{BASE}/embed/{category}/{stream_key}?server=origin&quality={quality}&category={category}"
    r = requests.get(embed_url, headers={**HEADERS, "Referer": f"{BASE}/{category}/{stream_key}"})
    match = re.search(r'const _0x = ({.*?});', r.text, re.DOTALL)
    if not match:
        return None, None
    tokens = json.loads(match.group(1))
    if quality not in tokens:
        return None, None
    t = tokens[quality]["_t"]
    e = tokens[quality]["_e"]
    n = tokens[quality]["_n"]
    stream_url = f"{BASE}/live/{stream_key}{quality}/index.m3u8?_t={t}&_e={e}&_n={n}"
    return stream_url, embed_url

@app.route('/playlist.m3u')
def playlist():
    host = request.host
    r = requests.get(f"{BASE}/streams", headers=HEADERS)
    data = r.json()

    lines = ["#EXTM3U"]
    for category, events in data["streams"].items():
        for event in events:
            name = event["name"]
            stream_key = event["stream_key"]
            league = event.get("league", category.upper())
            lines.append(f'#EXTINF:-1 group-title="{league}",{name}')
            lines.append(f'http://{host}/stream/{category}/{stream_key}?quality=1080p')

    return Response("\n".join(lines), mimetype="audio/x-mpegurl")

@app.route('/stream/<category>/<stream_key>')
def stream(category, stream_key):
    quality = request.args.get('quality', '1080p')
    stream_url, embed_url = get_stream_url(category, stream_key, quality)
    if not stream_url:
        return "Stream not found - no token", 404

    print(f"stream_url: {stream_url}")
    print(f"embed_url: {embed_url}")

    r = requests.get(stream_url, headers={**HEADERS, "Referer": embed_url})
    print(f"upstream status: {r.status_code}")

    # Get base URL for resolving relative segment paths
    base_url = stream_url.rsplit('/', 1)[0] + '/'

    # Rewrite relative URLs to absolute
    lines = []
    for line in r.text.splitlines():
        if line and not line.startswith('#'):
            if not line.startswith('http'):
                line = base_url + line
        lines.append(line)

    return Response(
        '\n'.join(lines),
        content_type='application/vnd.apple.mpegurl'
    )

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port)
