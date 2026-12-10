"""HTTP workstation transport with a local request size budget."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import urlsplit


def run_server(call,host,port):
    class Operator(BaseHTTPRequestHandler):
        def response(self,status,data):
            content = json.dumps(data,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            route = urlsplit(self.path).path
            if route in ('/healthz','/routes'):
                self.response(200,call(route))
            else:
                self.response(405,dict(message='POST is required for this action'))

        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 0<length<=2097152:
                    raise ValueError('request body must be 1 byte to 2 MiB')
                payload = json.loads(self.rfile.read(length))
                result = call(urlsplit(self.path).path,payload)
            except LookupError as exc:
                self.response(404,dict(message=str(exc)))
            except (ValueError,RecursionError) as exc:
                self.response(400,dict(message=str(exc)))
            else:
                self.response(200,result)

    with ThreadingHTTPServer((host,port),Operator) as api:
        api.serve_forever()
