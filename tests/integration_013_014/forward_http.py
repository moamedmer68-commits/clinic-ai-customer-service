"""Relay local synthetic requests to the fixture server in the same container."""

from base64 import b64decode, b64encode
from contextlib import closing
from http.client import HTTPConnection
import json
import sys


def main():
    request = json.load(sys.stdin)
    hop_headers = {"connection", "transfer-encoding", "content-length"}
    headers = {name: value for name, value in request["headers"].items() if name not in hop_headers}
    with closing(HTTPConnection("127.0.0.1", 8024, timeout=10)) as connection:
        connection.request(request["verb"], request["url"], b64decode(request["body"]), headers)
        response = connection.getresponse()
        result = {
            "status": response.status,
            "headers": [item for pair in response.getheaders() if pair[0].lower() not in hop_headers for item in pair],
            "body": b64encode(response.read()).decode("ascii"),
        }
    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main()
