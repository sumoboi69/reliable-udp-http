import os
import mimetypes
from pathlib import Path
from http_protocol import HTTPRequest, HTTPResponse, HTTPStatus, HTTPMethod
from rudp import ReliableUDP, Flags

class HTTPServer:
    """HTTP/1.0 Server using Reliable UDP"""
    
    def __init__(self, host: str = 'localhost', port: int = 5000, 
                 data_dir: str = './www'):
        self.host = host
        self.port = port
        self.data_dir = Path(data_dir)
        self.rudp = ReliableUDP(host, port)
        self.running = False
        
        # Create data directory if needed
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    def start(self) -> None:
        """Start the HTTP server"""
        self.rudp.create_socket()
        self.running = True
        
        print(f"[SERVER] Starting HTTP server on {self.host}:{self.port}")
        print(f"[SERVER] Serving files from {self.data_dir.absolute()}")
        
        try:
            while self.running:
                # Wait for incoming packet
                result = self.rudp.receive_packet()
                if result is None:
                    continue
                
                packet, addr = result
                
                # Handle handshake
                if packet.header.flags & Flags.SYN.value:
                    print(f"[SERVER] New connection from {addr}")
                    self._handle_new_connection(packet, addr)
                elif packet.header.payload:
                    # Handle data
                    self._handle_request(packet, addr)
        
        except KeyboardInterrupt:
            print("\n[SERVER] Shutting down...")
            self.stop()
    
    def _handle_new_connection(self, syn_packet, addr: tuple) -> None:
        """Handle new client connection"""
        # Setup RUDP for this connection
        self.rudp.remote_addr = addr
        self.rudp.expected_seq = syn_packet.header.seq_num
        self.rudp.ack_num = syn_packet.header.seq_num
        
        # Complete handshake
        if not self.rudp.handshake_server(addr):
            print(f"[SERVER] Handshake failed for {addr}")
            return
        
        # Wait for HTTP request
        self._handle_client_session(addr)
    
    def _handle_client_session(self, addr: tuple) -> None:
        """Handle complete client session"""
        request_data = b''
        
        # Receive all request data
        while True:
            result = self.rudp.receive_packet()
            if result is None:
                break
            
            packet, recv_addr = result
            
            if recv_addr != addr:
                continue
            
            # Check for FIN
            if packet.header.flags & Flags.FIN.value:
                print(f"[SERVER] Client {addr} closing connection")
                self.rudp.send_ack(packet.header.seq_num, addr)
                break
            
            # Accumulate request data
            if packet.payload:
                request_data += packet.payload
                
                # Send ACK
                self.rudp.send_ack(packet.header.seq_num, addr)
                self.rudp.ack_num = (packet.header.seq_num + 1) & 0xFFFF
                
                # Check if we have complete HTTP request
                if b'\r\n\r\n' in request_data or b'\n\n' in request_data:
                    break
    
        # Process HTTP request
        if request_data:
            try:
                request = HTTPRequest.from_bytes(request_data)
                response = self._process_request(request)
            except Exception as e:
                print(f"[SERVER] Error processing request: {e}")
                response = HTTPResponse(HTTPStatus.BAD_REQUEST, 
                                       body=f"Bad Request: {e}".encode())
            
            # Send response
            self._send_response(response, addr)
    
    def _process_request(self, request: HTTPRequest) -> HTTPResponse:
        """Process HTTP request and generate response"""
        print(f"[SERVER] {request.method.value} {request.path}")
        
        if request.method == HTTPMethod.GET:
            return self._handle_get(request)
        elif request.method == HTTPMethod.POST:
            return self._handle_post(request)
        else:
            return HTTPResponse(HTTPStatus.BAD_REQUEST,
                              body=b"Method not allowed")
    
    def _handle_get(self, request: HTTPRequest) -> HTTPResponse:
        """Handle GET request"""
        # Sanitize path
        path = request.path.lstrip('/')
        if '..' in path:
            return HTTPResponse(HTTPStatus.BAD_REQUEST, 
                              body=b"Invalid path")
        
        file_path = self.data_dir / path
        
        # Check if path is a directory
        if file_path.is_dir():
            file_path = file_path / 'index.html'
        
        # Check if file exists
        if not file_path.exists() or not file_path.is_file():
            return HTTPResponse(HTTPStatus.NOT_FOUND,
                              headers={'Content-Type': 'text/plain'},
                              body=f"File not found: {request.path}".encode())
        
        # Read file
        try:
            with open(file_path, 'rb') as f:
                body = f.read()
            
            # Determine content type
            content_type, _ = mimetypes.guess_type(str(file_path))
            if content_type is None:
                content_type = 'application/octet-stream'
            
            headers = {
                'Content-Type': content_type,
                'Content-Length': str(len(body))
            }
            
            return HTTPResponse(HTTPStatus.OK, headers=headers, body=body)
        
        except Exception as e:
            return HTTPResponse(HTTPStatus.INTERNAL_ERROR,
                              body=f"Error reading file: {e}".encode())
    
    def _handle_post(self, request: HTTPRequest) -> HTTPResponse:
        """Handle POST request"""
        print(f"[SERVER] POST data received: {len(request.body)} bytes")
        
        # For now, just return OK
        response_body = f"Received {len(request.body)} bytes".encode()
        
        return HTTPResponse(HTTPStatus.OK,
                          headers={'Content-Type': 'text/plain'},
                          body=response_body)
    
    def _send_response(self, response: HTTPResponse, addr: tuple) -> None:
        """Send HTTP response to client"""
        response_data = response.to_bytes()
        
        print(f"[SERVER] Sending response: {response.status.value[1]} "
              f"({len(response_data)} bytes)")
        
        # Send response in chunks if needed
        chunk_size = 1400  # Leave room for headers
        for i in range(0, len(response_data), chunk_size):
            chunk = response_data[i:i + chunk_size]
            
            self.rudp.send_packet(chunk, Flags.DATA.value, addr)
    
    def stop(self) -> None:
        """Stop the server"""
        self.running = False
        if self.rudp.socket:
            self.rudp.socket.close()

if __name__ == '__main__':
    server = HTTPServer(port=5000, data_dir='./www')
    server.start()
