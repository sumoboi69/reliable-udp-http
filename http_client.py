from http_protocol import HTTPRequest, HTTPResponse, HTTPMethod
from rudp import ReliableUDP, Flags

class HTTPClient:
    """HTTP/1.0 Client using Reliable UDP"""
    
    def __init__(self, host: str = 'localhost', port: int = 5000):
        self.host = host
        self.port = port
        self.rudp = ReliableUDP()
        self.connected = False
    
    def connect(self) -> bool:
        """Establish connection to server"""
        self.rudp.create_socket()
        
        if self.rudp.handshake_client((self.host, self.port)):
            self.connected = True
            return True
        return False
    
    def get(self, path: str, headers: dict = None) -> HTTPResponse:
        """Send GET request"""
        if not self.connected:
            if not self.connect():
                raise ConnectionError("Failed to connect to server")
        
        request = HTTPRequest(HTTPMethod.GET, path)
        
        if headers:
            request.headers.update(headers)
        
        request.headers['Host'] = f"{self.host}:{self.port}"
        request.headers['Connection'] = 'close'
        
        return self._send_request(request)
    
    def post(self, path: str, body: bytes = b'', headers: dict = None) -> HTTPResponse:
        """Send POST request"""
        if not self.connected:
            if not self.connect():
                raise ConnectionError("Failed to connect to server")
        
        request = HTTPRequest(HTTPMethod.POST, path, body=body)
        
        if headers:
            request.headers.update(headers)
        
        request.headers['Host'] = f"{self.host}:{self.port}"
        request.headers['Connection'] = 'close'
        request.headers['Content-Length'] = str(len(body))
        
        return self._send_request(request)
    
    def _send_request(self, request: HTTPRequest) -> HTTPResponse:
        """Send HTTP request and receive response"""
        request_data = request.to_bytes()
        
        print(f"[CLIENT] Sending {request.method.value} {request.path}")
        
        # Send request
        chunk_size = 1400
        for i in range(0, len(request_data), chunk_size):
            chunk = request_data[i:i + chunk_size]
            if not self.rudp.send_packet(chunk, Flags.DATA.value, 
                                        (self.host, self.port)):
                raise ConnectionError("Failed to send request")
        
        # Receive response
        response_data = b''
        while True:
            result = self.rudp.receive_packet()
            if result is None:
                break
            
            packet, _ = result
            
            if packet.payload:
                response_data += packet.payload
                
                # Check if we have complete response
                if b'</html>' in response_data or b'\r\n\r\n' in response_data:
                    break
        
        # Parse response
        response = HTTPResponse.from_bytes(response_data)
        return response
    
    def close(self) -> None:
        """Close connection"""
        if self.connected:
            self.rudp.close_connection((self.host, self.port))
            self.connected = False

if __name__ == '__main__':
    import sys
    
    client = HTTPClient(port=5000)
    
    try:
        if len(sys.argv) > 1:
            path = sys.argv[1]
        else:
            path = '/'
        
        response = client.get(path)
        print(f"[CLIENT] Status: {response.status.value[1]}")
        print(f"[CLIENT] Headers: {response.headers}")
        print(f"[CLIENT] Body: {response.body[:500]}")
    
    finally:
        client.close()
