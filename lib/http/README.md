# Qi HTTP/1.1 prototype (pure Qi)

`lib/http/http.qi` is an ordinary Qi package built on `std/net` and `std/bytes`; it adds no
compiler builtins, C libraries, dependencies, or stage-1 changes.
The example also imports `std/encoding/json` for a local POST echo endpoint. Both the
Windows PE executable and Linux static ELF executable compile from the same
`examples/http_server.qi` source.

```powershell
python build.py
.\build\qi.exe build -o build\http_server.exe examples\http_server.qi
.\build\http_server.exe 8080
# In another terminal: curl -i http://127.0.0.1:8080/health
python tests/http/run.py
```

`http_server.exe 0 16` requests an ephemeral port and exits after exactly
16 accepted connections; the first output line is `QI_HTTP_LISTEN <port>`.
Without a count (or with 0), it serves indefinitely. The example deliberately
binds **127.0.0.1 only**.

## API

- `http.Request`: `method`, `target`, `host`, `headers` (lowercase-name map),
  `content_length` (`i64`), `body` (`list[u8]`).
- `http.Response`: `status`, `content_type`, `body` (UTF-8 `str`).
- `http.parse_request(headers: str): !http.Request`: parses a complete header
  section terminated by CRLFCRLF; its returned `body` is empty because it does **not**
  read from the socket. `serve_one` reads the declared body into `Request.body`.
- `http.serve_one(listener: net.TcpListener, handler: fun(http.Request): http.Response): !void`:
  accept one client, read its request, invoke the callback on GET/HEAD/POST,
  write a response and **always attempt to close the accepted socket**
  with `defer` (close errors logged without replacing request errors).
- `http.serve(listener, handler): !void`: loop `serve_one`, sequentially;
  blocks until an error. The caller owns and closes the listener.

Each response includes an `HTTP/1.1` status line, `Content-Type`, byte-accurate
`Content-Length` (except 204), and `Connection: close`. HEAD reports the length
of the GET body but does not transmit the body. Unsupported methods return 405
with `Allow: GET, HEAD`; malformed requests return 400; missing or duplicate
Host headers return 400; oversized headers return 431; oversized bodies return
413; other protocol versions return 505. `bytes.Buffer` accumulates request
headers and bodies without repeated string conversion. POST accepts decimal
`Content-Length` and reads exactly that many bytes, including bytes already
received with the headers. The limit is **1 MiB per request**.

The example handles `POST /echo` with `Content-Type: application/json` and uses
`std/encoding/json` to parse and stringify its body. It is a test server, not
an MCP implementation or a production HTTP server.
`defer` runs the accepted-socket cleanup on both success and `?` propagation.
`!T` preserves either HTTP errors or underlying
network errors without a closed union or manual wrapping.

## Limits / not a production web server

- HTTP/1.1 **close-after-response** only, no keep-alive or pipelining.
- GET, HEAD, and POST with fixed `Content-Length` only; no chunked transfer,
  multipart parsing, trailers, streaming responses, or advanced method semantics.
- Up to 8192 bytes of headers and 1048576 bytes of request body. Basic validation
  only; duplicate header fields, `Expect`, and `Transfer-Encoding` are rejected.
  No authentication, request-timeout / slowloris defense, concurrency, TLS, IPv6,
  or DNS.
- Handler must return an appropriate status/content type/body; it is not
  sandboxed, and there is no resource-lifetime ownership checker.
- Only bind localhost in the example. Do not expose this prototype directly
  to the public internet, even via port-forwarding or reverse proxy, without
  further protocol hardening, limits, and security testing.

The HTTP/1.1 message framing and `Host` checks follow the core requirements of
[RFC 9112](https://www.rfc-editor.org/rfc/rfc9112), narrowed to a deliberately
small supported subset. Cross-platform regression tests are in
`tests/http/run.py` and use real socket requests, including split headers,
malformed input, HTTP status codes, CRLF framing and EOF/close semantics.
