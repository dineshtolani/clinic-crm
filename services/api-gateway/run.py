"""API Gateway with TLS support."""
import uvicorn
import os
import ssl

if __name__ == "__main__":
    cert_file = "/app/certs/server.crt"
    key_file = "/app/certs/server.key"

    # Run with TLS if certificates exist
    if os.path.exists(cert_file) and os.path.exists(key_file):
        print("Starting API Gateway with TLS (HTTPS on port 8443)")
        uvicorn.run(
            "src.main:app",
            host="0.0.0.0",
            port=8443,
            ssl_keyfile=key_file,
            ssl_certfile=cert_file,
        )
    else:
        print("No TLS certificates found, running without TLS")
        uvicorn.run(
            "src.main:app",
            host="0.0.0.0",
            port=8000,
        )
